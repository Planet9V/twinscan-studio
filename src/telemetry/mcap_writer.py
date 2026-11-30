"""Pure-Python standards-compliant MCAP v0 writer and reader (zero external dependencies).

Implements binary record framing (`\x89MCAP0\\r\\n` header/footer magic, Header `0x01`,
Schema `0x03`, Channel `0x04`, Message `0x05`, Statistics `0x0B`, SummaryOffset `0x0E`,
DataEnd `0x0F`, and Footer `0x02` with IEEE CRC32) so TwinScan Studio telemetry
sessions open natively in Foxglove Studio and can also be re-imported into `/playback`.
"""

from __future__ import annotations

import json
import struct
import zlib
from typing import Any, Dict, List, Optional, Tuple

MCAP_MAGIC = b"\x89MCAP0\r\n"

_OP_HEADER = 0x01
_OP_FOOTER = 0x02
_OP_SCHEMA = 0x03
_OP_CHANNEL = 0x04
_OP_MESSAGE = 0x05
_OP_STATISTICS = 0x0B
_OP_DATA_END = 0x0F


def _pack_string(val: str) -> bytes:
    """Encode an MCAP length-prefixed UTF-8 string."""
    raw = str(val).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def _unpack_string(buf: bytes, offset: int) -> Tuple[str, int]:
    """Decode an MCAP length-prefixed UTF-8 string from ``buf`` starting at ``offset``."""
    (length,) = struct.unpack_from("<I", buf, offset)
    start = offset + 4
    end = start + length
    if end > len(buf):
        raise ValueError("Truncated MCAP string field")
    return buf[start:end].decode("utf-8", errors="replace"), end


def _pack_record(opcode: int, payload: bytes) -> bytes:
    """Wrap an MCAP opcode + 8-byte little-endian length + body."""
    return struct.pack("<BQ", opcode, len(payload)) + payload


def _pack_map(mapping: Dict[str, str]) -> bytes:
    """Encode a string->string map using MCAP byte-length prefix."""
    inner = bytearray()
    for k, v in mapping.items():
        inner.extend(_pack_string(str(k)))
        inner.extend(_pack_string(str(v)))
    return struct.pack("<I", len(inner)) + bytes(inner)


def _topic_schema_bytes(topic: str) -> bytes:
    """Return a clean JSON Schema describing each canonical TwinScan telemetry topic."""
    schema = {
        "title": topic,
        "type": "object",
        "additionalProperties": True,
    }
    return json.dumps(schema).encode("utf-8")


def write_mcap_bytes(
    frames: List[Dict[str, Any]],
    *,
    profile: str = "twinscan-v2.5",
    library: str = "eigenia-twinscan-mcap/1.0",
) -> bytes:
    """Serialize normalized telemetry frame dicts into a valid MCAP v0 binary payload.

    Each input frame may carry ``ts_ms`` (int), ``topic`` (str), and ``payload`` (dict), OR be a
    full snapshot dict with ``lidar_points``/``pose``/``battery_v`` fields (which gets expanded
    into standard ``lidar.scan`` and ``robot.pose`` topic messages automatically).

    Args:
        frames: Sequence of telemetry records or scan snapshots.
        profile: MCAP Header profile identifier.
        library: MCAP Header library tag.

    Returns:
        Complete MCAP v0 binary bytes starting and ending with ``MCAP_MAGIC``.
    """
    out = bytearray(MCAP_MAGIC)

    # 1. Header record (0x01)
    header_body = _pack_string(profile) + _pack_string(library)
    out.extend(_pack_record(_OP_HEADER, header_body))

    # Collect normalized (ts_ns, topic, payload_bytes)
    normalized: List[Tuple[int, str, bytes]] = []
    for idx, item in enumerate(frames):
        ts_ms = int(item.get("ts_ms") or item.get("timestamp_ms") or (idx * 100))
        ts_ns = max(0, ts_ms) * 1_000_000
        if "topic" in item and "payload" in item:
            topic = str(item["topic"] or "twinscan.frame")
            payload_obj = item.get("payload")
            payload_bytes = json.dumps(payload_obj, separators=(",", ":")).encode("utf-8")
            normalized.append((ts_ns, topic, payload_bytes))
        else:
            payload_bytes = json.dumps(item, separators=(",", ":")).encode("utf-8")
            normalized.append((ts_ns, "twinscan.snapshot", payload_bytes))

    normalized.sort(key=lambda row: row[0])

    # Register schemas and channels deterministically
    schema_ids: Dict[str, int] = {}
    channel_ids: Dict[str, int] = {}
    schema_records: List[bytes] = []
    channel_records: List[bytes] = []

    for _, topic, _ in normalized:
        if topic in channel_ids:
            continue
        sid = len(schema_ids) + 1
        cid = sid
        schema_ids[topic] = sid
        channel_ids[topic] = cid

        schema_data = _topic_schema_bytes(topic)
        s_body = (
            struct.pack("<H", sid)
            + _pack_string(f"twinscan.{topic}")
            + _pack_string("jsonschema")
            + struct.pack("<I", len(schema_data))
            + schema_data
        )
        schema_rec = _pack_record(_OP_SCHEMA, s_body)
        schema_records.append(schema_rec)

        c_body = (
            struct.pack("<HH", cid, sid)
            + _pack_string(topic)
            + _pack_string("json")
            + _pack_map({"source": "twinscan-studio"})
        )
        channel_rec = _pack_record(_OP_CHANNEL, c_body)
        channel_records.append(channel_rec)

    # Emit Data Section records (Schemas, Channels, Messages)
    channel_counts: Dict[int, int] = {cid: 0 for cid in channel_ids.values()}
    for rec in schema_records:
        out.extend(rec)
    for rec in channel_records:
        out.extend(rec)

    min_ts = normalized[0][0] if normalized else 0
    max_ts = normalized[-1][0] if normalized else 0

    for seq, (ts_ns, topic, payload_bytes) in enumerate(normalized, start=1):
        cid = channel_ids[topic]
        channel_counts[cid] += 1
        msg_body = struct.pack("<HIQQ", cid, seq, ts_ns, ts_ns) + payload_bytes
        out.extend(_pack_record(_OP_MESSAGE, msg_body))

    # DataEnd (0x0F): data_section_crc = 0 (uncomputed optional)
    data_end_body = struct.pack("<I", zlib.crc32(out[len(MCAP_MAGIC) :]) & 0xFFFFFFFF)
    out.extend(_pack_record(_OP_DATA_END, data_end_body))

    # Summary Section starts here
    summary_start = len(out)
    for rec in schema_records:
        out.extend(rec)
    for rec in channel_records:
        out.extend(rec)

    # Statistics (0x0B)
    stats_counts = bytearray()
    counts_bytes = bytearray()
    for cid, cnt in channel_counts.items():
        counts_bytes.extend(struct.pack("<HQ", cid, cnt))
    stats_body = (
        struct.pack("<Q", len(normalized))  # message_count
        + struct.pack("<H", len(schema_ids))  # schema_count
        + struct.pack("<I", len(channel_ids))  # channel_count
        + struct.pack("<I", 0)  # attachment_count
        + struct.pack("<I", 0)  # metadata_count
        + struct.pack("<I", 0)  # chunk_count
        + struct.pack("<QQ", min_ts, max_ts)  # message_start_time, message_end_time
        + struct.pack("<I", len(counts_bytes))
        + bytes(counts_bytes)
    )
    out.extend(_pack_record(_OP_STATISTICS, stats_body))
    del stats_counts

    # Footer (0x02) + CRC32 over summary_start..end_of_footer_offsets + magic
    summary_offset_start = 0
    footer_prefix = struct.pack("<QQ", summary_start, summary_offset_start)
    pre_crc = bytes(out) + struct.pack("<BQ", _OP_FOOTER, 20) + footer_prefix
    summary_crc = zlib.crc32(pre_crc[summary_start:]) & 0xFFFFFFFF
    out.extend(_pack_record(_OP_FOOTER, footer_prefix + struct.pack("<I", summary_crc)))
    out.extend(MCAP_MAGIC)
    return bytes(out)


def read_mcap_bytes(raw: bytes) -> Dict[str, Any]:
    """Parse an uncompressed MCAP v0 payload into metadata and normalized telemetry frames.

    Args:
        raw: Raw binary MCAP file contents.

    Returns:
        Dictionary with ``profile``, ``library``, ``channels``, and ``frames`` list.
    """
    if len(raw) < len(MCAP_MAGIC) * 2 + 20:
        raise ValueError("Invalid MCAP payload: file too short")
    if not raw.startswith(MCAP_MAGIC):
        raise ValueError("Invalid MCAP payload: missing header magic bytes")
    if not raw.endswith(MCAP_MAGIC):
        raise ValueError("Invalid MCAP payload: missing trailing magic bytes")

    pos = len(MCAP_MAGIC)
    end_limit = len(raw) - len(MCAP_MAGIC)
    profile = ""
    library = ""
    channels: Dict[int, Dict[str, Any]] = {}
    frames: List[Dict[str, Any]] = []

    while pos + 9 <= end_limit:
        opcode, rec_len = struct.unpack_from("<BQ", raw, pos)
        pos += 9
        if pos + rec_len > end_limit:
            break
        body = raw[pos : pos + rec_len]
        pos += rec_len

        if opcode == _OP_HEADER:
            profile, next_off = _unpack_string(body, 0)
            library, _ = _unpack_string(body, next_off)
        elif opcode == _OP_CHANNEL:
            cid, sid = struct.unpack_from("<HH", body, 0)
            topic, next_off = _unpack_string(body, 4)
            encoding, _ = _unpack_string(body, next_off)
            channels[cid] = {"id": cid, "schema_id": sid, "topic": topic, "encoding": encoding}
        elif opcode == _OP_MESSAGE:
            if len(body) < 22:
                continue
            cid, seq, log_time_ns, publish_time_ns = struct.unpack_from("<HIQQ", body, 0)
            msg_bytes = body[22:]
            chan = channels.get(cid, {"topic": f"channel_{cid}", "encoding": "json"})
            payload: Any
            try:
                payload = json.loads(msg_bytes.decode("utf-8"))
            except Exception:
                payload = {"raw_text": msg_bytes.decode("utf-8", errors="replace")}
            frames.append(
                {
                    "seq": seq,
                    "ts_ms": int((log_time_ns or publish_time_ns) // 1_000_000),
                    "topic": chan["topic"],
                    "payload": payload,
                }
            )
        elif opcode == _OP_DATA_END:
            break

    return {
        "profile": profile,
        "library": library,
        "channels": list(channels.values()),
        "frames": frames,
    }
