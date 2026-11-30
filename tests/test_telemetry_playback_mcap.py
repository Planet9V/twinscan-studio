"""Unit and API integration tests for Telemetry Session Recording & Foxglove MCAP v0 Playback."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from src.app.config import Settings
from src.app.factory import create_app
from src.lidar.simulator import FacilityRoomSimulator
from src.telemetry.mcap_writer import MCAP_MAGIC, read_mcap_bytes, write_mcap_bytes
from src.telemetry.recorder import TelemetryRecorder


def test_mcap_writer_and_reader_round_trip() -> None:
    """write_mcap_bytes produces valid MCAP0 magic framing and round-trips through read_mcap_bytes."""
    frames = [
        {"ts_ms": 0, "topic": "robot.pose", "payload": {"x": 0.0, "y": 0.0, "yaw_deg": 0.0, "battery_v": 8.2}},
        {"ts_ms": 100, "topic": "lidar.scan", "payload": {"points": [[1.0, 0.5], [-1.0, 0.5]], "actual_hz": 10.0}},
        {"ts_ms": 200, "topic": "policy.audit", "payload": {"severity": "info", "message": "permit"}},
    ]
    raw = write_mcap_bytes(frames, profile="twinscan-test")
    assert raw.startswith(MCAP_MAGIC)
    assert raw.endswith(MCAP_MAGIC)

    parsed = read_mcap_bytes(raw)
    assert parsed["profile"] == "twinscan-test"
    assert len(parsed["frames"]) == 3
    topics = {f["topic"] for f in parsed["frames"]}
    assert topics == {"robot.pose", "lidar.scan", "policy.audit"}


def test_recorder_capture_sample_and_import_flow(tmp_path: Path) -> None:
    """TelemetryRecorder records scans, generates sample mission, exports .mcap, and re-imports it."""
    rec = TelemetryRecorder(storage_dir=tmp_path, max_hz=100.0)
    rec.start_recording(name="Unit Capture", source_mode="simulator")
    rec.record_scan_snapshot(
        {
            "source_mode": "simulator",
            "actual_hz": 10.0,
            "robot_pose": {"x": 0.25, "y": -0.1, "yaw_deg": 90.0, "battery_v": 8.1},
            "cardinal_m": {"front": 1.8},
            "points": [[0.5, 1.2, 100, 1.3, 67.0]],
            "clusters": [],
            "zone_alerts": [],
        }
    )
    rec.record_event("policy.audit", {"tool": "start_patrol", "decision": "permit"})
    meta = rec.stop_recording()
    assert meta is not None
    assert meta["frame_count"] == 2

    mcap_bytes = rec.export_mcap(meta["id"])
    assert mcap_bytes.startswith(MCAP_MAGIC)

    reimported = rec.import_bytes("unit_roundtrip.mcap", mcap_bytes)
    assert reimported["frame_count"] >= 1
    assert rec.get_session_meta(reimported["id"]) is not None


def test_telemetry_api_sample_and_live_recording(tmp_path: Path) -> None:
    """REST endpoints /api/telemetry/* create sample mission, export MCAP, and capture process_scan frames."""
    settings = Settings(database_url="", openrouter_api_key="")
    app = create_app(settings=settings)
    with TestClient(app) as client:
        app.state.runtime.telemetry_recorder = TelemetryRecorder(storage_dir=tmp_path, max_hz=100.0)

        sample = client.post("/api/telemetry/recordings/sample")
        assert sample.status_code == 200
        sid = sample.json()["session"]["id"]

        frames_resp = client.get(f"/api/telemetry/recordings/{sid}/frames")
        assert frames_resp.status_code == 200
        assert frames_resp.json()["count"] == 150

        mcap_resp = client.get(f"/api/telemetry/recordings/{sid}/export.mcap")
        assert mcap_resp.status_code == 200
        assert mcap_resp.content.startswith(MCAP_MAGIC)

        start = client.post("/api/telemetry/recordings/start", json={"name": "Live Sim"})
        assert start.status_code == 200
        sim = FacilityRoomSimulator()
        app.state.runtime.process_scan(sim.generate_scan(), rpm=600.0, run_analytics=True)
        stop = client.post("/api/telemetry/recordings/stop")
        assert stop.status_code == 200
        assert stop.json()["session"]["frame_count"] >= 1
