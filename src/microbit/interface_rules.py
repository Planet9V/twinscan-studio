"""Electrical & Protocol Interface Compatibility Engine for Universal 3D Hardware Lab.

Evaluates whether a specific controller board pin/interface (e.g., ``P0``,
``P19``, ``GPIO18``, ``I2C_1``, ``USB_LIDAR``) can safely and logically be
connected to a hardware module's interface port, returning an explicit
``permit``, ``warn``, or ``deny`` verdict with engineering reasons and
recommended alternative pins.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from src.microbit.catalog import ACCESSORY_BY_ID, BOARD_PROFILES

_POWER_PIN_TYPES = frozenset({"power", "ground"})
_POWER_PIN_IDS = frozenset({"3V", "3V3", "5V", "BAT+", "GND"})

_I2C_PAIR_BY_BOARD: Dict[str, Dict[str, str]] = {
    "xiao_esp32s3": {"D4": "D5", "D5": "D4"},
    "xiao_esp32s3_sense": {"D4": "D5", "D5": "D4"},
    "xiao_mg24_sense": {"D4": "D5", "D5": "D4"},
    "xiao_nrf52840": {"D4": "D5", "D5": "D4"},
    "esp32_cam_ov2640": {"IO14": "IO15", "IO15": "IO14"},
    "microbit_v2": {"P19": "P20", "P20": "P19"},
    "rpi5_16gb": {"GPIO3": "GPIO2", "GPIO2": "GPIO3"},
    "rpi4_8gb": {"GPIO3": "GPIO2", "GPIO2": "GPIO3"},
    "rpi_zero2w": {"GPIO3": "GPIO2", "GPIO2": "GPIO3"},
    "universal_pi": {"GPIO3": "GPIO2", "GPIO2": "GPIO3"},
    "puppypi_pro": {},
}


def _pin_has_cap(pin_spec: Dict[str, Any], needle: str) -> bool:
    n = needle.lower()
    if str(pin_spec.get("pad_type") or "").lower() == n:
        return True
    caps = " ".join(str(c) for c in (pin_spec.get("capabilities") or [])).lower()
    return n in caps


def _suggest_compatible_pins(board: Dict[str, Any], acc: Dict[str, Any], used_exclusive: set[str]) -> List[str]:
    pins = board.get("pins") or []
    pin_by_id = {str(p["id"]).upper(): p for p in pins}
    proto = str(acc.get("protocol") or "").lower()
    candidates: List[str] = []

    for pid in acc.get("allowed_signal_pins") or []:
        up = str(pid).upper()
        if up not in pin_by_id:
            continue
        if "i2c" not in proto and up in used_exclusive:
            continue
        candidates.append(up)

    if not candidates:
        for p in pins:
            pid = str(p["id"]).upper()
            if pid in _POWER_PIN_IDS:
                continue
            if "i2c" in proto and _pin_has_cap(p, "i2c"):
                candidates.append(pid)
            elif "usb" in proto and _pin_has_cap(p, "usb"):
                candidates.append(pid)
            elif "pwm" in proto and _pin_has_cap(p, "pwm") and pid not in used_exclusive:
                candidates.append(pid)
            elif "digital" in proto and _pin_has_cap(p, "digital") and pid not in used_exclusive:
                candidates.append(pid)

    # Deduplicate preserving order
    seen: set[str] = set()
    out: List[str] = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out[:4]


def evaluate_interface_connection(
    *,
    board_id: str,
    accessory_id: str,
    target_pin: str,
    target_role: str = "signal",
    existing_attachments: Sequence[Dict[str, Any]] = (),
    attachment_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluate electrical and protocol compatibility for a pin-to-module connection.

    Args:
        board_id: Controller board ID (``microbit_v2``, ``rpi5_16gb``, ``puppypi_pro``).
        accessory_id: Catalog ID of the module being connected.
        target_pin: Board pin/port ID (e.g., ``P0``, ``P19``, ``GPIO18``, ``I2C_1``).
        target_role: Module port role (``signal``, ``secondary``, ``3V``, ``5V``, ``GND``).
        existing_attachments: Currently attached modules on the board.
        attachment_id: Optional ID of the attachment being re-wired (excluded from self-conflict).

    Returns:
        Structured verdict dictionary with ``decision`` (``permit`` | ``warn`` | ``deny``),
        ``allowed`` (bool), ``title``, ``reasons``, ``suggested_pins``, and ``auto_secondary_pin``.
    """
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    acc = ACCESSORY_BY_ID.get(accessory_id)
    if acc is None:
        return {
            "decision": "deny",
            "allowed": False,
            "title": "Unknown Component",
            "reasons": [f"Accessory '{accessory_id}' was not found in the hardware catalog."],
            "suggested_pins": [],
            "auto_secondary_pin": None,
        }

    pin_id = str(target_pin or "").strip().upper()
    role = str(target_role or "signal").strip().lower()
    pins = board.get("pins") or []
    pin_by_id = {str(p["id"]).upper(): p for p in pins}
    proto = str(acc.get("protocol") or "").lower()
    cat = str(acc.get("category") or "").lower()

    if cat == "mechanical" or pin_id in {"MECH", "SPK_OUT", "BAT+"}:
        return {
            "decision": "permit",
            "allowed": True,
            "title": f"Interface Compatible ({pin_id})",
            "reasons": [f"{acc['name']} attaches via dedicated harness/mount terminal '{pin_id}' without claiming an exclusive MCU GPIO."],
            "suggested_pins": [],
            "auto_secondary_pin": None,
        }

    pin_spec = pin_by_id.get(pin_id)

    if pin_spec is None:
        return {
            "decision": "deny",
            "allowed": False,
            "title": f"Pin '{pin_id}' Not Present on {board['name']}",
            "reasons": [f"{board['name']} does not expose interface '{pin_id}'."],
            "suggested_pins": _suggest_compatible_pins(board, acc, set()),
            "auto_secondary_pin": None,
        }

    # Gather currently claimed non-I2C pins & I2C addresses (excluding self if re-wiring)
    exclusive_owners: Dict[str, str] = {}
    i2c_addr_owners: Dict[str, str] = {}
    for att in existing_attachments:
        if attachment_id and str(att.get("id") or "") == str(attachment_id):
            continue
        other_acc = ACCESSORY_BY_ID.get(str(att.get("accessory_id") or ""))
        other_label = str(att.get("label") or (other_acc["name"] if other_acc else "Module"))
        other_pin = str(att.get("pin") or "").upper()
        other_sec = str(att.get("secondary_pin") or "").upper()
        other_proto = str((other_acc or {}).get("protocol") or "").lower()
        if "i2c" in other_proto:
            addr = str((other_acc or {}).get("i2c_address") or "").lower()
            if addr:
                i2c_addr_owners[addr] = other_label
        else:
            if other_pin:
                exclusive_owners[other_pin] = other_label
            if other_sec:
                exclusive_owners[other_sec] = other_label

    suggested = _suggest_compatible_pins(board, acc, set(exclusive_owners.keys()))
    proto = str(acc.get("protocol") or "").lower()
    reasons: List[str] = []
    warnings: List[str] = []

    # 1. Power Rail Guard: Never allow data/signal ports to be wired to 3V/5V/GND (power modules excluded)
    is_power_pin = pin_id in _POWER_PIN_IDS or str(pin_spec.get("pad_type") or "").lower() in _POWER_PIN_TYPES
    if acc.get("category") != "power" and role in {"signal", "secondary"} and is_power_pin:
        return {
            "decision": "deny",
            "allowed": False,
            "title": "Power Rail Short / Wrong Interface",
            "reasons": [
                f"Cannot connect {acc['name']} data/signal pin to power rail '{pin_id}' ({pin_spec.get('voltage')}).",
                f"Power rails carry fixed voltage and have no programmable I/O or bus controller.",
            ],
            "suggested_pins": suggested,
            "auto_secondary_pin": None,
        }

    # 2. USB-only peripherals (LD19 LiDAR, WonderEcho AI Box)
    if "usb" in proto:
        if not _pin_has_cap(pin_spec, "usb"):
            extra = (
                f"{board['name']} has no USB Host controller or 5V 500mA port — switch to Raspberry Pi 5 or PuppyPi Pro."
                if not any(_pin_has_cap(p, "usb") for p in pins)
                else f"Connect {acc['name']} to a dedicated USB Host port ({', '.join(suggested) or 'USB0'})."
            )
            return {
                "decision": "deny",
                "allowed": False,
                "title": "USB Host Interface Required",
                "reasons": [
                    f"{acc['name']} uses {acc.get('protocol')} and cannot be driven by GPIO/ring pin '{pin_id}'.",
                    extra,
                ],
                "suggested_pins": suggested,
                "auto_secondary_pin": None,
            }

    # 3. I2C Protocol & Address Sharing Check (skip if connected via USB host port for dual USB/I2C modules)
    auto_secondary: Optional[str] = None
    if "i2c" in proto and not ("usb" in proto and _pin_has_cap(pin_spec, "usb")):
        if not _pin_has_cap(pin_spec, "i2c"):
            return {
                "decision": "deny",
                "allowed": False,
                "title": "Hardware I2C Bus Required",
                "reasons": [
                    f"{acc['name']} ({acc.get('ic')}) communicates over {acc.get('protocol')}.",
                    f"Pin '{pin_id}' on {board['name']} lacks hardware I2C SCL/SDA support.",
                ],
                "suggested_pins": suggested,
                "auto_secondary_pin": None,
            }
        addr = str(acc.get("i2c_address") or "").lower()
        if addr and addr in i2c_addr_owners:
            return {
                "decision": "deny",
                "allowed": False,
                "title": f"I2C Address Collision ({acc.get('i2c_address')})",
                "reasons": [
                    f"Address {acc.get('i2c_address')} on the I2C bus is already used by '{i2c_addr_owners[addr]}'.",
                    "Two devices with identical I2C addresses on the same bus will corrupt data unless an I2C multiplexer (TCA9548A) is added.",
                ],
                "suggested_pins": [],
                "auto_secondary_pin": None,
            }
        auto_secondary = _I2C_PAIR_BY_BOARD.get(board_id, {}).get(pin_id)
        if i2c_addr_owners:
            reasons.append(
                f"I2C bus sharing permitted: {acc['name']} ({acc.get('i2c_address') or 'I2C'}) coexists cleanly with existing I2C device(s) on {pin_id}."
            )

    # 4. PWM Actuator Check (SG90 Servo)
    elif "pwm" in proto and not ("analog" in proto):
        if not (_pin_has_cap(pin_spec, "pwm") or _pin_has_cap(pin_spec, "digital")):
            return {
                "decision": "deny",
                "allowed": False,
                "title": "PWM Capability Required",
                "reasons": [
                    f"{acc['name']} requires a 50Hz PWM-capable pin.",
                    f"Interface '{pin_id}' does not support PWM signal generation.",
                ],
                "suggested_pins": suggested,
                "auto_secondary_pin": None,
            }

    # 5. Analog / Audio Output Check (External Speaker on micro:bit)
    elif "audio" in proto and board_id == "microbit_v2" and pin_id != "P0":
        warnings.append(
            f"micro:bit v2.2 routes default MicroPython audio/music to P0; wiring to {pin_id} requires passing pin=pin{pin_id[1:]} in code."
        )

    # 6. Exclusive Pin Ownership Check (for non-I2C devices)
    if "i2c" not in proto and pin_id in exclusive_owners:
        return {
            "decision": "deny",
            "allowed": False,
            "title": f"Pin '{pin_id}' Already Claimed",
            "reasons": [
                f"Pin '{pin_id}' is exclusively driven by '{exclusive_owners[pin_id]}'.",
                "Unlike I2C, GPIO/PWM/1-Wire pins cannot be shared simultaneously without signal contention.",
            ],
            "suggested_pins": suggested,
            "auto_secondary_pin": None,
        }

    # 7. Logic Voltage & 5V Rail Safety Warning
    if acc.get("requires_5v") and not board.get("has_5v_rail"):
        has_shifter = any(a.get("accessory_id") == "i2c_level_shifter" for a in existing_attachments)
        if has_shifter:
            warnings.append(
                f"{acc['name']} needs external 5V power + shared GND; your attached 3.3V↔5V Level Shifter protects {board['name']}'s 3.3V logic."
            )
        else:
            warnings.append(
                f"{acc['name']} requires 5.0V power, while {board['name']} only has a 3.3V rail. Use an external 5V supply + shared GND + 3.3V↔5V I2C Level Shifter (BSS138)."
            )

    if warnings:
        return {
            "decision": "warn",
            "allowed": True,
            "title": f"Permitted With Safety Note ({pin_id})",
            "reasons": [*reasons, *warnings],
            "suggested_pins": suggested,
            "auto_secondary_pin": auto_secondary,
        }

    reasons.append(
        f"{acc['name']} ({acc.get('protocol') or 'I/O'}) is electrically and logically compatible with {board['name']} pin '{pin_id}' ({pin_spec.get('voltage')})."
    )
    return {
        "decision": "permit",
        "allowed": True,
        "title": f"Connection Permitted ({pin_id})",
        "reasons": reasons,
        "suggested_pins": suggested,
        "auto_secondary_pin": auto_secondary,
    }
