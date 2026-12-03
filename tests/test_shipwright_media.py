"""Unit and API tests for Shipwright offline media endpoints (espeak-ng TTS & ffmpeg transcode)."""

from __future__ import annotations

import os
import struct
import subprocess
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_shipwright as routes_shipwright
import src.integrations.shipwright_media as shipwright_media
from src.db.repository import InMemoryTwinRepository
from src.integrations.shipwright_auth import mint_shipwright_jwt
from src.integrations.shipwright_media import (
    DEFAULT_ESPEAK_RATE,
    MAX_ESPEAK_TEXT_LEN,
    MAX_TRANSCODE_BYTES,
    PayloadTooLargeError,
    normalize_wav_header_sizes,
    resolve_espeak_rate,
    synthesize_espeak_wav,
    transcode_video_bytes,
)


def _make_wav_bytes(pcm_len: int = 128, *, placeholder_sizes: bool = False) -> bytes:
    """Build a minimal 16-bit mono PCM WAV byte buffer for tests."""
    pcm = b"\x00\x01" * (pcm_len // 2)
    riff_size = 0x7FFFF024 if placeholder_sizes else 36 + len(pcm)
    data_size = 0x7FFFF000 if placeholder_sizes else len(pcm)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        riff_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        22050,
        44100,
        2,
        16,
        b"data",
        data_size,
    )
    return header + pcm


def _make_client() -> TestClient:
    app = FastAPI()
    repo = InMemoryTwinRepository()
    app.state.twin_repo = repo
    app.state.runtime = SimpleNamespace(estop_active=False, repo=repo)
    app.include_router(routes_shipwright.router)
    return TestClient(app)


def test_resolve_espeak_rate_and_validation() -> None:
    """resolve_espeak_rate handles defaults, explicit WPM, Shipwright speed multipliers, and bounds."""
    assert resolve_espeak_rate() == DEFAULT_ESPEAK_RATE
    assert resolve_espeak_rate(rate=190) == 190
    assert resolve_espeak_rate(rate=190, speed=0.5) == 190
    assert resolve_espeak_rate(speed=1.0) == 165
    assert resolve_espeak_rate(speed=1.25) == 206
    assert resolve_espeak_rate(speed=0.25) == 80
    assert resolve_espeak_rate(speed=4.0) == 360

    with pytest.raises(ValueError, match="rate must be between"):
        resolve_espeak_rate(rate=50)
    with pytest.raises(ValueError, match="speed must be between"):
        resolve_espeak_rate(speed=5.0)
    with pytest.raises(ValueError, match="finite"):
        resolve_espeak_rate(speed=float("nan"))


def test_normalize_wav_header_sizes_patches_streaming_placeholders() -> None:
    """Streaming placeholder sizes from espeak-ng --stdout are patched to exact byte lengths."""
    raw = _make_wav_bytes(256, placeholder_sizes=True)
    fixed = normalize_wav_header_sizes(raw)
    assert len(fixed) == len(raw)
    riff_size = struct.unpack_from("<I", fixed, 4)[0]
    data_size = struct.unpack_from("<I", fixed, 40)[0]
    assert riff_size == len(fixed) - 8
    assert data_size == 256
    assert normalize_wav_header_sizes(b"not-a-wav") == b"not-a-wav"


def test_synthesize_espeak_wav_invokes_subprocess_safely(monkeypatch: pytest.MonkeyPatch) -> None:
    """synthesize_espeak_wav invokes espeak-ng with shell=False, stdin text, and patched WAV header."""
    captured: Dict[str, Any] = {}
    sample_wav = _make_wav_bytes(160, placeholder_sizes=True)

    monkeypatch.setattr(shipwright_media.shutil, "which", lambda name: "/usr/bin/espeak-ng" if name == "espeak-ng" else None)

    def _fake_run(cmd: List[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(cmd, 0, stdout=sample_wav, stderr=b"")

    monkeypatch.setattr(shipwright_media.subprocess, "run", _fake_run)

    out = synthesize_espeak_wav("-Attach the LiPo battery.", speed=1.1)
    assert captured["cmd"] == ["/usr/bin/espeak-ng", "-v", "en-us", "-s", "182", "--stdout", "--stdin"]
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["input"] == b"-Attach the LiPo battery."
    assert out[:4] == b"RIFF"
    assert struct.unpack_from("<I", out, 4)[0] == len(out) - 8
    assert struct.unpack_from("<I", out, 40)[0] == 160


def test_synthesize_espeak_wav_rejects_bad_inputs_and_missing_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    """Validation errors, missing binary, and failed exit codes raise clear exceptions."""
    with pytest.raises(ValueError, match="non-empty"):
        synthesize_espeak_wav("   ")
    with pytest.raises(ValueError, match="maximum length"):
        synthesize_espeak_wav("a" * (MAX_ESPEAK_TEXT_LEN + 1))
    with pytest.raises(ValueError, match="voice"):
        synthesize_espeak_wav("hello", voice="en;rm -rf /")

    monkeypatch.setattr(shipwright_media.shutil, "which", lambda _name: None)
    with pytest.raises(FileNotFoundError, match="espeak-ng"):
        synthesize_espeak_wav("hello")


def test_transcode_video_bytes_runs_ffmpeg_in_tempdir_and_cleans_up(monkeypatch: pytest.MonkeyPatch) -> None:
    """transcode_video_bytes invokes ffmpeg with shell=False in an isolated temp dir and removes it."""
    captured: Dict[str, Any] = {}
    fake_mp4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2"

    monkeypatch.setattr(shipwright_media.shutil, "which", lambda name: "/usr/bin/ffmpeg" if name == "ffmpeg" else None)

    def _fake_run(cmd: List[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        in_path = cmd[cmd.index("-i") + 1]
        out_path = cmd[-1]
        captured["tmpdir"] = os.path.dirname(in_path)
        assert open(in_path, "rb").read() == b"WEBM_TEST_PAYLOAD"
        with open(out_path, "wb") as fh:
            fh.write(fake_mp4)
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(shipwright_media.subprocess, "run", _fake_run)

    result = transcode_video_bytes(b"WEBM_TEST_PAYLOAD", source_format="webm", target_format="mp4")
    assert result == fake_mp4
    assert captured["kwargs"]["shell"] is False
    cmd = captured["cmd"]
    assert cmd[0] == "/usr/bin/ffmpeg"
    assert "-y" in cmd
    assert cmd[cmd.index("-c:v") + 1] == "libx264"
    assert cmd[cmd.index("-preset") + 1] == "fast"
    assert cmd[cmd.index("-crf") + 1] == "23"
    assert cmd[cmd.index("-c:a") + 1] == "aac"
    assert cmd[cmd.index("-movflags") + 1] == "+faststart"
    assert not os.path.exists(captured["tmpdir"])


def test_transcode_video_bytes_caps_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """transcode_video_bytes rejects unsupported formats, empty payloads, >25 MiB payloads, and missing ffmpeg."""
    with pytest.raises(ValueError, match="Unsupported source format"):
        transcode_video_bytes(b"abc", source_format="avi", target_format="mp4")
    with pytest.raises(ValueError, match="Unsupported target format"):
        transcode_video_bytes(b"abc", source_format="webm", target_format="mkv")
    with pytest.raises(ValueError, match="empty"):
        transcode_video_bytes(b"", source_format="webm", target_format="mp4")
    with pytest.raises(PayloadTooLargeError, match="25 MiB"):
        transcode_video_bytes(b"x" * (MAX_TRANSCODE_BYTES + 1))

    monkeypatch.setattr(shipwright_media.shutil, "which", lambda _name: None)
    with pytest.raises(FileNotFoundError, match="ffmpeg"):
        transcode_video_bytes(b"webm-bytes")


def test_health_reports_media_capabilities_without_exposing_as_engineering_jobs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GET /health advertises espeak/transcode when installed, while POST /jobs/espeak remains rejected."""
    monkeypatch.delenv("SHIPWRIGHT_SHARED_SECRET", raising=False)
    monkeypatch.setattr(
        routes_shipwright,
        "detect_media_capabilities",
        lambda: {"espeak": True, "transcode": True},
    )
    client = _make_client()

    health = client.get("/api/integrations/shipwright/health")
    assert health.status_code == 200
    body = health.json()
    assert "espeak" in body["supported_jobs"]
    assert "transcode" in body["supported_jobs"]
    assert body["media"] == {"espeak": True, "transcode": True}

    bad_job = client.post("/api/integrations/shipwright/jobs/espeak", json={"project_id": "proj_1"})
    assert bad_job.status_code == 400


def test_espeak_endpoint_auth_rate_speed_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /media/espeak supports both speed & rate, enforces JWT auth, and maps failure status codes."""
    monkeypatch.setenv("SHIPWRIGHT_SHARED_SECRET", "media_test_secret")
    sample_wav = _make_wav_bytes(128)
    calls: List[Dict[str, Any]] = []

    def _fake_synth(text: str, **kwargs: Any) -> bytes:
        calls.append({"text": text, **kwargs})
        return sample_wav

    monkeypatch.setattr(routes_shipwright, "synthesize_espeak_wav", _fake_synth)
    client = _make_client()

    # Unauthorized without Bearer token when secret is set
    unauth = client.post("/api/integrations/shipwright/media/espeak", json={"text": "Step one."})
    assert unauth.status_code == 401

    tok = mint_shipwright_jwt("default", "proj_1", "media_test_secret")
    headers = {"Authorization": f"Bearer {tok}"}

    # Shipwright narrate/route.ts payload shape: { text, speed, format: "wav" }
    res_speed = client.post(
        "/api/integrations/shipwright/media/espeak",
        json={"text": "Insert the sensor.", "speed": 1.15, "format": "wav"},
        headers=headers,
    )
    assert res_speed.status_code == 200
    assert res_speed.headers["content-type"].startswith("audio/wav")
    assert res_speed.content == sample_wav
    assert calls[-1]["speed"] == pytest.approx(1.15)
    assert calls[-1]["rate"] is None

    # Direct rate payload shape: { text, rate }
    res_rate = client.post(
        "/api/integrations/shipwright/media/espeak",
        json={"text": "Tighten screws.", "rate": 175},
        headers=headers,
    )
    assert res_rate.status_code == 200
    assert calls[-1]["rate"] == 175

    # Missing binary -> 501
    monkeypatch.setattr(
        routes_shipwright,
        "synthesize_espeak_wav",
        lambda *_a, **_kw: (_ for _ in ()).throw(FileNotFoundError("espeak-ng missing")),
    )
    res_501 = client.post("/api/integrations/shipwright/media/espeak", json={"text": "Test"}, headers=headers)
    assert res_501.status_code == 501

    # Timeout -> 504
    monkeypatch.setattr(
        routes_shipwright,
        "synthesize_espeak_wav",
        lambda *_a, **_kw: (_ for _ in ()).throw(subprocess.TimeoutExpired(["espeak-ng"], 15)),
    )
    res_504 = client.post("/api/integrations/shipwright/media/espeak", json={"text": "Test"}, headers=headers)
    assert res_504.status_code == 504


def test_transcode_endpoint_raw_multipart_size_cap_and_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /media/transcode handles raw body & multipart uploads, enforces 25 MiB cap and JWT auth."""
    monkeypatch.setenv("SHIPWRIGHT_SHARED_SECRET", "media_test_secret")
    fake_mp4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isom"
    seen: List[Dict[str, Any]] = []

    def _fake_transcode(data: bytes, **kwargs: Any) -> bytes:
        seen.append({"len": len(data), "data": data, **kwargs})
        return fake_mp4

    monkeypatch.setattr(routes_shipwright, "transcode_video_bytes", _fake_transcode)
    client = _make_client()

    # Unauthorized without Bearer token
    unauth = client.post(
        "/api/integrations/shipwright/media/transcode?from=webm&to=mp4",
        content=b"raw-webm",
        headers={"Content-Type": "video/webm"},
    )
    assert unauth.status_code == 401

    tok = mint_shipwright_jwt("default", "proj_1", "media_test_secret")
    auth_hdr = {"Authorization": f"Bearer {tok}"}

    # 1. Raw body upload (Shipwright assembly/videos/[fileId]/transcode/route.ts shape)
    raw_res = client.post(
        "/api/integrations/shipwright/media/transcode?from=webm&to=mp4",
        content=b"RAW_WEBM_BYTES",
        headers={**auth_hdr, "Content-Type": "video/webm;codecs=vp9,opus"},
    )
    assert raw_res.status_code == 200
    assert raw_res.headers["content-type"].startswith("video/mp4")
    assert raw_res.content == fake_mp4
    assert seen[-1]["data"] == b"RAW_WEBM_BYTES"
    assert seen[-1]["source_format"] == "webm"
    assert seen[-1]["target_format"] == "mp4"

    # 2. Multipart upload
    mp_res = client.post(
        "/api/integrations/shipwright/media/transcode?from=webm&to=mp4",
        files={"file": ("assembly.webm", b"MULTIPART_WEBM_BYTES", "video/webm")},
        headers=auth_hdr,
    )
    assert mp_res.status_code == 200
    assert mp_res.headers["content-type"].startswith("video/mp4")
    assert mp_res.content == fake_mp4
    assert seen[-1]["data"] == b"MULTIPART_WEBM_BYTES"

    # 3. Empty body -> 400
    empty_res = client.post(
        "/api/integrations/shipwright/media/transcode?from=webm&to=mp4",
        content=b"",
        headers={**auth_hdr, "Content-Type": "video/webm"},
    )
    assert empty_res.status_code == 400

    # 4. Payload > 25 MiB -> 413 (enforced via Content-Length and streaming cap)
    oversize_res = client.post(
        "/api/integrations/shipwright/media/transcode?from=webm&to=mp4",
        content=b"x",
        headers={
            **auth_hdr,
            "Content-Type": "video/webm",
            "Content-Length": str(MAX_TRANSCODE_BYTES + 1),
        },
    )
    assert oversize_res.status_code == 413

    # 5. Missing ffmpeg -> 501
    monkeypatch.setattr(
        routes_shipwright,
        "transcode_video_bytes",
        lambda *_a, **_kw: (_ for _ in ()).throw(FileNotFoundError("ffmpeg missing")),
    )
    res_501 = client.post(
        "/api/integrations/shipwright/media/transcode?from=webm&to=mp4",
        content=b"WEBM",
        headers={**auth_hdr, "Content-Type": "video/webm"},
    )
    assert res_501.status_code == 501
