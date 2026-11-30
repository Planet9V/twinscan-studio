"""Telemetry Session Recording & Foxglove MCAP Playback REST API."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])


class StartRecordingBody(BaseModel):
    """Payload to start a live or simulated telemetry recording."""

    name: str = Field(default="", description="Human-readable session label.")


def _get_recorder(request: Request):
    """Resolve the shared TelemetryRecorder from TwinScanRuntimeState."""
    rt = getattr(request.app.state, "runtime", None)
    rec = getattr(rt, "telemetry_recorder", None) if rt is not None else None
    if rec is None:
        raise HTTPException(status_code=503, detail="Telemetry recorder is not initialized")
    return rt, rec


@router.get("/status")
async def telemetry_status(request: Request) -> Dict[str, Any]:
    """Return active recording state and saved session count."""
    _, rec = _get_recorder(request)
    return rec.status()


@router.post("/recordings/start")
async def start_telemetry_recording(body: StartRecordingBody, request: Request) -> Dict[str, Any]:
    """Start buffering live/simulator LiDAR, pose, battery, and event telemetry."""
    rt, rec = _get_recorder(request)
    return rec.start_recording(name=body.name, source_mode=str(getattr(rt, "source_mode", "simulator")))


@router.post("/recordings/stop")
async def stop_telemetry_recording(request: Request) -> Dict[str, Any]:
    """Stop active recording and persist the compressed session + metadata."""
    _, rec = _get_recorder(request)
    meta = rec.stop_recording()
    if meta is None:
        raise HTTPException(status_code=400, detail="No telemetry recording is currently active")
    return {"stopped": True, "session": meta}


@router.get("/recordings")
async def list_telemetry_recordings(request: Request) -> Dict[str, Any]:
    """List all saved telemetry sessions newest-first."""
    _, rec = _get_recorder(request)
    return {"sessions": rec.list_sessions(), "status": rec.status()}


@router.post("/recordings/sample")
async def create_sample_telemetry_recording(request: Request) -> Dict[str, Any]:
    """Generate a deterministic 15-second demo patrol mission for immediate playback."""
    _, rec = _get_recorder(request)
    session = rec.generate_sample_session()
    return {"session": session}


@router.post("/recordings/import")
async def import_telemetry_recording(request: Request, file: UploadFile = File(...)) -> Dict[str, Any]:
    """Import an ``.mcap`` or ``.jsonl`` / ``.jsonl.gz`` file into playback storage."""
    _, rec = _get_recorder(request)
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded telemetry file is empty")
    try:
        session = rec.import_bytes(file.filename or "imported.mcap", raw)
        return {"session": session}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/recordings/{session_id}/frames")
async def get_telemetry_frames(
    session_id: str,
    request: Request,
    start_ms: Optional[int] = None,
    end_ms: Optional[int] = None,
    stride: int = 1,
) -> Dict[str, Any]:
    """Return ordered telemetry frames for timeline scrubbing and visualization."""
    _, rec = _get_recorder(request)
    meta = rec.get_session_meta(session_id)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Telemetry session '{session_id}' not found")
    try:
        frames = rec.get_frames(session_id, start_ms=start_ms, end_ms=end_ms, stride=max(1, stride))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"session": meta, "frames": frames, "count": len(frames)}


@router.get("/recordings/{session_id}/export.mcap")
async def export_telemetry_mcap(session_id: str, request: Request) -> Response:
    """Export a recorded session as a Foxglove-compatible MCAP v0 binary file."""
    _, rec = _get_recorder(request)
    try:
        mcap_bytes = rec.export_mcap(session_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=mcap_bytes,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{session_id}.mcap"'},
    )


@router.get("/recordings/{session_id}/export.jsonl")
async def export_telemetry_jsonl(session_id: str, request: Request) -> Response:
    """Export a recorded session as plain JSON Lines."""
    _, rec = _get_recorder(request)
    try:
        text = rec.export_jsonl(session_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=text,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": f'attachment; filename="{session_id}.jsonl"'},
    )


@router.delete("/recordings/{session_id}")
async def delete_telemetry_recording(session_id: str, request: Request) -> Dict[str, Any]:
    """Delete a saved telemetry recording."""
    _, rec = _get_recorder(request)
    ok = rec.delete_session(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Telemetry session '{session_id}' not found")
    return {"deleted": True, "session_id": session_id}
