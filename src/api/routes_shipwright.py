"""FastAPI routes for the Shipwright SaaS <-> TwinScan Studio integration bridge."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from starlette.datastructures import UploadFile as StarletteUploadFile

from src.api.routes_microbit import _get_store
from src.app.config import get_settings
from src.db.shipwright_credentials import get_shipwright_credential
from src.integrations.shipwright_auth import (
    deliver_shipwright_webhook,
    extract_verified_workspace_id,
    get_shipwright_shared_secret,
    project_belongs_to_workspace,
)
from src.integrations.shipwright_envelope import (
    SCHEMA_VERSION,
    build_hardware_envelope_v2,
    sync_hardware_envelope_v2,
)
from src.integrations.shipwright_media import (
    MAX_ESPEAK_RATE,
    MAX_ESPEAK_TEXT_LEN,
    MAX_TRANSCODE_BYTES,
    MIN_ESPEAK_RATE,
    PayloadTooLargeError,
    detect_media_capabilities,
    synthesize_espeak_wav,
    transcode_video_bytes,
)
from src.microbit.bridge import build_xiao_platformio_zip
from src.microbit.cad_kernel import check_cad_collisions, export_cad_mesh
from src.microbit.catalog import validate_project_wiring
from src.microbit.pcb_exporter import export_gerbers_zip
from src.microbit.showcase_pro_duo import ensure_pro_duo_showcase_for_workspace
from src.microbit.web_research import run_hardware_web_research

router = APIRouter(prefix="/api/integrations/shipwright", tags=["shipwright"])

_SUPPORTED_JOBS = {"erc", "cad", "snapmaker_3mf", "pcb", "firmware"}


def _get_repo(request: Request) -> Any:
    runtime = getattr(request.app.state, "runtime", None)
    return getattr(request.app.state, "twin_repo", None) or getattr(runtime, "repo", None)


def _authorize(
    request: Request,
    authorization: Optional[str],
) -> Tuple[Optional[str], Dict[str, Any]]:
    repo = _get_repo(request)
    try:
        return extract_verified_workspace_id(authorization, repo=repo, required=True)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


class ShipwrightClaimInput(BaseModel):
    """Single engineering claim sent by Shipwright for live web verification."""

    id: str = Field(..., min_length=1, max_length=64)
    query: str = Field(..., min_length=2, max_length=400)
    claim_text: str = Field(default="", max_length=600)
    topic: str = Field(default="hardware", max_length=64)
    board_id: str = Field(default="xiao_esp32s3", max_length=32)


class VerifyClaimsRequest(BaseModel):
    """Batch request to verify engineering claims with Perplexity / OpenRouter web research."""

    claims: List[ShipwrightClaimInput] = Field(..., min_length=1, max_length=12)
    research_model: Optional[str] = Field(default=None, max_length=128)


class EnvelopeSyncRequest(BaseModel):
    """Bidirectional ``hardware.envelope/v2`` synchronization request."""

    envelope: Dict[str, Any]
    force: bool = False


class ShipwrightJobRequest(BaseModel):
    """Execute an isolated CAD, ERC, Snapmaker 3MF, PCB, or firmware generation job."""

    project_id: str = Field(..., min_length=1, max_length=64)
    callback_url: Optional[str] = Field(default=None, max_length=512)
    lease_id: Optional[str] = Field(default=None, max_length=64)
    include_artifact_b64: bool = Field(default=True)
    fmt: str = Field(default="stl", max_length=16)


class EspeakSynthesisRequest(BaseModel):
    """Offline ``espeak-ng`` narration request payload from Shipwright."""

    text: str = Field(..., min_length=1, max_length=MAX_ESPEAK_TEXT_LEN)
    rate: Optional[int] = Field(default=None, ge=MIN_ESPEAK_RATE, le=MAX_ESPEAK_RATE)
    speed: Optional[float] = Field(default=None, ge=0.25, le=4.0)
    voice: str = Field(default="en-us", min_length=1, max_length=32)
    format: str = Field(default="wav", max_length=16)


async def _read_transcode_input_bytes(request: Request) -> bytes:
    """Read raw video body or multipart file upload while enforcing the 25 MiB cap."""
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    raw_len = request.headers.get("content-length")
    if raw_len is not None:
        try:
            declared = int(raw_len)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header.") from exc
        limit = MAX_TRANSCODE_BYTES + (1024 * 1024 if content_type == "multipart/form-data" else 0)
        if declared > limit:
            raise HTTPException(
                status_code=413,
                detail=f"Video payload exceeds maximum size of {MAX_TRANSCODE_BYTES} bytes (25 MiB).",
            )

    if content_type == "multipart/form-data":
        form = await request.form()
        try:
            upload: Optional[StarletteUploadFile] = None
            candidate = form.get("file")
            if isinstance(candidate, StarletteUploadFile):
                upload = candidate
            else:
                for value in form.values():
                    if isinstance(value, StarletteUploadFile):
                        upload = value
                        break
            if upload is None:
                raise HTTPException(status_code=400, detail="Multipart request must include a video file field.")

            chunks: List[bytes] = []
            total = 0
            while True:
                chunk = await upload.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_TRANSCODE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Uploaded video exceeds maximum size of {MAX_TRANSCODE_BYTES} bytes (25 MiB).",
                    )
                chunks.append(chunk)
            return b"".join(chunks)
        finally:
            await form.close()

    chunks = []
    total = 0
    async for chunk in request.stream():
        if not chunk:
            continue
        total += len(chunk)
        if total > MAX_TRANSCODE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Video payload exceeds maximum size of {MAX_TRANSCODE_BYTES} bytes (25 MiB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/health")
async def shipwright_bridge_health(request: Request) -> Dict[str, Any]:
    """Report Shipwright integration bridge capabilities and Railway IPv6 readiness."""
    repo = _get_repo(request)
    media_caps = detect_media_capabilities()
    health_jobs = set(_SUPPORTED_JOBS)
    if media_caps["espeak"]:
        health_jobs.add("espeak")
    if media_caps["transcode"]:
        health_jobs.add("transcode")
    return {
        "ok": True,
        "service": "twinscan-shipwright-bridge",
        "schema_version": SCHEMA_VERSION,
        "auth_required": bool(get_shipwright_shared_secret(repo=repo)),
        "supported_jobs": sorted(health_jobs),
        "media": media_caps,
        "railway_host_env": os.environ.get("HOST", "0.0.0.0"),
        "railway_port_env": os.environ.get("PORT", "8000"),
    }


@router.post("/showcase/ensure")
async def ensure_shipwright_pro_duo_showcase(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Idempotently provision Unit A + Unit B Pro Duo showcase projects for the verified workspace."""
    workspace_id, _claims = _authorize(request, authorization)
    store = _get_store(request)
    cad_store = getattr(request.app.state, "cad_file_store", None)
    return ensure_pro_duo_showcase_for_workspace(
        store,
        workspace_id or "default",
        cad_store=cad_store,
    )


@router.get("/projects/{project_id}/envelope")
async def get_project_envelope_v2(
    request: Request,
    project_id: str,
    include_siblings: bool = True,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Export a project and its linked Pro Duo siblings as ``hardware.envelope/v2``."""
    workspace_id, _claims = _authorize(request, authorization)
    store = _get_store(request)
    try:
        envelope = build_hardware_envelope_v2(
            store,
            project_id,
            include_siblings=include_siblings,
            workspace_id=workspace_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"ok": True, "envelope": envelope}


@router.post("/envelope/sync")
async def sync_shipwright_envelope(
    request: Request,
    payload: EnvelopeSyncRequest,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Synchronize an incoming ``hardware.envelope/v2`` state payload into TwinScan Studio."""
    workspace_id, _claims = _authorize(request, authorization)
    store = _get_store(request)
    try:
        res = sync_hardware_envelope_v2(
            store,
            payload.envelope,
            force=payload.force,
            workspace_id=workspace_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if res.get("conflict"):
        raise HTTPException(status_code=409, detail=res.get("detail") or "Revision conflict.")
    return res


@router.post("/research/verify-claims")
async def verify_shipwright_claims(
    request: Request,
    payload: VerifyClaimsRequest,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Verify Shipwright design claims using Perplexity/OpenRouter Sonar or public web search."""
    _authorize(request, authorization)
    repo = _get_repo(request)
    raw_settings = (repo.get_settings_raw() if (repo is not None and hasattr(repo, "get_settings_raw")) else {}) or {}
    cfg = get_settings()
    or_key = (
        get_shipwright_credential("openrouter", "apiKey", repo=repo)
        or str(getattr(cfg, "openrouter_api_key", "") or "").strip()
        or None
    )
    or_res_model = str(
        raw_settings.get("openrouter_research_model") or getattr(cfg, "openrouter_research_model", "perplexity/sonar-pro")
    ).strip()
    pplx_key = (
        get_shipwright_credential("perplexity", "apiKey", repo=repo)
        or str(getattr(cfg, "perplexity_api_key", "") or "").strip()
        or None
    )
    pplx_base = str(raw_settings.get("perplexity_base_url") or getattr(cfg, "perplexity_base_url", "https://api.perplexity.ai")).strip()

    results: List[Dict[str, Any]] = []
    for claim in payload.claims:
        try:
            res = await run_hardware_web_research(
                query=claim.query,
                board_id=claim.board_id,
                mode="specs",
                research_model=payload.research_model,
                openrouter_api_key=or_key,
                openrouter_research_model=or_res_model,
                perplexity_api_key=pplx_key,
                perplexity_base_url=pplx_base,
            )
            citations = list(res.get("sources") or [])
            summary = str(res.get("summary") or res.get("answer") or "")
            status = "verified" if (citations or summary) else "unverified"
            results.append(
                {
                    "id": claim.id,
                    "status": status,
                    "provider": res.get("provider", "research"),
                    "summary": summary[:800],
                    "citations": citations[:5],
                    "component": res.get("component"),
                }
            )
        except Exception as exc:
            sys.stderr.write(f"[shipwright.verify_claims] Failed for claim {claim.id}: {exc}\n")
            results.append(
                {
                    "id": claim.id,
                    "status": "unverified",
                    "provider": "error",
                    "summary": f"Verification error: {exc}",
                    "citations": [],
                }
            )

    return {
        "ok": True,
        "verified_count": sum(1 for r in results if r["status"] == "verified"),
        "results": results,
    }


@router.post("/jobs/{job_type}")
async def run_shipwright_engineering_job(
    request: Request,
    job_type: str,
    payload: ShipwrightJobRequest,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Run an ERC, CAD STL, Snapmaker U1 3MF, PCB Gerber, or firmware ZIP job for Shipwright."""
    workspace_id, claims = _authorize(request, authorization)
    repo = _get_repo(request)
    kind = job_type.strip().lower()
    if kind not in _SUPPORTED_JOBS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported job_type {job_type!r}. Choose from {sorted(_SUPPORTED_JOBS)}.",
        )

    store = _get_store(request)
    proj = store.get_project(payload.project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail=f"Project not found: {payload.project_id}")
    if workspace_id is not None and not project_belongs_to_workspace(proj, workspace_id):
        raise HTTPException(status_code=403, detail=f"Cross-tenant access denied for project: {payload.project_id}")

    gate = getattr(request.app.state, "policy_gate", None)
    runtime = getattr(request.app.state, "runtime", None)
    estop_active = bool(getattr(runtime, "estop_active", False))
    if gate is not None:
        verdict = gate.evaluate(
            f"shipwright:job:{kind}",
            "read_only" if kind == "erc" else "twin_write",
            actor=str(claims.get("actor") or "shipwright_web"),
            project_id=payload.project_id,
            lease_id=payload.lease_id,
            estop_active=estop_active,
            args_summary=f"job={kind} project={payload.project_id}",
        )
        if verdict.get("decision") == "deny":
            raise HTTPException(status_code=423, detail="; ".join(verdict.get("reasons") or ["Blocked by PolicyGate."]))

    artifact_bytes: Optional[bytes] = None
    artifact_filename: Optional[str] = None
    summary: Dict[str, Any] = {}

    if kind == "erc":
        erc = validate_project_wiring(proj.get("attachments") or [], board_id=str(proj.get("board_id") or "xiao_esp32s3"))
        col = check_cad_collisions(proj)
        summary = {"erc": erc, "collisions": col}
    elif kind in {"cad", "snapmaker_3mf"}:
        fmt = "3mf" if kind == "snapmaker_3mf" else ("3mf" if payload.fmt.lower() == "3mf" else "stl")
        mesh_bytes, dfm = await asyncio.to_thread(
            export_cad_mesh,
            proj.get("cad_document") or {},
            board_id=str(proj.get("board_id") or "xiao_esp32s3"),
            fmt=fmt,
        )
        col = check_cad_collisions(proj)
        artifact_bytes = mesh_bytes
        artifact_filename = f"{proj['id']}.{fmt}"
        summary = {"dfm": dfm, "collisions": col, "printer_id": (proj.get("cad_document") or {}).get("printer_id")}
    elif kind == "pcb":
        zbytes, zname = await asyncio.to_thread(export_gerbers_zip, proj)
        artifact_bytes = zbytes
        artifact_filename = zname
        summary = {"gerbers": True, "filename": zname}
    elif kind == "firmware":
        zbytes, zname = await asyncio.to_thread(build_xiao_platformio_zip, proj)
        artifact_bytes = zbytes
        artifact_filename = zname
        summary = {"board_id": proj.get("board_id"), "filename": zname}

    out: Dict[str, Any] = {
        "ok": True,
        "job_type": kind,
        "project_id": proj["id"],
        "summary": summary,
    }
    if artifact_bytes is not None:
        out["artifact_filename"] = artifact_filename
        out["artifact_bytes_len"] = len(artifact_bytes)
        out["artifact_sha256"] = hashlib.sha256(artifact_bytes).hexdigest()
        if payload.include_artifact_b64:
            out["artifact_b64"] = base64.b64encode(artifact_bytes).decode("ascii")

    if payload.callback_url:
        webhook_payload = {k: v for k, v in out.items() if k != "artifact_b64"}
        try:
            out["webhook"] = await asyncio.to_thread(
                deliver_shipwright_webhook,
                payload.callback_url,
                f"shipwright.job.{kind}.completed",
                webhook_payload,
                secret=get_shipwright_shared_secret(repo=repo),
            )
        except Exception as exc:
            sys.stderr.write(f"[shipwright.jobs] Webhook delivery error: {exc}\n")
            out["webhook"] = {"ok": False, "error": str(exc)}

    return out


@router.post("/media/espeak")
async def synthesize_shipwright_espeak(
    request: Request,
    payload: EspeakSynthesisRequest,
    authorization: Optional[str] = Header(default=None),
) -> Response:
    """Synthesize Tier 2 offline voice narration via ``espeak-ng`` and return ``audio/wav``."""
    _authorize(request, authorization)
    if payload.format.strip().lower() != "wav":
        raise HTTPException(status_code=400, detail="Only format='wav' is supported for espeak-ng synthesis.")

    try:
        wav_bytes = await asyncio.to_thread(
            synthesize_espeak_wav,
            payload.text,
            rate=payload.rate,
            speed=payload.speed,
            voice=payload.voice,
        )
    except PayloadTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="espeak-ng synthesis timed out.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/media/transcode")
async def transcode_shipwright_media(
    request: Request,
    source_format: str = Query(default="webm", alias="from", max_length=16),
    target_format: str = Query(default="mp4", alias="to", max_length=16),
    authorization: Optional[str] = Header(default=None),
) -> Response:
    """Transcode a ``<= 25 MiB`` WebM video (raw body or multipart upload) into MP4 via ``ffmpeg``."""
    _authorize(request, authorization)
    raw_bytes = await _read_transcode_input_bytes(request)
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Video payload is empty.")

    try:
        mp4_bytes = await asyncio.to_thread(
            transcode_video_bytes,
            raw_bytes,
            source_format=source_format,
            target_format=target_format,
        )
    except PayloadTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="ffmpeg video transcode timed out.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return Response(
        content=mp4_bytes,
        media_type="video/mp4",
        headers={"Cache-Control": "no-store"},
    )
