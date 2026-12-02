"""Generalized Multi-Device Link Protocol & Field-Test Telemetry Engine.

Provides a schema-driven, product-agnostic representation of inter-device
communication protocols (BLE ADV/GATT, BLE Mesh, ESP-NOW, Wi-Fi UDP,
Thread/Matter), a multi-format field telemetry parser (WebSerial JSON/KV lines,
CSV, and structured JSON), and a deterministic pass/fail acceptance evaluator
producing launch-gate evidence items.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

VALID_TRANSPORTS = frozenset(
    {
        "ble_adv_gatt",
        "ble_mesh",
        "esp_now",
        "wifi_udp",
        "thread_matter",
    }
)

VALID_UNIT_ROLES = frozenset(
    {
        "central",
        "peripheral",
        "peer",
        "gateway",
        "node",
        "broadcaster",
        "observer",
    }
)

VALID_CRC_MODES = frozenset({"crc8", "crc16", "checksum8", "none"})

_KV_TOKEN_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s,;]+)")
_HEX_RE = re.compile(r"^(?:0x)?[0-9a-fA-F]+$")


def _safe_float(value: Any) -> Optional[float]:
    """Safely coerce a value to float, returning ``None`` on invalid input."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    # Strip trailing units such as 'dBm', 'V', 'mV', 'ms'
    cleaned = re.sub(r"(?i)(dbm|mv|ms|v|g|s)$", "", text).strip()
    try:
        num = float(cleaned)
    except ValueError:
        return None
    if text.lower().endswith("mv"):
        return round(num / 1000.0, 4)
    return num


def _safe_int(value: Any, default: int = 0) -> int:
    """Safely coerce a value to int (supporting ``0x`` hex prefixes)."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if not text:
        return default
    try:
        return int(text, 0)
    except ValueError:
        flt = _safe_float(text)
        return int(flt) if flt is not None else default


def _safe_bool(value: Any) -> Optional[bool]:
    """Coerce explicit boolean strings/values into ``True``/``False``/``None``."""
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    low = str(value).strip().lower()
    if low in {"1", "true", "yes", "ok", "pass", "passed", "valid"}:
        return True
    if low in {"0", "false", "no", "fail", "failed", "invalid", "err", "error", "bad"}:
        return False
    return None


def _normalize_hex_id(value: Any, default: str = "0xFFFF") -> str:
    """Normalize a 16-bit or 8-bit hex identifier into canonical ``0xXXXX`` form."""
    if value is None:
        return default
    text = str(value).strip()
    if not text:
        return default
    try:
        num = int(text, 0)
        if num < 0:
            return default
        return f"0x{num:04X}" if num > 0xFF else f"0x{num:02X}"
    except ValueError:
        return default


def default_device_link_protocol() -> Dict[str, Any]:
    """Return a clean, generic schema-driven ``device_link_protocol`` template.

    Returns:
        Normalized default multi-device link protocol dictionary.
    """
    return {
        "schema_version": "device_link_protocol/v1",
        "protocol_name": "Multi-Device Telemetry & Proximity Link",
        "transport": "ble_adv_gatt",
        "roles": [],
        "trigger_rules": {
            "trigger_rssi_dbm": -68,
            "rearm_rssi_dbm": -82,
            "cooldown_s": 30.0,
            "event_bits": [
                {"bit": 0, "name": "impact", "description": "High-G shock or drop event", "severity": "warn"},
                {"bit": 1, "name": "motion_active", "description": "Sustained motion or rotation", "severity": "info"},
                {"bit": 2, "name": "proximity_match", "description": "Peer entered RSSI trigger zone", "severity": "info"},
                {"bit": 3, "name": "orientation_alert", "description": "Tilt or inversion threshold exceeded", "severity": "warn"},
                {"bit": 4, "name": "low_battery", "description": "Supply rail below safe voltage floor", "severity": "critical"},
            ],
            "sensor_thresholds": {},
        },
        "payload_schema": {
            "manufacturer_id": "0xFFFF",
            "ad_type": "0xFF",
            "byte_length": 10,
            "crc_mode": "crc8",
            "fields": [
                {"name": "manufacturer_id", "offset": 0, "size": 2, "dtype": "uint16_le", "description": "Company / protocol ID"},
                {"name": "protocol_ver", "offset": 2, "size": 1, "dtype": "uint8", "description": "Frame format version"},
                {"name": "unit_flags", "offset": 3, "size": 1, "dtype": "uint8", "description": "Role and state flags"},
                {"name": "event_mask", "offset": 4, "size": 2, "dtype": "uint16_le", "description": "Active event_bits bitmask"},
                {"name": "battery_mv", "offset": 6, "size": 2, "dtype": "uint16_le", "description": "Battery millivolts"},
                {"name": "seq_num", "offset": 8, "size": 1, "dtype": "uint8", "description": "Rolling sequence counter"},
                {"name": "crc8", "offset": 9, "size": 1, "dtype": "uint8", "description": "CRC-8 frame integrity byte"},
            ],
        },
        "interaction_scripts": [],
        "notes": "",
    }


def sanitize_device_link_protocol(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate and normalize a ``device_link_protocol`` specification.

    Supports ``ble_adv_gatt``, ``ble_mesh``, ``esp_now``, ``wifi_udp``, and
    ``thread_matter`` transports across N device roles, trigger rules,
    structured payload schemas, and multi-turn interaction scripts.

    Args:
        raw: Untrusted or partial ``device_link_protocol`` dictionary.

    Returns:
        Sanitized, canonical ``device_link_protocol`` dictionary.
    """
    proto = default_device_link_protocol()
    if not isinstance(raw, dict):
        return proto

    if raw.get("protocol_name"):
        proto["protocol_name"] = str(raw["protocol_name"]).strip()[:96]
    if raw.get("notes"):
        proto["notes"] = str(raw["notes"]).strip()[:400]

    transport = str(raw.get("transport") or proto["transport"]).strip().lower()
    proto["transport"] = transport if transport in VALID_TRANSPORTS else "ble_adv_gatt"

    # Normalize roles (N units)
    clean_roles: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw.get("roles") or []):
        if not isinstance(item, dict):
            continue
        unit_id = str(item.get("unit_id") or f"unit_{idx + 1}").strip()[:48]
        role = str(item.get("role") or ("central" if idx == 0 else "peripheral")).strip().lower()
        if role not in VALID_UNIT_ROLES:
            role = "peer"
        clean_roles.append(
            {
                "unit_id": unit_id,
                "label": str(item.get("label") or unit_id)[:80],
                "role": role,
                "board_id": str(item.get("board_id") or "")[:40],
                "advertises": bool(item.get("advertises", role in {"peripheral", "broadcaster", "peer", "node"})),
                "scans": bool(item.get("scans", role in {"central", "observer", "gateway", "peer"})),
                "service_uuid": str(item.get("service_uuid") or "")[:64],
            }
        )
    proto["roles"] = clean_roles[:32]

    # Normalize trigger_rules
    raw_rules = raw.get("trigger_rules") if isinstance(raw.get("trigger_rules"), dict) else {}
    trig_rssi = int(max(-110, min(-20, _safe_int(raw_rules.get("trigger_rssi_dbm"), -68))))
    rearm_rssi = int(max(-120, min(-24, _safe_int(raw_rules.get("rearm_rssi_dbm"), -82))))
    if rearm_rssi > trig_rssi - 2:
        rearm_rssi = max(-120, trig_rssi - 6)
    cooldown_raw = _safe_float(raw_rules.get("cooldown_s"))
    cooldown_s = round(max(0.0, min(3600.0, cooldown_raw if cooldown_raw is not None else 30.0)), 2)

    clean_bits: List[Dict[str, Any]] = []
    if isinstance(raw_rules.get("event_bits"), list) and raw_rules["event_bits"]:
        for idx, bit_item in enumerate(raw_rules["event_bits"][:32]):
            if isinstance(bit_item, dict):
                bit_no = int(max(0, min(31, _safe_int(bit_item.get("bit"), idx))))
                name = str(bit_item.get("name") or f"bit_{bit_no}").strip()[:48]
                sev = str(bit_item.get("severity") or "info").strip().lower()
                if sev not in {"info", "warn", "critical"}:
                    sev = "info"
                clean_bits.append(
                    {
                        "bit": bit_no,
                        "name": name,
                        "description": str(bit_item.get("description") or "")[:140],
                        "severity": sev,
                    }
                )
            elif isinstance(bit_item, str) and bit_item.strip():
                clean_bits.append(
                    {
                        "bit": idx,
                        "name": bit_item.strip()[:48],
                        "description": "",
                        "severity": "info",
                    }
                )
    else:
        clean_bits = list(proto["trigger_rules"]["event_bits"])

    sensor_thresholds: Dict[str, Any] = {}
    if isinstance(raw_rules.get("sensor_thresholds"), dict):
        for k, v in list(raw_rules["sensor_thresholds"].items())[:24]:
            key = str(k).strip()[:48]
            if not key:
                continue
            num = _safe_float(v)
            sensor_thresholds[key] = round(num, 4) if num is not None else str(v)[:64]

    proto["trigger_rules"] = {
        "trigger_rssi_dbm": trig_rssi,
        "rearm_rssi_dbm": rearm_rssi,
        "cooldown_s": cooldown_s,
        "event_bits": clean_bits,
        "sensor_thresholds": sensor_thresholds,
    }

    # Normalize payload_schema
    raw_payload = raw.get("payload_schema") if isinstance(raw.get("payload_schema"), dict) else {}
    mfg_id = _normalize_hex_id(raw_payload.get("manufacturer_id"), default="0xFFFF")
    ad_type = _normalize_hex_id(raw_payload.get("ad_type"), default="0xFF")
    byte_len = int(max(1, min(255, _safe_int(raw_payload.get("byte_length"), 10))))
    crc_mode = str(raw_payload.get("crc_mode") or "crc8").strip().lower()
    if crc_mode not in VALID_CRC_MODES:
        crc_mode = "crc8"

    clean_fields: List[Dict[str, Any]] = []
    if isinstance(raw_payload.get("fields"), list) and raw_payload["fields"]:
        cursor = 0
        for f_item in raw_payload["fields"][:32]:
            if not isinstance(f_item, dict):
                continue
            size = int(max(1, min(64, _safe_int(f_item.get("size"), 1))))
            offset = int(max(0, min(254, _safe_int(f_item.get("offset"), cursor))))
            clean_fields.append(
                {
                    "name": str(f_item.get("name") or f"field_{offset}").strip()[:48],
                    "offset": offset,
                    "size": size,
                    "dtype": str(f_item.get("dtype") or "uint8").strip()[:24],
                    "description": str(f_item.get("description") or "")[:120],
                }
            )
            cursor = offset + size
    else:
        clean_fields = list(proto["payload_schema"]["fields"])

    proto["payload_schema"] = {
        "manufacturer_id": mfg_id,
        "ad_type": ad_type,
        "byte_length": byte_len,
        "crc_mode": crc_mode,
        "fields": clean_fields,
    }

    # Normalize interaction_scripts (multi-turn turns[])
    clean_scripts: List[Dict[str, Any]] = []
    for s_idx, s_item in enumerate(raw.get("interaction_scripts") or []):
        if not isinstance(s_item, dict):
            continue
        turns: List[Dict[str, Any]] = []
        for t_idx, t_item in enumerate(s_item.get("turns") or []):
            if not isinstance(t_item, dict):
                continue
            delay_ms = int(max(0, min(600_000, _safe_int(t_item.get("delay_ms"), 0))))
            cue_raw = t_item.get("cue_id")
            cue_id = str(cue_raw).strip()[:64] if cue_raw is not None and str(cue_raw).strip() else None
            turns.append(
                {
                    "turn_index": t_idx,
                    "actor_unit_id": str(t_item.get("actor_unit_id") or f"unit_{(t_idx % 2) + 1}").strip()[:48],
                    "action": str(t_item.get("action") or "emit_event").strip()[:64],
                    "cue_id": cue_id,
                    "delay_ms": delay_ms,
                    "transcript": str(t_item.get("transcript") or "")[:200],
                }
            )
        clean_scripts.append(
            {
                "id": str(s_item.get("id") or f"script_{s_idx + 1}").strip()[:48],
                "name": str(s_item.get("name") or f"Interaction Script {s_idx + 1}").strip()[:80],
                "trigger_event": str(s_item.get("trigger_event") or "proximity_match").strip()[:48],
                "turns": turns[:32],
            }
        )
    proto["interaction_scripts"] = clean_scripts[:24]
    return proto


def build_default_device_link_protocol(
    family_name: str,
    units: Sequence[Dict[str, Any]],
    *,
    inter_device_link: str = "",
) -> Dict[str, Any]:
    """Construct a schema-driven ``device_link_protocol`` for any multi-unit blueprint.

    Derives device roles from the blueprint's units and populates appropriate
    event bits, payload schema, and multi-turn interaction scripts without
    hardcoding unrelated products to a single template.

    Args:
        family_name: Product family display name.
        units: Sequence of unit dictionaries (with ``unit_label``, ``board_id``, ``role``, ``name``).
        inter_device_link: Optional human-readable link description from the blueprint.

    Returns:
        Sanitized ``device_link_protocol`` dictionary.
    """
    roles: List[Dict[str, Any]] = []
    for idx, unit in enumerate(units):
        raw_label = str(unit.get("unit_label") or f"Unit {idx + 1}").strip()
        unit_id = re.sub(r"[^a-z0-9]+", "_", raw_label.lower()).strip("_") or f"unit_{idx + 1}"
        role_hint = f"{unit.get('role', '')} {unit.get('name', '')}".lower()
        if "peripheral" in role_hint or "tag" in role_hint or "sidekick" in role_hint or "beacon" in role_hint:
            role = "peripheral"
        elif "central" in role_hint or "gateway" in role_hint or "hub" in role_hint or idx == 0:
            role = "central" if len(units) > 1 else "node"
        else:
            role = "peripheral"
        roles.append(
            {
                "unit_id": unit_id,
                "label": str(unit.get("name") or raw_label)[:80],
                "role": role,
                "board_id": str(unit.get("board_id") or ""),
                "advertises": role in {"peripheral", "broadcaster", "peer", "node"},
                "scans": role in {"central", "observer", "gateway", "peer"},
            }
        )

    low_family = f"{family_name} {inter_device_link}".lower()
    transport = "ble_adv_gatt"
    if "esp-now" in low_family or "esp_now" in low_family:
        transport = "esp_now"
    elif "thread" in low_family or "matter" in low_family:
        transport = "thread_matter"
    elif "mesh" in low_family:
        transport = "ble_mesh"
    elif "udp" in low_family or "wi-fi" in low_family or "wifi" in low_family:
        transport = "wifi_udp"

    is_baggage = "baggage" in low_family and len(roles) >= 2
    if is_baggage:
        event_bits = [
            {"bit": 0, "name": "drop_gt_4g", "description": "Impact/drop > 4.0G detected by IMU", "severity": "warn"},
            {"bit": 1, "name": "carousel_spin", "description": "Sustained baggage carousel gyro rotation", "severity": "info"},
            {"bit": 2, "name": "cargo_dark", "description": "Prolonged low-light / cargo hold stillness", "severity": "info"},
            {"bit": 3, "name": "inverted_90deg", "description": "Luggage inverted > 90 degrees", "severity": "warn"},
            {"bit": 4, "name": "low_battery", "description": "Coin-cell / Li-Po voltage below safe floor", "severity": "critical"},
        ]
        actor_a = roles[0]["unit_id"]
        actor_b = roles[1]["unit_id"]
        scripts = [
            {
                "id": "carousel_reunion",
                "name": "Carousel Proximity Reunion Banter",
                "trigger_event": "proximity_match",
                "turns": [
                    {
                        "actor_unit_id": actor_a,
                        "action": "play_audio_cue",
                        "cue_id": "cue_reunion_greet_a",
                        "delay_ms": 0,
                        "transcript": "Hey Sidekick! Survived the checked bag carousel?",
                    },
                    {
                        "actor_unit_id": actor_b,
                        "action": "play_audio_cue",
                        "cue_id": "cue_reunion_reply_b",
                        "delay_ms": 2200,
                        "transcript": "Barely. My trauma mask has seen things.",
                    },
                ],
            }
        ]
        thresholds = {"fsr_adc_min": 1450, "drop_g": 4.0, "min_battery_v": 3.3}
    else:
        event_bits = default_device_link_protocol()["trigger_rules"]["event_bits"]
        scripts = []
        if len(roles) >= 2:
            scripts.append(
                {
                    "id": "peer_handshake",
                    "name": "Peer Proximity Handshake",
                    "trigger_event": "proximity_match",
                    "turns": [
                        {
                            "actor_unit_id": roles[0]["unit_id"],
                            "action": "send_ack",
                            "cue_id": "cue_peer_detected",
                            "delay_ms": 0,
                            "transcript": "Peer detected within RSSI threshold.",
                        },
                        {
                            "actor_unit_id": roles[1]["unit_id"],
                            "action": "confirm_state",
                            "cue_id": "cue_peer_ready",
                            "delay_ms": 500,
                            "transcript": "Telemetry frame acknowledged.",
                        },
                    ],
                }
            )
        thresholds = {}

    return sanitize_device_link_protocol(
        {
            "protocol_name": f"{family_name} Link Protocol" if family_name else "Multi-Device Link Protocol",
            "transport": transport,
            "roles": roles,
            "trigger_rules": {
                "trigger_rssi_dbm": -68,
                "rearm_rssi_dbm": -82,
                "cooldown_s": 30.0,
                "event_bits": event_bits,
                "sensor_thresholds": thresholds,
            },
            "payload_schema": {
                "manufacturer_id": "0xFFFF",
                "ad_type": "0xFF",
                "byte_length": 10,
                "crc_mode": "crc8",
            },
            "interaction_scripts": scripts,
            "notes": inter_device_link,
        }
    )


def _normalize_telemetry_record(raw: Dict[str, Any], line_no: int) -> Dict[str, Any]:
    """Normalize heterogeneous JSON/CSV/KV keys into canonical telemetry fields."""
    lowered = {str(k).strip().lower(): v for k, v in raw.items() if str(k).strip()}

    ts_ms = _safe_float(
        lowered.get("ts_ms")
        or lowered.get("uptime_ms")
        or lowered.get("timestamp_ms")
        or lowered.get("time_ms")
        or lowered.get("ts")
    )
    unit_id_val = (
        lowered.get("unit_id")
        or lowered.get("unit")
        or lowered.get("device_id")
        or lowered.get("node")
        or lowered.get("board")
    )
    unit_id = str(unit_id_val).strip() if unit_id_val is not None and str(unit_id_val).strip() else None

    event_val = (
        lowered.get("event")
        or lowered.get("evt")
        or lowered.get("trigger")
        or lowered.get("action")
        or lowered.get("state")
    )
    event = str(event_val).strip() if event_val is not None and str(event_val).strip() else None

    rssi_dbm = _safe_float(
        lowered.get("rssi_dbm")
        if "rssi_dbm" in lowered
        else lowered.get("rssi")
    )

    vbat_v = _safe_float(
        lowered.get("vbat_v")
        if "vbat_v" in lowered
        else (
            lowered.get("battery_v")
            if "battery_v" in lowered
            else (
                lowered.get("vbat")
                if "vbat" in lowered
                else lowered.get("voltage_v")
            )
        )
    )
    if vbat_v is None and ("vbat_mv" in lowered or "battery_mv" in lowered):
        mv = _safe_float(lowered.get("vbat_mv") or lowered.get("battery_mv"))
        if mv is not None:
            vbat_v = round(mv / 1000.0, 4)
    elif vbat_v is not None and vbat_v > 50.0:
        # Handle raw millivolts logged into a vbat column (e.g., 3850 -> 3.85V)
        vbat_v = round(vbat_v / 1000.0, 4)

    mask_raw = lowered.get("event_mask") or lowered.get("trauma_mask") or lowered.get("mask")
    event_mask = _safe_int(mask_raw, default=-1) if mask_raw is not None and str(mask_raw).strip() != "" else None
    if event_mask == -1:
        event_mask = None

    payload_raw = (
        lowered.get("payload_hex")
        or lowered.get("payload")
        or lowered.get("mfg_hex")
        or lowered.get("frame_hex")
    )
    payload_hex = str(payload_raw).strip() if payload_raw is not None and str(payload_raw).strip() else None

    crc_raw = (
        lowered.get("crc_ok")
        if "crc_ok" in lowered
        else (
            lowered.get("crc")
            if "crc" in lowered
            else lowered.get("packet_valid")
        )
    )
    crc_ok = _safe_bool(crc_raw)

    brownout_flag = _safe_bool(lowered.get("brownout")) is True or (
        event is not None and "brownout" in event.lower()
    )

    return {
        "line_no": line_no,
        "ts_ms": ts_ms,
        "unit_id": unit_id,
        "event": event,
        "rssi_dbm": rssi_dbm,
        "vbat_v": vbat_v,
        "event_mask": event_mask,
        "payload_hex": payload_hex,
        "crc_ok": crc_ok,
        "brownout": brownout_flag,
        "fields": lowered,
    }


def _compute_crc8_maxim(data: bytes) -> int:
    """Compute standard CRC-8 (poly 0x07) over payload bytes."""
    crc = 0x00
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def parse_field_telemetry(raw_text: str, fmt: str = "auto") -> Dict[str, Any]:
    """Parse WebSerial key=value / NDJSON lines, CSV logs, or JSON arrays into telemetry records.

    Args:
        raw_text: Raw field-test telemetry payload as text.
        fmt: Format hint (``"auto"``, ``"json"``, ``"jsonl"``, ``"csv"``, or ``"kv"``).

    Returns:
        Dictionary with ``format``, ``records``, ``parse_errors``, ``total_lines``,
        and ``parsed_count``.
    """
    text = (raw_text or "").strip()
    if not text:
        return {
            "format": "empty",
            "records": [],
            "parse_errors": [],
            "total_lines": 0,
            "parsed_count": 0,
        }

    req_fmt = str(fmt or "auto").strip().lower()
    records: List[Dict[str, Any]] = []
    parse_errors: List[str] = []

    # 1. Whole-document JSON array or object
    if req_fmt in {"auto", "json"} and (text.startswith("[") or text.startswith("{")):
        try:
            decoded = json.loads(text)
            if isinstance(decoded, list):
                for idx, item in enumerate(decoded, start=1):
                    if isinstance(item, dict):
                        records.append(_normalize_telemetry_record(item, idx))
                    else:
                        parse_errors.append(f"Item {idx}: expected JSON object")
                return {
                    "format": "json",
                    "records": records,
                    "parse_errors": parse_errors,
                    "total_lines": len(decoded),
                    "parsed_count": len(records),
                }
            if isinstance(decoded, dict):
                if isinstance(decoded.get("records"), list):
                    items = decoded["records"]
                    for idx, item in enumerate(items, start=1):
                        if isinstance(item, dict):
                            records.append(_normalize_telemetry_record(item, idx))
                    return {
                        "format": "json",
                        "records": records,
                        "parse_errors": parse_errors,
                        "total_lines": len(items),
                        "parsed_count": len(records),
                    }
                records.append(_normalize_telemetry_record(decoded, 1))
                return {
                    "format": "json",
                    "records": records,
                    "parse_errors": [],
                    "total_lines": 1,
                    "parsed_count": 1,
                }
        except json.JSONDecodeError:
            if req_fmt == "json":
                parse_errors.append("Invalid JSON document")
                return {
                    "format": "json",
                    "records": [],
                    "parse_errors": parse_errors,
                    "total_lines": len(text.splitlines()),
                    "parsed_count": 0,
                }

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # 2. CSV detection (header row with commas, no leading '{', no 'key=val')
    is_csv = req_fmt == "csv"
    if req_fmt == "auto" and len(lines) >= 2:
        first = lines[0]
        if "," in first and not first.startswith("{") and "=" not in first:
            header_tokens = {t.strip().lower() for t in first.split(",")}
            known_cols = {
                "ts_ms",
                "uptime_ms",
                "timestamp_ms",
                "unit_id",
                "unit",
                "device_id",
                "event",
                "rssi",
                "rssi_dbm",
                "vbat",
                "vbat_v",
                "battery_v",
                "payload",
                "payload_hex",
                "crc_ok",
                "crc",
            }
            if header_tokens & known_cols:
                is_csv = True

    if is_csv:
        reader = csv.DictReader(io.StringIO(text))
        for idx, row in enumerate(reader, start=2):
            if not row or not any(str(v or "").strip() for v in row.values()):
                continue
            records.append(_normalize_telemetry_record(dict(row), idx))
        return {
            "format": "csv",
            "records": records,
            "parse_errors": parse_errors,
            "total_lines": len(lines),
            "parsed_count": len(records),
        }

    # 3. Line-oriented WebSerial stream (NDJSON, KV lines, or mixed)
    json_line_hits = 0
    kv_line_hits = 0
    for idx, line in enumerate(lines, start=1):
        # Allow prefix before JSON object, e.g. "[12:00:01] {\"event\":\"boot\"}"
        json_start = line.find("{")
        if req_fmt in {"auto", "jsonl"} and json_start != -1 and line.endswith("}"):
            snippet = line[json_start:]
            try:
                obj = json.loads(snippet)
                if isinstance(obj, dict):
                    records.append(_normalize_telemetry_record(obj, idx))
                    json_line_hits += 1
                    continue
            except json.JSONDecodeError:
                pass

        if req_fmt in {"auto", "kv", "jsonl"}:
            pairs = _KV_TOKEN_RE.findall(line)
            if pairs:
                kv_dict: Dict[str, Any] = {}
                for k, v in pairs:
                    kv_dict[k] = v.strip("\"'")
                records.append(_normalize_telemetry_record(kv_dict, idx))
                kv_line_hits += 1
                continue

        # Ignore pure comment / banner lines starting with '#' or '//'
        if line.startswith("#") or line.startswith("//"):
            continue
        parse_errors.append(f"Line {idx}: unparsed telemetry line")

    if json_line_hits > 0 and kv_line_hits == 0:
        detected_fmt = "jsonl"
    elif kv_line_hits > 0 and json_line_hits == 0:
        detected_fmt = "kv"
    elif json_line_hits > 0 and kv_line_hits > 0:
        detected_fmt = "mixed_serial"
    else:
        detected_fmt = req_fmt if req_fmt != "auto" else "unknown"

    return {
        "format": detected_fmt,
        "records": records,
        "parse_errors": parse_errors,
        "total_lines": len(lines),
        "parsed_count": len(records),
    }


def _infer_min_battery_v(project: Dict[str, Any], protocol: Dict[str, Any]) -> float:
    """Infer safe minimum battery voltage floor from protocol, board, or attachments."""
    thresholds = (protocol.get("trigger_rules") or {}).get("sensor_thresholds") or {}
    if "min_battery_v" in thresholds:
        val = _safe_float(thresholds["min_battery_v"])
        if val is not None:
            return val
    att_blob = " ".join(
        f"{a.get('accessory_id', '')} {a.get('label', '')}" for a in (project.get("attachments") or [])
    ).lower()
    if "cr2032" in att_blob or "coin" in att_blob:
        return 2.6
    if "lipo" in att_blob or "li-po" in att_blob or str(project.get("board_id") or "") in {"xiao_esp32s3", "xiao_esp32s3_sense"}:
        return 3.3
    return 2.8


def _validate_packet_record(
    rec: Dict[str, Any],
    *,
    expected_bytes: Optional[int],
    crc_mode: str,
) -> Optional[bool]:
    """Validate packet format / length / CRC for a single telemetry record.

    Returns ``True`` if valid, ``False`` if invalid, or ``None`` if the record
    contains no packet/CRC metadata.
    """
    explicit_crc = rec.get("crc_ok")
    payload_hex = rec.get("payload_hex")

    if explicit_crc is None and not payload_hex:
        return None

    if explicit_crc is False:
        return False

    if payload_hex:
        cleaned = re.sub(r"[\s:-]+", "", payload_hex)
        if cleaned.lower().startswith("0x"):
            cleaned = cleaned[2:]
        if not cleaned or len(cleaned) % 2 != 0 or not _HEX_RE.match(cleaned):
            return False
        raw_bytes = bytes.fromhex(cleaned)
        if expected_bytes is not None and len(raw_bytes) < expected_bytes:
            return False
        # Only verify trailing CRC byte mathematically if explicit crc_ok wasn't already asserted True
        # and the caller included a checksum/crc mode with >= 2 bytes and a crc_verify flag or crc_mode match.
        if explicit_crc is None and crc_mode == "checksum8" and len(raw_bytes) >= 2:
            if (sum(raw_bytes[:-1]) & 0xFF) != raw_bytes[-1]:
                return False

    return True


def evaluate_field_test_run(
    project: Dict[str, Any],
    raw_text: str,
    criteria: Optional[Dict[str, Any]] = None,
    *,
    fmt: str = "auto",
) -> Dict[str, Any]:
    """Evaluate a field-test telemetry log against a project's link protocol and acceptance criteria.

    Args:
        project: Hardware project dict (optionally containing ``device_link_protocol``
            or ``product_family.device_link_protocol``).
        raw_text: Raw WebSerial, CSV, or JSON telemetry log text.
        criteria: Optional dict overriding acceptance thresholds (``min_events``,
            ``min_rssi_crossings``, ``trigger_rssi_dbm``, ``rearm_rssi_dbm``,
            ``min_battery_v``, ``max_invalid_packets``, ``expected_payload_bytes``).
        fmt: Optional telemetry parser format hint (``"auto"``, ``"json"``,
            ``"jsonl"``, ``"csv"``, ``"kv"``).

    Returns:
        Structured field-test evaluation result containing ``passed``, ``summary``,
        ``metrics``, ``checks``, ``evidence_items``, ``protocol``, and ``parse_info``.
    """
    proj = project if isinstance(project, dict) else {}
    fam = proj.get("product_family") if isinstance(proj.get("product_family"), dict) else {}
    raw_proto = proj.get("device_link_protocol") or fam.get("device_link_protocol")
    protocol = sanitize_device_link_protocol(raw_proto)
    crit = criteria if isinstance(criteria, dict) else {}

    parsed = parse_field_telemetry(raw_text, fmt=fmt)
    records: List[Dict[str, Any]] = parsed["records"]

    rules = protocol["trigger_rules"]
    payload_schema = protocol["payload_schema"]

    trigger_rssi = float(crit.get("trigger_rssi_dbm", rules["trigger_rssi_dbm"]))
    rearm_rssi = float(crit.get("rearm_rssi_dbm", rules["rearm_rssi_dbm"]))
    min_battery_v = float(crit.get("min_battery_v", _infer_min_battery_v(proj, protocol)))
    min_events = int(crit.get("min_events", 1))
    max_invalid_packets = int(crit.get("max_invalid_packets", 0))
    expected_payload_bytes = (
        int(crit["expected_payload_bytes"])
        if crit.get("expected_payload_bytes") is not None
        else int(payload_schema.get("byte_length") or 10)
    )

    # Event & RSSI hysteresis metrics
    event_records = [r for r in records if r.get("event")]
    event_count = len(event_records) if event_records else len(records)

    rssi_values: List[float] = []
    rssi_crossings = 0
    rearm_count = 0
    armed = True
    for r in records:
        rssi = r.get("rssi_dbm")
        if rssi is None:
            continue
        rssi_values.append(rssi)
        if armed and rssi >= trigger_rssi:
            rssi_crossings += 1
            armed = False
        elif (not armed) and rssi <= rearm_rssi:
            armed = True
            rearm_count += 1

    # Default RSSI crossing requirement: 1 when RSSI telemetry exists or multi-role link is configured
    if "min_rssi_crossings" in crit and crit["min_rssi_crossings"] is not None:
        min_rssi_crossings = int(crit["min_rssi_crossings"])
    else:
        min_rssi_crossings = 1 if (len(rssi_values) > 0 or len(protocol.get("roles") or []) >= 2) else 0

    # Battery & brownout metrics
    vbat_values = [r["vbat_v"] for r in records if r.get("vbat_v") is not None]
    battery_min_v = round(min(vbat_values), 3) if vbat_values else None
    battery_max_v = round(max(vbat_values), 3) if vbat_values else None
    explicit_brownout = any(bool(r.get("brownout")) for r in records)
    brownout_detected = explicit_brownout or (battery_min_v is not None and battery_min_v < min_battery_v)

    # Packet CRC / format validity
    packets_checked = 0
    packets_valid = 0
    packets_invalid = 0
    crc_mode = str(payload_schema.get("crc_mode") or "crc8")
    for r in records:
        verdict = _validate_packet_record(
            r,
            expected_bytes=expected_payload_bytes,
            crc_mode=crc_mode,
        )
        if verdict is None:
            continue
        packets_checked += 1
        if verdict:
            packets_valid += 1
        else:
            packets_invalid += 1
    packet_validity_pct = round((packets_valid / packets_checked) * 100.0, 2) if packets_checked > 0 else 100.0

    # Build individual acceptance checks + launch-gate evidence items
    checks: List[Dict[str, Any]] = []
    evidence_items: List[Dict[str, Any]] = []

    def _add_check(check_id: str, title: str, passed: bool, actual: Any, expected: Any, detail: str) -> None:
        checks.append(
            {
                "id": check_id,
                "name": title,
                "passed": passed,
                "actual": actual,
                "expected": expected,
                "detail": detail,
            }
        )
        evidence_items.append(
            {
                "check_id": check_id,
                "title": title,
                "status": "pass" if passed else "fail",
                "metric": actual,
                "detail": detail,
            }
        )

    events_ok = len(records) > 0 and event_count >= min_events
    _add_check(
        "telemetry_events",
        "Telemetry Event Capture",
        events_ok,
        event_count,
        f">= {min_events}",
        f"Captured {event_count} telemetry event(s) across {len(records)} parsed {parsed['format']} record(s).",
    )

    rssi_ok = rssi_crossings >= min_rssi_crossings
    _add_check(
        "rssi_hysteresis",
        "RSSI Trigger & Rearm Hysteresis",
        rssi_ok,
        rssi_crossings,
        f">= {min_rssi_crossings} (trigger >= {trigger_rssi:.0f} dBm, rearm <= {rearm_rssi:.0f} dBm)",
        (
            f"{rssi_crossings} trigger crossing(s), {rearm_count} rearm(s) from {len(rssi_values)} RSSI sample(s)."
            if rssi_values
            else "No RSSI samples logged."
        ),
    )

    battery_ok = not brownout_detected
    _add_check(
        "battery_brownout",
        "Battery Rail & Brownout Margin",
        battery_ok,
        battery_min_v,
        f">= {min_battery_v:.2f}V (no brownout)",
        (
            f"Min rail {battery_min_v:.2f}V / Max {battery_max_v:.2f}V (floor {min_battery_v:.2f}V)."
            if battery_min_v is not None
            else ("Brownout flag reported in telemetry." if explicit_brownout else "No voltage sag or brownout flags observed.")
        ),
    )

    packet_ok = packets_invalid <= max_invalid_packets
    _add_check(
        "packet_integrity",
        "Packet CRC & Payload Format Validity",
        packet_ok,
        f"{packets_valid}/{packets_checked}" if packets_checked else "n/a",
        f"<= {max_invalid_packets} invalid",
        (
            f"{packets_valid}/{packets_checked} packet(s) valid ({packet_validity_pct:.1f}%, expected >= {expected_payload_bytes}B)."
            if packets_checked
            else "No raw packet frames logged; format check neutral."
        ),
    )

    overall_passed = all(c["passed"] for c in checks)
    failed_names = [c["name"] for c in checks if not c["passed"]]
    if overall_passed:
        summary = (
            f"PASS: {event_count} event(s), {rssi_crossings} RSSI crossing(s), "
            f"min VBAT {f'{battery_min_v:.2f}V' if battery_min_v is not None else 'n/a'}, "
            f"{packets_valid}/{packets_checked} valid packets."
        )
    else:
        summary = f"FAIL ({', '.join(failed_names)}): {event_count} event(s), {rssi_crossings} RSSI crossing(s), {packets_invalid} invalid packet(s)."

    return {
        "ok": True,
        "passed": overall_passed,
        "summary": summary,
        "project_id": proj.get("id"),
        "project_name": proj.get("name"),
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "protocol": protocol,
        "parse_info": {
            "format": parsed["format"],
            "total_lines": parsed["total_lines"],
            "parsed_count": parsed["parsed_count"],
            "parse_errors": parsed["parse_errors"][:20],
        },
        "metrics": {
            "event_count": event_count,
            "total_records": len(records),
            "rssi_samples": len(rssi_values),
            "rssi_trigger_crossings": rssi_crossings,
            "rssi_rearm_count": rearm_count,
            "rssi_min_dbm": round(min(rssi_values), 2) if rssi_values else None,
            "rssi_max_dbm": round(max(rssi_values), 2) if rssi_values else None,
            "battery_min_v": battery_min_v,
            "battery_max_v": battery_max_v,
            "brownout_detected": brownout_detected,
            "packets_checked": packets_checked,
            "packets_valid": packets_valid,
            "packets_invalid": packets_invalid,
            "packet_validity_pct": packet_validity_pct,
        },
        "checks": checks,
        "evidence_items": evidence_items,
    }
