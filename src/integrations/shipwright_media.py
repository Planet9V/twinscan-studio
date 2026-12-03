"""Offline media helpers for the Shipwright <-> TwinScan Hardware Engine bridge.

Provides safe subprocess wrappers (strictly ``shell=False``, bounded timeouts,
and strict payload/text caps) for:

- Tier 2 offline speech synthesis via ``espeak-ng`` (``audio/wav``).
- Optional ``.webm -> .mp4`` (H.264/AAC, faststart) video transcoding via
  ``ffmpeg`` in isolated temporary directories.
"""

from __future__ import annotations

import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from typing import Dict, Optional

MAX_ESPEAK_TEXT_LEN = 2000
DEFAULT_ESPEAK_RATE = 165
MIN_ESPEAK_RATE = 80
MAX_ESPEAK_RATE = 360
MIN_ESPEAK_SPEED = 0.25
MAX_ESPEAK_SPEED = 4.0
ESPEAK_TIMEOUT_SEC = 15.0
MAX_ESPEAK_OUTPUT_BYTES = 8 * 1024 * 1024

MAX_TRANSCODE_BYTES = 25 * 1024 * 1024  # 25 MiB cap matching Shipwright file store
TRANSCODE_TIMEOUT_SEC = 90.0

SUPPORTED_TRANSCODE_SOURCES = frozenset({"webm"})
SUPPORTED_TRANSCODE_TARGETS = frozenset({"mp4"})

_ALLOWED_VOICE_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_+-]{0,31}$")


class PayloadTooLargeError(ValueError):
    """Raised when an input or transcoded media payload exceeds the configured byte cap."""


def detect_media_capabilities() -> Dict[str, bool]:
    """Detect whether ``espeak-ng`` and ``ffmpeg`` binaries are available on ``PATH``.

    Returns:
        Mapping with boolean ``espeak`` and ``transcode`` capability flags.
    """
    return {
        "espeak": shutil.which("espeak-ng") is not None,
        "transcode": shutil.which("ffmpeg") is not None,
    }


def resolve_espeak_rate(
    *,
    rate: Optional[int] = None,
    speed: Optional[float] = None,
) -> int:
    """Resolve an ``espeak-ng`` words-per-minute rate from explicit ``rate`` or ``speed``.

    Args:
        rate: Optional explicit words-per-minute integer (80..360).
        speed: Optional relative speed multiplier (0.25..4.0), scaled from 165 WPM.

    Returns:
        Clamped integer words-per-minute value for ``espeak-ng -s``.

    Raises:
        ValueError: If ``rate`` or ``speed`` is outside allowed bounds or non-finite.
    """
    if rate is not None:
        if isinstance(rate, bool) or not isinstance(rate, int):
            raise ValueError("rate must be an integer words-per-minute value.")
        if rate < MIN_ESPEAK_RATE or rate > MAX_ESPEAK_RATE:
            raise ValueError(f"rate must be between {MIN_ESPEAK_RATE} and {MAX_ESPEAK_RATE} WPM.")
        return rate

    if speed is not None:
        if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not math.isfinite(speed):
            raise ValueError("speed must be a finite number.")
        if speed < MIN_ESPEAK_SPEED or speed > MAX_ESPEAK_SPEED:
            raise ValueError(f"speed must be between {MIN_ESPEAK_SPEED} and {MAX_ESPEAK_SPEED}.")
        scaled = int(round(DEFAULT_ESPEAK_RATE * float(speed)))
        return max(MIN_ESPEAK_RATE, min(MAX_ESPEAK_RATE, scaled))

    return DEFAULT_ESPEAK_RATE


def normalize_wav_header_sizes(wav_bytes: bytes) -> bytes:
    """Patch streaming placeholder RIFF/data chunk sizes in an ``espeak-ng`` WAV buffer.

    When ``espeak-ng --stdout`` writes to a non-seekable pipe, it writes a large
    placeholder length (e.g. ``0x7ffff024``) in the RIFF and ``data`` chunk headers.
    Patching these to exact byte lengths guarantees clean playback in strict browser
    decoders (Safari/WebKit ``decodeAudioData``) as well as server-side WAV parsers.

    Args:
        wav_bytes: Raw WAV bytes starting with ``RIFF....WAVE``.

    Returns:
        WAV bytes with accurate RIFF and ``data`` chunk sizes.
    """
    if len(wav_bytes) < 44 or wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        return wav_bytes

    buf = bytearray(wav_bytes)
    total_len = len(buf)
    declared_riff = struct.unpack_from("<I", buf, 4)[0]
    if declared_riff != total_len - 8:
        struct.pack_into("<I", buf, 4, total_len - 8)

    offset = 12
    while offset + 8 <= total_len:
        chunk_id = bytes(buf[offset : offset + 4])
        chunk_size = struct.unpack_from("<I", buf, offset + 4)[0]
        body_start = offset + 8
        remaining = total_len - body_start
        if chunk_id == b"data":
            if chunk_size == 0 or chunk_size > remaining:
                struct.pack_into("<I", buf, offset + 4, remaining)
            break
        if chunk_size > remaining:
            break
        offset = body_start + chunk_size + (chunk_size % 2)

    return bytes(buf)


def synthesize_espeak_wav(
    text: str,
    *,
    rate: Optional[int] = None,
    speed: Optional[float] = None,
    voice: str = "en-us",
    timeout_sec: float = ESPEAK_TIMEOUT_SEC,
) -> bytes:
    """Synthesize spoken narration as a WAV buffer using local ``espeak-ng``.

    Args:
        text: Narration text to speak (1..2000 characters after stripping).
        rate: Optional explicit WPM rate (80..360). Takes precedence over ``speed``.
        speed: Optional relative speed multiplier (0.25..4.0) used by Shipwright.
        voice: Safe ``espeak-ng`` voice identifier (defaults to ``"en-us"``).
        timeout_sec: Subprocess execution timeout in seconds.

    Returns:
        Valid ``audio/wav`` payload bytes.

    Raises:
        ValueError: If text, voice, rate, or speed is invalid.
        FileNotFoundError: If ``espeak-ng`` is not installed on ``PATH``.
        subprocess.TimeoutExpired: If ``espeak-ng`` exceeds ``timeout_sec``.
        RuntimeError: If ``espeak-ng`` exits non-zero or produces invalid WAV output.
    """
    cleaned = (text or "").replace("\x00", " ").strip()
    if not cleaned:
        raise ValueError("text must be a non-empty string.")
    if len(cleaned) > MAX_ESPEAK_TEXT_LEN:
        raise ValueError(f"text exceeds maximum length of {MAX_ESPEAK_TEXT_LEN} characters.")

    clean_voice = (voice or "en-us").strip()
    if not _ALLOWED_VOICE_RE.match(clean_voice):
        raise ValueError(f"Invalid espeak voice identifier: {voice!r}.")

    wpm = resolve_espeak_rate(rate=rate, speed=speed)

    binary = shutil.which("espeak-ng")
    if not binary:
        raise FileNotFoundError("espeak-ng binary is not installed on this Hardware Engine.")

    cmd = [
        binary,
        "-v",
        clean_voice,
        "-s",
        str(wpm),
        "--stdout",
        "--stdin",
    ]
    try:
        proc = subprocess.run(
            cmd,
            input=cleaned.encode("utf-8"),
            capture_output=True,
            check=False,
            shell=False,
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired:
        sys.stderr.write(f"[shipwright.media.espeak] espeak-ng timed out after {timeout_sec}s\n")
        raise

    if proc.returncode != 0:
        err_snippet = proc.stderr.decode("utf-8", errors="replace").strip()[:300]
        sys.stderr.write(f"[shipwright.media.espeak] espeak-ng exited {proc.returncode}: {err_snippet}\n")
        raise RuntimeError(f"espeak-ng failed (exit {proc.returncode}): {err_snippet or 'unknown error'}")

    wav_bytes = proc.stdout
    if len(wav_bytes) <= 44 or wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        sys.stderr.write(f"[shipwright.media.espeak] Invalid WAV output ({len(wav_bytes)} bytes)\n")
        raise RuntimeError("espeak-ng returned invalid WAV audio output.")
    if len(wav_bytes) > MAX_ESPEAK_OUTPUT_BYTES:
        raise PayloadTooLargeError("Synthesized WAV audio exceeds the 8 MiB safety limit.")

    return normalize_wav_header_sizes(wav_bytes)


def transcode_video_bytes(
    data: bytes,
    *,
    source_format: str = "webm",
    target_format: str = "mp4",
    timeout_sec: float = TRANSCODE_TIMEOUT_SEC,
) -> bytes:
    """Transcode video bytes (``.webm`` -> ``.mp4``) via ``ffmpeg`` in a temp directory.

    Args:
        data: Raw input video bytes (must be non-empty and ``<= 25 MiB``).
        source_format: Input container format (currently ``"webm"``).
        target_format: Output container format (currently ``"mp4"``).
        timeout_sec: Subprocess execution timeout in seconds.

    Returns:
        Transcoded ``video/mp4`` bytes (H.264 / AAC with ``+faststart``).

    Raises:
        ValueError: If formats are unsupported or input is empty.
        PayloadTooLargeError: If input or output video exceeds 25 MiB.
        FileNotFoundError: If ``ffmpeg`` is not installed on ``PATH``.
        subprocess.TimeoutExpired: If ``ffmpeg`` exceeds ``timeout_sec``.
        RuntimeError: If ``ffmpeg`` exits non-zero or produces empty output.
    """
    src_fmt = (source_format or "").strip().lower().lstrip(".")
    dst_fmt = (target_format or "").strip().lower().lstrip(".")
    if src_fmt not in SUPPORTED_TRANSCODE_SOURCES:
        raise ValueError(
            f"Unsupported source format {source_format!r}. Supported: {sorted(SUPPORTED_TRANSCODE_SOURCES)}."
        )
    if dst_fmt not in SUPPORTED_TRANSCODE_TARGETS:
        raise ValueError(
            f"Unsupported target format {target_format!r}. Supported: {sorted(SUPPORTED_TRANSCODE_TARGETS)}."
        )

    if not data:
        raise ValueError("Video payload is empty.")
    if len(data) > MAX_TRANSCODE_BYTES:
        raise PayloadTooLargeError(
            f"Input video exceeds maximum size of {MAX_TRANSCODE_BYTES} bytes (25 MiB)."
        )

    binary = shutil.which("ffmpeg")
    if not binary:
        raise FileNotFoundError("ffmpeg binary is not installed on this Hardware Engine.")

    with tempfile.TemporaryDirectory(prefix="shipwright_transcode_") as tmpdir:
        in_path = os.path.join(tmpdir, f"input.{src_fmt}")
        out_path = os.path.join(tmpdir, f"output.{dst_fmt}")
        with open(in_path, "wb") as in_fh:
            in_fh.write(data)

        cmd = [
            binary,
            "-y",
            "-i",
            in_path,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            out_path,
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                check=False,
                shell=False,
                timeout=timeout_sec,
            )
        except subprocess.TimeoutExpired:
            sys.stderr.write(f"[shipwright.media.transcode] ffmpeg timed out after {timeout_sec}s\n")
            raise

        if proc.returncode != 0:
            err_snippet = proc.stderr.decode("utf-8", errors="replace").strip()[-400:]
            sys.stderr.write(f"[shipwright.media.transcode] ffmpeg exited {proc.returncode}: {err_snippet}\n")
            raise RuntimeError(f"ffmpeg transcode failed (exit {proc.returncode}): {err_snippet or 'unknown error'}")

        if not os.path.isfile(out_path):
            raise RuntimeError("ffmpeg completed without creating an output file.")

        out_size = os.path.getsize(out_path)
        if out_size == 0:
            raise RuntimeError("ffmpeg produced an empty MP4 output file.")
        if out_size > MAX_TRANSCODE_BYTES:
            raise PayloadTooLargeError(
                f"Transcoded MP4 exceeds maximum size of {MAX_TRANSCODE_BYTES} bytes (25 MiB)."
            )

        with open(out_path, "rb") as out_fh:
            return out_fh.read()
