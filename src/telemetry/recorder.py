"""Telemetry Session Recorder, Gzipped JSONL Store, Demo Mission Generator & MCAP Exporter."""

from __future__ import annotations

import gzip
import json
import math
from pathlib import Path
import time
import uuid
from typing import Any, Dict, List, Optional

from src.telemetry.mcap_writer import MCAP_MAGIC, read_mcap_bytes, write_mcap_bytes


class TelemetryRecorder:
    """Thread-safe / single-process recorder capturing live or simulated robot telemetry sessions."""

    def __init__(self, storage_dir: Optional[Path] = None, max_hz: float = 10.0) -> None:
        """Initialize telemetry session storage under ``storage_dir`` (defaults to ``data/telemetry``)."""
        self.storage_dir = Path(storage_dir) if storage_dir is not None else Path("data/telemetry")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.min_interval_s = 1.0 / max(1.0, float(max_hz))

        self.is_recording: bool = False
        self.active_session_id: Optional[str] = None
        self.active_name: str = ""
        self.active_source_mode: str = "simulator"
        self.active_started_ms: int = 0
        self._last_capture_mono: float = 0.0
        self._buffer: List[Dict[str, Any]] = []

    def status(self) -> Dict[str, Any]:
        """Return live recording state and count of saved telemetry sessions."""
        return {
            "recording": self.is_recording,
            "active_session_id": self.active_session_id,
            "active_name": self.active_name,
            "source_mode": self.active_source_mode,
            "frame_count": len(self._buffer),
            "started_at_ms": self.active_started_ms,
            "session_count": len(self.list_sessions()),
        }

    def start_recording(self, name: str = "", source_mode: str = "simulator") -> Dict[str, Any]:
        """Start capturing telemetry frames into a new buffered recording session."""
        if self.is_recording:
            return self.status()
        now_ms = int(time.time() * 1000)
        sid = f"rec-{now_ms}-{uuid.uuid4().hex[:6]}"
        self.is_recording = True
        self.active_session_id = sid
        self.active_name = name.strip() or f"Mission {time.strftime('%Y-%m-%d %H:%M:%S')}"
        self.active_source_mode = source_mode or "simulator"
        self.active_started_ms = now_ms
        self._last_capture_mono = 0.0
        self._buffer = []
        return self.status()

    def record_scan_snapshot(self, frame_payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Append a compact synchronized telemetry snapshot when recording is active."""
        if not self.is_recording or not self.active_session_id:
            return None
        now_mono = time.monotonic()
        if self._last_capture_mono > 0.0 and (now_mono - self._last_capture_mono) < self.min_interval_s:
            return None
        self._last_capture_mono = now_mono

        ts_ms = max(0, int(time.time() * 1000) - self.active_started_ms)
        raw_pts = frame_payload.get("points") or []
        step = max(1, len(raw_pts) // 180)
        compact_pts = [[float(p[0]), float(p[1])] for p in raw_pts[::step]]

        pose = frame_payload.get("robot_pose") or {}
        cardinals = frame_payload.get("cardinal_m") or {}
        clusters = [
            {
                "x": round(float(c.get("centroid_x", c.get("x", 0.0))), 3),
                "y": round(float(c.get("centroid_y", c.get("y", 0.0))), 3),
                "label": str(c.get("label") or "object"),
            }
            for c in (frame_payload.get("clusters") or [])[:12]
            if isinstance(c, dict)
        ]
        alerts = list(frame_payload.get("zone_alerts") or [])[:6]
        events: List[Dict[str, Any]] = []
        if alerts:
            events.append({"topic": "zone.intrusion", "severity": "warn", "message": f"{len(alerts)} zone intrusion alert(s)"})

        record = {
            "ts_ms": ts_ms,
            "kind": "snapshot",
            "source_mode": str(frame_payload.get("source_mode") or self.active_source_mode),
            "actual_hz": float(frame_payload.get("actual_hz") or 0.0),
            "battery_v": pose.get("battery_v"),
            "pose": {
                "x": round(float(pose.get("x") or 0.0), 3),
                "y": round(float(pose.get("y") or 0.0), 3),
                "yaw_deg": round(float(pose.get("yaw_deg") or 0.0), 2),
            },
            "cardinal_m": {
                "front": cardinals.get("front"),
                "right": cardinals.get("right"),
                "back": cardinals.get("back"),
                "left": cardinals.get("left"),
            },
            "lidar_points": compact_pts,
            "clusters": clusters,
            "events": events,
        }
        self._buffer.append(record)
        return record

    def record_event(self, topic: str, payload: Dict[str, Any], severity: str = "info") -> Optional[Dict[str, Any]]:
        """Record a discrete event marker (PolicyGate audit, E-STOP, battery warning) into active session."""
        if not self.is_recording or not self.active_session_id:
            return None
        ts_ms = max(0, int(time.time() * 1000) - self.active_started_ms)
        ev = {
            "ts_ms": ts_ms,
            "kind": "event",
            "topic": topic,
            "severity": severity,
            "payload": payload,
        }
        self._buffer.append(ev)
        return ev

    def stop_recording(self) -> Optional[Dict[str, Any]]:
        """Flush buffered frames to compressed ``.jsonl.gz`` + ``.meta.json`` and return session metadata."""
        if not self.is_recording or not self.active_session_id:
            return None
        sid = self.active_session_id
        frames = list(self._buffer)
        name = self.active_name
        source_mode = self.active_source_mode
        started_ms = self.active_started_ms

        self.is_recording = False
        self.active_session_id = None
        self.active_name = ""
        self._buffer = []

        return self._persist_session(
            session_id=sid,
            name=name,
            source_mode=source_mode,
            started_ms=started_ms,
            frames=frames,
        )

    def _persist_session(
        self,
        *,
        session_id: str,
        name: str,
        source_mode: str,
        started_ms: int,
        frames: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Write compressed ``.jsonl.gz`` frames and summary ``.meta.json`` sidecar."""
        frames_sorted = sorted(frames, key=lambda r: int(r.get("ts_ms") or 0))
        duration_ms = int(frames_sorted[-1].get("ts_ms") or 0) if frames_sorted else 0
        event_count = sum(1 for r in frames_sorted if r.get("kind") == "event" or r.get("events"))

        gz_path = self.storage_dir / f"{session_id}.jsonl.gz"
        with gzip.open(gz_path, "wt", encoding="utf-8") as fh:
            for row in frames_sorted:
                fh.write(json.dumps(row, separators=(",", ":")) + "\n")

        meta = {
            "id": session_id,
            "name": name,
            "source_mode": source_mode,
            "started_at_ms": started_ms,
            "duration_ms": duration_ms,
            "frame_count": len(frames_sorted),
            "event_count": event_count,
            "size_bytes": gz_path.stat().st_size,
            "topics": ["lidar.scan", "robot.pose", "robot.battery", "robot.cardinals", "lidar.clusters", "policy.audit"],
        }
        (self.storage_dir / f"{session_id}.meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return meta

    def generate_sample_session(self) -> Dict[str, Any]:
        """Create a deterministic 15-second demo patrol mission (150 frames @ 10 Hz) for instant playback."""
        now_ms = int(time.time() * 1000)
        sid = f"demo-patrol-{now_ms}"
        frames: List[Dict[str, Any]] = []

        for step in range(150):
            ts_ms = step * 100
            t = ts_ms / 1000.0
            rx = round(1.35 * math.sin(t * 0.42), 3)
            ry = round(0.85 * math.sin(t * 0.84), 3)
            yaw_deg = round((math.degrees(math.atan2(math.cos(t * 0.84), math.cos(t * 0.42))) + 360.0) % 360.0, 2)
            batt_v = round(8.22 - (t / 15.0) * 1.18, 2)  # drops from 8.22V -> 7.04V

            # Parametric 6m x 4m room rays + 1 moving target
            pts: List[List[float]] = []
            front_clearance = 2.8
            for a_idx in range(72):
                ang_rad = math.radians(a_idx * 5.0)
                dx = math.cos(ang_rad)
                dy = math.sin(ang_rad)
                tx = (3.0 - rx) / dx if dx > 1e-3 else ((-3.0 - rx) / dx if dx < -1e-3 else 9.9)
                ty = (2.0 - ry) / dy if dy > 1e-3 else ((-2.0 - ry) / dy if dy < -1e-3 else 9.9)
                d = max(0.25, min(abs(tx), abs(ty)))
                # Simulated approaching obstacle near t=6..10s ahead
                if abs(a_idx * 5.0 - 90.0) <= 18.0 and 5.0 <= t <= 10.5:
                    d = min(d, round(0.62 + 0.15 * abs(t - 7.5), 3))
                    front_clearance = round(min(front_clearance, d), 3)
                px = round(rx + d * dx, 3)
                py = round(ry + d * dy, 3)
                pts.append([px, py])

            events: List[Dict[str, Any]] = []
            if step == 35:
                events.append({"topic": "policy.audit", "severity": "info", "message": "PolicyGate permit: start_autonomous_explore (lease ok)"})
            elif step == 75:
                events.append({"topic": "zone.intrusion", "severity": "warn", "message": f"Front clearance dipped to {front_clearance:.2f}m — VFH obstacle dodge"})
            elif step == 125:
                events.append({"topic": "battery.low", "severity": "fault", "message": f"2S LiPo low ({batt_v:.2f}V <= 7.20V) — triggering auto Return-to-Home"})
            elif step == 145:
                events.append({"topic": "safety.estop", "severity": "info", "message": "Home dock reached — safe standby stance engaged"})

            frames.append(
                {
                    "ts_ms": ts_ms,
                    "kind": "snapshot",
                    "source_mode": "sample_patrol_sim",
                    "actual_hz": 10.0,
                    "battery_v": batt_v,
                    "pose": {"x": rx, "y": ry, "yaw_deg": yaw_deg},
                    "cardinal_m": {
                        "front": round(front_clearance, 3),
                        "right": round(max(0.4, 3.0 - rx), 3),
                        "back": round(max(0.4, 2.0 + ry), 3),
                        "left": round(max(0.4, 3.0 + rx), 3),
                    },
                    "lidar_points": pts,
                    "clusters": [{"x": round(rx + 0.25, 3), "y": round(ry + front_clearance, 3), "label": "dynamic_obstacle"}],
                    "events": events,
                }
            )

        return self._persist_session(
            session_id=sid,
            name="Sample Patrol Mission (15s · RTH + VFH)",
            source_mode="sample_patrol_sim",
            started_ms=now_ms,
            frames=frames,
        )

    def list_sessions(self) -> List[Dict[str, Any]]:
        """Return metadata for all saved telemetry recordings sorted newest-first."""
        items: List[Dict[str, Any]] = []
        for meta_file in self.storage_dir.glob("*.meta.json"):
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("id"):
                    items.append(data)
            except Exception:
                continue
        items.sort(key=lambda item: int(item.get("started_at_ms") or 0), reverse=True)
        return items

    def get_session_meta(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Fetch saved recording metadata by ID."""
        safe_id = Path(session_id).name
        meta_path = self.storage_dir / f"{safe_id}.meta.json"
        if not meta_path.is_file():
            return None
        return json.loads(meta_path.read_text(encoding="utf-8"))

    def get_frames(
        self,
        session_id: str,
        *,
        start_ms: Optional[int] = None,
        end_ms: Optional[int] = None,
        stride: int = 1,
    ) -> List[Dict[str, Any]]:
        """Read and filter telemetry frames for a saved session."""
        safe_id = Path(session_id).name
        gz_path = self.storage_dir / f"{safe_id}.jsonl.gz"
        if not gz_path.is_file():
            raise FileNotFoundError(f"Telemetry session '{session_id}' not found")

        rows: List[Dict[str, Any]] = []
        with gzip.open(gz_path, "rt", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                ts = int(row.get("ts_ms") or 0)
                if start_ms is not None and ts < start_ms:
                    continue
                if end_ms is not None and ts > end_ms:
                    continue
                rows.append(row)

        step = max(1, int(stride))
        return rows[::step]

    def export_mcap(self, session_id: str) -> bytes:
        """Export a recorded session as a Foxglove-compatible MCAP v0 binary payload."""
        frames = self.get_frames(session_id)
        meta = self.get_session_meta(session_id) or {}
        mcap_records: List[Dict[str, Any]] = []
        for f in frames:
            ts = int(f.get("ts_ms") or 0)
            if f.get("kind") == "event":
                mcap_records.append({"ts_ms": ts, "topic": str(f.get("topic") or "policy.audit"), "payload": f.get("payload") or {}})
                continue
            mcap_records.append({"ts_ms": ts, "topic": "lidar.scan", "payload": {"points": f.get("lidar_points") or [], "actual_hz": f.get("actual_hz")}})
            mcap_records.append({"ts_ms": ts, "topic": "robot.pose", "payload": {**(f.get("pose") or {}), "battery_v": f.get("battery_v"), "cardinal_m": f.get("cardinal_m") or {}}})
            if f.get("clusters"):
                mcap_records.append({"ts_ms": ts, "topic": "lidar.clusters", "payload": {"clusters": f.get("clusters")}})
            for ev in f.get("events") or []:
                mcap_records.append({"ts_ms": ts, "topic": str(ev.get("topic") or "policy.audit"), "payload": ev})

        return write_mcap_bytes(
            mcap_records,
            profile=f"twinscan-{meta.get('source_mode', 'sim')}",
            library="eigenia-twinscan-mcap/2.5.0",
        )

    def export_jsonl(self, session_id: str) -> str:
        """Export a recorded session as plain UTF-8 JSON Lines."""
        frames = self.get_frames(session_id)
        return "\n".join(json.dumps(f, separators=(",", ":")) for f in frames) + ("\n" if frames else "")

    def import_bytes(self, filename: str, raw_bytes: bytes) -> Dict[str, Any]:
        """Import either an ``.mcap`` binary recording or a ``.jsonl`` / ``.jsonl.gz`` session."""
        now_ms = int(time.time() * 1000)
        sid = f"import-{now_ms}-{uuid.uuid4().hex[:6]}"
        clean_name = Path(filename or "imported_session").stem

        if raw_bytes.startswith(MCAP_MAGIC):
            parsed = read_mcap_bytes(raw_bytes)
            grouped: Dict[int, Dict[str, Any]] = {}
            for msg in parsed["frames"]:
                ts = int(msg.get("ts_ms") or 0)
                bucket = grouped.setdefault(
                    ts,
                    {
                        "ts_ms": ts,
                        "kind": "snapshot",
                        "source_mode": "mcap_import",
                        "actual_hz": 10.0,
                        "battery_v": None,
                        "pose": {"x": 0.0, "y": 0.0, "yaw_deg": 0.0},
                        "cardinal_m": {},
                        "lidar_points": [],
                        "clusters": [],
                        "events": [],
                    },
                )
                topic = str(msg.get("topic") or "")
                payload = msg.get("payload") if isinstance(msg.get("payload"), dict) else {"value": msg.get("payload")}
                if topic == "lidar.scan":
                    bucket["lidar_points"] = payload.get("points") or []
                    if payload.get("actual_hz") is not None:
                        bucket["actual_hz"] = payload["actual_hz"]
                elif topic == "robot.pose":
                    bucket["pose"] = {
                        "x": float(payload.get("x") or 0.0),
                        "y": float(payload.get("y") or 0.0),
                        "yaw_deg": float(payload.get("yaw_deg") or 0.0),
                    }
                    if payload.get("battery_v") is not None:
                        bucket["battery_v"] = payload["battery_v"]
                    if isinstance(payload.get("cardinal_m"), dict):
                        bucket["cardinal_m"] = payload["cardinal_m"]
                elif topic == "lidar.clusters":
                    bucket["clusters"] = payload.get("clusters") or []
                else:
                    bucket["events"].append({"topic": topic, "severity": str(payload.get("severity") or "info"), "message": str(payload.get("message") or json.dumps(payload)[:140])})
            frames = list(grouped.values())
        else:
            text = gzip.decompress(raw_bytes).decode("utf-8") if raw_bytes[:2] == b"\x1f\x8b" else raw_bytes.decode("utf-8")
            frames = [json.loads(ln) for ln in text.splitlines() if ln.strip()]

        return self._persist_session(
            session_id=sid,
            name=f"Imported: {clean_name}",
            source_mode="imported",
            started_ms=now_ms,
            frames=frames,
        )

    def delete_session(self, session_id: str) -> bool:
        """Delete a stored recording and its metadata sidecar."""
        safe_id = Path(session_id).name
        deleted = False
        for suffix in (".jsonl.gz", ".meta.json"):
            p = self.storage_dir / f"{safe_id}{suffix}"
            if p.is_file():
                p.unlink()
                deleted = True
        return deleted
