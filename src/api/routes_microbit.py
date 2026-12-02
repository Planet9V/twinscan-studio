"""FastAPI router for the dedicated BBC micro:bit v2.2 3D Project Lab (/microbit)."""

from __future__ import annotations

import asyncio
import base64
import json
import sys
import uuid
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from src.db.shipwright_credentials import get_shipwright_credential
from src.integrations.shipwright_auth import (
    extract_verified_workspace_id,
    project_belongs_to_workspace,
)
from src.microbit.bridge import (
    build_xiao_platformio_zip,
    deploy_micropython_code,
    deploy_ssh_python_project,
    get_xiao_live_state,
    probe_board_hardware,
    probe_microbit_hardware,
    read_microbit_live_sensors,
    resolve_microbit_host,
    update_xiao_heartbeat,
)
from src.microbit import cad_kernel
from src.microbit.cad_kernel import (
    auto_clear_cad_collisions,
    build_pro_hardware_case_features,
    check_cad_collisions,
    evaluate_cad_document,
    export_cad_mesh,
    sanitize_cad_document,
    save_imported_mesh_file,
)
from src.microbit.catalog import (
    ACCESSORY_BY_ID,
    BOARD_PROFILES,
    MICROBIT_ACCESSORIES,
    MICROBIT_V2_PINS,
    STARTER_TEMPLATES,
    XIAO_BOARD_IDS,
    add_custom_component,
    delete_custom_component,
    generate_prototype_code,
)
from src.microbit.enclosure_cad import (
    auto_fit_enclosure_config,
    create_photo_shape_spec,
    export_enclosure_stl,
    sanitize_custom_shapes,
    sanitize_enclosure_config,
)
from src.microbit.interface_rules import evaluate_interface_connection
from src.microbit.pcb_exporter import (
    export_gerbers_zip,
    export_kicad_pcb,
    generate_carrier_pcb_layout,
)
from src.microbit.print_materials import HEAT_SET_INSERTS, PRINT_MATERIALS, PRINTER_PROFILES
from src.microbit.project_store import MicrobitProjectStore
from src.microbit.prototype_pack import (
    build_prototype_release_zip,
    build_prototype_summary,
    generate_mounting_template_svg,
)

router = APIRouter(prefix="/api/microbit", tags=["microbit"])


def _get_repo(request: Request) -> Any:
    runtime = getattr(request.app.state, "runtime", None)
    return getattr(request.app.state, "twin_repo", None) or getattr(runtime, "repo", None)


def _get_store(request: Request) -> MicrobitProjectStore:
    store = getattr(request.app.state, "microbit_store", None)
    if store is None:
        store = MicrobitProjectStore()
        repo = _get_repo(request)
        if repo is not None:
            store.attach_repository(repo)
        request.app.state.microbit_store = store
    return store


def _resolve_workspace_id(request: Request) -> Optional[str]:
    """Verify optional Shipwright Bearer JWT on ``/api/microbit/*`` and return ``workspace_id``."""
    auth_header = request.headers.get("authorization")
    if not auth_header:
        return None
    try:
        ws_id, _claims = extract_verified_workspace_id(
            auth_header,
            repo=_get_repo(request),
            required=False,
        )
        return ws_id
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def _get_scoped_project(
    request: Request,
    project_id: str,
    *,
    not_found_detail: str = "Hardware project not found.",
) -> Tuple[MicrobitProjectStore, Dict[str, Any], Optional[str]]:
    """Load a project and enforce multi-tenant ``workspace_id`` ownership when JWT is present."""
    workspace_id = _resolve_workspace_id(request)
    store = _get_store(request)
    proj = store.get_project(project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail=not_found_detail)
    if workspace_id is not None and not project_belongs_to_workspace(proj, workspace_id):
        raise HTTPException(
            status_code=403,
            detail="Cross-tenant access denied: project belongs to a different workspace.",
        )
    return store, proj, workspace_id


def _resolve_ai_keys(request: Request) -> Dict[str, Any]:
    """Resolve OpenRouter and Perplexity credentials (Shipwright Postgres -> app_settings -> config)."""
    from src.app.config import get_settings

    repo = _get_repo(request)
    raw_settings = (repo.get_settings_raw() if (repo is not None and hasattr(repo, "get_settings_raw")) else {}) or {}
    cfg = get_settings()
    or_key = (
        get_shipwright_credential("openrouter", "apiKey", repo=repo)
        or str(getattr(cfg, "openrouter_api_key", "") or "").strip()
        or None
    )
    pplx_key = (
        get_shipwright_credential("perplexity", "apiKey", repo=repo)
        or str(getattr(cfg, "perplexity_api_key", "") or "").strip()
        or None
    )
    or_model = str(
        raw_settings.get("openrouter_default_vision_model")
        or raw_settings.get("openrouter_model")
        or "google/gemini-2.5-flash"
    ).strip()
    or_res_model = str(
        raw_settings.get("openrouter_research_model")
        or getattr(cfg, "openrouter_research_model", "perplexity/sonar-pro")
    ).strip()
    pplx_base = str(
        raw_settings.get("perplexity_base_url")
        or getattr(cfg, "perplexity_base_url", "https://api.perplexity.ai")
    ).strip()
    return {
        "openrouter_api_key": or_key,
        "perplexity_api_key": pplx_key,
        "openrouter_model": or_model,
        "openrouter_research_model": or_res_model,
        "perplexity_base_url": pplx_base,
    }


class CreateMicrobitProjectRequest(BaseModel):
    """Create a new multi-board hardware prototype project."""

    name: str = Field(..., min_length=1, max_length=96)
    description: str = Field(default="", max_length=240)
    board_id: str = Field(default="microbit_v2", max_length=32)


class AttachmentItem(BaseModel):
    """Accessory attached to specific board pins with 1:1 mm 3D workbench placement."""

    id: Optional[str] = Field(default=None, max_length=32)
    accessory_id: str = Field(..., max_length=48)
    label: Optional[str] = Field(default=None, max_length=80)
    pin: str = Field(default="P0", max_length=16)
    secondary_pin: Optional[str] = Field(default=None, max_length=16)
    position_mm: Optional[List[float]] = Field(default=None)
    rotation_deg: Optional[List[float]] = Field(default=None)


class UpdateMicrobitProjectRequest(BaseModel):
    """Update a hardware project's board, metadata, attached accessories, CAD enclosure, or code."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=96)
    board_id: Optional[str] = Field(default=None, max_length=32)
    description: Optional[str] = Field(default=None, max_length=240)
    attachments: Optional[List[AttachmentItem]] = Field(default=None)
    sim_rules: Optional[List[Dict[str, Any]]] = Field(default=None)
    enclosure_config: Optional[Dict[str, Any]] = Field(default=None)
    custom_shapes: Optional[List[Dict[str, Any]]] = Field(default=None)
    cad_document: Optional[Dict[str, Any]] = Field(default=None)
    code: Optional[str] = Field(default=None, max_length=20000)


class PhotoShapeRequest(BaseModel):
    """Create a 3D-printable relief shape from a base64-encoded photo and target mm dimensions."""

    name: str = Field(default="Photo 3D Shape", max_length=64)
    image_b64: str = Field(..., min_length=16)
    width_mm: float = Field(default=42.0, ge=5.0, le=250.0)
    length_mm: float = Field(default=42.0, ge=5.0, le=250.0)
    height_mm: float = Field(default=8.0, ge=2.0, le=80.0)
    invert: bool = Field(default=False)


class ValidateConnectionRequest(BaseModel):
    """Evaluate whether a board pin/interface can be connected to a module port."""

    board_id: str = Field(default="microbit_v2", max_length=32)
    accessory_id: str = Field(..., max_length=48)
    target_pin: str = Field(..., max_length=24)
    target_role: str = Field(default="signal", max_length=16)
    attachment_id: Optional[str] = Field(default=None, max_length=32)
    existing_attachments: List[Dict[str, Any]] = Field(default_factory=list)


class CopilotChatRequest(BaseModel):
    """Natural-language or CLI instruction for the AI Hardware & CAD Co-Pilot."""

    message: str = Field(..., min_length=1, max_length=24000)
    canvas_context: Optional[Dict[str, Any]] = Field(default=None)
    lease_id: Optional[str] = Field(default=None, max_length=64)
    research_model: Optional[str] = Field(default=None, max_length=96)


class ParseDesignRequest(BaseModel):
    """Parse pasted full product specification / multi-unit BOM into a structured Blueprint."""

    filename: str = Field(default="design_spec.md", max_length=120)
    content: str = Field(..., min_length=4, max_length=260000)
    use_ai: bool = Field(default=False)
    enrich_web: bool = Field(default=False)


class BuildDesignRequest(BaseModel):
    """Assemble all selected units in a reviewed DesignBlueprint into linked canvas projects."""

    blueprint: Dict[str, Any]
    build_enclosures: bool = Field(default=True)
    generate_firmware: bool = Field(default=True)


class HardwareResearchRequest(BaseModel):
    """Direct web research request for modules, schematics, specs, and board code."""

    query: str = Field(..., min_length=2, max_length=600)
    mode: str = Field(default="auto", max_length=32)
    research_model: Optional[str] = Field(default=None, max_length=96)
    auto_add: bool = Field(default=False)


class AddResearchedComponentRequest(BaseModel):
    """Payload to register a researched module spec and wire it onto the 3D canvas."""

    component: Dict[str, Any]
    pin: Optional[str] = Field(default=None, max_length=24)


class DeployCodeRequest(BaseModel):
    """Deploy firmware/code to the active Hardware Basis target."""

    code: str = Field(..., min_length=1, max_length=20000)
    board_id: str = Field(default="microbit_v2", max_length=32)
    project_id: Optional[str] = Field(default=None, max_length=64)
    project_name: str = Field(default="prototype", max_length=96)
    host_robot_id: Optional[str] = Field(default=None, max_length=64)
    lease_id: Optional[str] = Field(default=None, max_length=64)


class XiaoHeartbeatRequest(BaseModel):
    """Heartbeat and serial telemetry payload posted by ``mac_xiao_bridge``."""

    connected: bool = True
    port: Optional[str] = None
    serial_number: Optional[str] = None
    line: Optional[str] = None
    telemetry: Dict[str, Any] = Field(default_factory=dict)


@router.get("/catalog")
async def get_microbit_catalog() -> Dict[str, Any]:
    """Return multi-board pinout schematics, Hiwonder + prototyping library, and templates."""
    return {
        "ok": True,
        "board": BOARD_PROFILES["microbit_v2"],
        "boards": BOARD_PROFILES,
        "pins": MICROBIT_V2_PINS,
        "accessories": MICROBIT_ACCESSORIES,
        "templates": STARTER_TEMPLATES,
    }


@router.get("/projects")
async def list_microbit_projects(request: Request) -> Dict[str, Any]:
    """List saved hardware prototype projects, filtered by verified JWT ``workspace_id``."""
    workspace_id = _resolve_workspace_id(request)
    projects = _get_store(request).list_projects()
    if workspace_id is not None:
        projects = [p for p in projects if project_belongs_to_workspace(p, workspace_id)]
    return {"ok": True, "projects": projects, "count": len(projects)}


@router.get("/projects/{project_id}")
async def get_microbit_project(request: Request, project_id: str) -> Dict[str, Any]:
    """Fetch a single hardware prototype project with tenant ownership enforcement."""
    _store, proj, _ws = _get_scoped_project(request, project_id, not_found_detail="micro:bit project not found.")
    return {"ok": True, "project": proj}


@router.post("/projects")
async def create_microbit_project(request: Request, payload: CreateMicrobitProjectRequest) -> Dict[str, Any]:
    """Create a new hardware prototype project for micro:bit v2.2, Raspberry Pi 5, or PuppyPi Pro."""
    workspace_id = _resolve_workspace_id(request)
    store = _get_store(request)
    proj = store.create_project(
        name=payload.name,
        description=payload.description,
        board_id=payload.board_id,
    )
    if workspace_id is not None:
        proj["workspace_id"] = workspace_id
        proj = store.save_project(proj)
    return {"ok": True, "project": proj}


@router.patch("/projects/{project_id}")
async def update_microbit_project(
    request: Request,
    project_id: str,
    payload: UpdateMicrobitProjectRequest,
) -> Dict[str, Any]:
    """Update a hardware project's target board, attached accessories, pins, or code."""
    store, proj, _ws = _get_scoped_project(request, project_id, not_found_detail="micro:bit project not found.")
    if payload.name is not None:
        proj["name"] = payload.name.strip()
    if payload.board_id is not None and payload.board_id in BOARD_PROFILES:
        proj["board_id"] = payload.board_id
    if payload.description is not None:
        proj["description"] = payload.description.strip()
    if payload.attachments is not None:
        cleaned = []
        for item in payload.attachments:
            spec = ACCESSORY_BY_ID.get(item.accessory_id)
            if not spec:
                continue
            entry: Dict[str, Any] = {
                "id": item.id or f"att_{uuid.uuid4().hex[:6]}",
                "accessory_id": item.accessory_id,
                "label": (item.label or spec["name"]).strip(),
                "pin": item.pin.upper(),
                "secondary_pin": item.secondary_pin.upper() if item.secondary_pin else spec.get("secondary_pin"),
            }
            if item.position_mm and len(item.position_mm) >= 3:
                entry["position_mm"] = [round(float(v), 1) for v in item.position_mm[:3]]
            if item.rotation_deg and len(item.rotation_deg) >= 3:
                entry["rotation_deg"] = [round(float(v), 1) for v in item.rotation_deg[:3]]
            cleaned.append(entry)
        proj["attachments"] = cleaned
    if payload.code is not None:
        proj["code"] = payload.code
    if payload.sim_rules is not None:
        proj["sim_rules"] = payload.sim_rules
    if payload.enclosure_config is not None:
        proj["enclosure_config"] = sanitize_enclosure_config(payload.enclosure_config)
    if payload.custom_shapes is not None:
        proj["custom_shapes"] = sanitize_custom_shapes(payload.custom_shapes)
    if payload.cad_document is not None:
        proj["cad_document"] = sanitize_cad_document(payload.cad_document)
    saved = store.save_project(proj)
    return {"ok": True, "project": saved}


@router.post("/projects/{project_id}/chat")
async def chat_with_microbit_copilot(
    request: Request,
    project_id: str,
    payload: CopilotChatRequest,
) -> Dict[str, Any]:
    """Chat with the AI Hardware Co-Pilot to wire 3D parts, update simulator rules, and write MicroPython."""
    from src.api.routes_policy import get_knowledge_store, get_policy_gate
    from src.microbit.ai_copilot import run_microbit_copilot_turn

    store, proj, _ws = _get_scoped_project(request, project_id, not_found_detail="micro:bit project not found.")

    ai_keys = _resolve_ai_keys(request)
    or_key = ai_keys["openrouter_api_key"]
    or_model = ai_keys["openrouter_model"]
    or_res_model = ai_keys["openrouter_research_model"]
    pplx_key = ai_keys["perplexity_api_key"]
    pplx_base = ai_keys["perplexity_base_url"]
    policy_gate = get_policy_gate(request)
    rag_context = (
        get_knowledge_store(request).retrieve_context(
            payload.message,
            board_id=str(proj.get("board_id") or "microbit_v2"),
            top_k=5,
        )
        if not payload.message.strip().startswith("/")
        else []
    )

    res = await run_microbit_copilot_turn(
        project=proj,
        user_message=payload.message,
        openrouter_api_key=or_key,
        openrouter_model=or_model,
        openrouter_research_model=or_res_model,
        perplexity_api_key=pplx_key,
        perplexity_base_url=pplx_base,
        research_model=payload.research_model,
        canvas_context=payload.canvas_context,
        policy_gate=policy_gate,
        lease_id=payload.lease_id,
        rag_context=rag_context,
    )
    proj["attachments"] = res["attachments"]
    proj["sim_rules"] = res["sim_rules"]
    proj["code"] = res["code"]
    if isinstance(res.get("enclosure_config"), dict):
        proj["enclosure_config"] = res["enclosure_config"]
    if isinstance(res.get("custom_shapes"), list):
        proj["custom_shapes"] = res["custom_shapes"]
    if isinstance(res.get("cad_document"), dict):
        proj["cad_document"] = sanitize_cad_document(res["cad_document"])
    history = list(proj.get("chat_history") or [])
    history.append({"role": "user", "text": payload.message})
    history.append({"role": "assistant", "text": res["assistant_reply"]})
    proj["chat_history"] = history[-30:]

    saved = store.save_project(proj)
    out_chat: Dict[str, Any] = {
        "ok": True,
        "assistant_reply": res["assistant_reply"],
        "provider": res.get("provider"),
        "client_action": res.get("client_action"),
        "tool_trace": res.get("tool_trace") or [],
        "pending_approvals": res.get("pending_approvals") or [],
        "research_report": res.get("research_report"),
        "design_blueprint": res.get("design_blueprint"),
        "project": saved,
    }
    if "accessories" in res:
        out_chat["accessories"] = res["accessories"]
    return out_chat


@router.get("/research/models")
async def list_hardware_research_models(request: Request) -> Dict[str, Any]:
    """List supported Perplexity Direct, OpenRouter Perplexity/Online, and Public Web research models."""
    from src.microbit.web_research import RESEARCH_MODEL_OPTIONS

    ai_keys = _resolve_ai_keys(request)
    or_key = str(ai_keys["openrouter_api_key"] or "").strip()
    pplx_key = str(ai_keys["perplexity_api_key"] or "").strip()
    return {
        "ok": True,
        "models": RESEARCH_MODEL_OPTIONS,
        "providers": {
            "openrouter_configured": bool(or_key and or_key != "your_openrouter_api_key_here"),
            "perplexity_direct_configured": bool(pplx_key and pplx_key != "your_perplexity_api_key_here"),
            "public_web_enabled": True,
        },
    }


@router.post("/projects/{project_id}/research")
async def run_project_hardware_research(
    request: Request,
    project_id: str,
    payload: HardwareResearchRequest,
) -> Dict[str, Any]:
    """Run live internet research via Perplexity Direct, OpenRouter Perplexity, or Public Web."""
    from src.api.routes_policy import get_policy_gate
    from src.microbit.ai_copilot import compile_rules_to_board_code
    from src.microbit.web_research import (
        register_and_place_researched_component,
        run_hardware_web_research,
    )

    store, proj, _ws = _get_scoped_project(request, project_id)

    ai_keys = _resolve_ai_keys(request)
    or_key = ai_keys["openrouter_api_key"]
    or_res_model = ai_keys["openrouter_research_model"]
    pplx_key = ai_keys["perplexity_api_key"]
    pplx_base = ai_keys["perplexity_base_url"]

    gate = get_policy_gate(request)
    if gate is not None:
        gate.evaluate(
            "research_web",
            "read",
            actor="hardware_lab_ui",
            project_id=project_id,
            args_summary=payload.query[:160],
        )

    board_id = str(proj.get("board_id") or "microbit_v2")
    report = await run_hardware_web_research(
        query=payload.query,
        board_id=board_id,
        mode=payload.mode,
        research_model=payload.research_model,
        openrouter_api_key=or_key,
        openrouter_research_model=or_res_model,
        perplexity_api_key=pplx_key,
        perplexity_base_url=pplx_base,
    )

    placed: Optional[Dict[str, Any]] = None
    saved = proj
    if payload.auto_add and report.get("discovered_components"):
        placed = register_and_place_researched_component(proj, report["discovered_components"][0])
        if placed.get("ok"):
            proj["attachments"] = placed["attachments"]
            proj["code"] = compile_rules_to_board_code(
                proj["attachments"],
                proj.get("sim_rules") or [],
                board_id=board_id,
                project_name=str(proj.get("name") or "Prototype"),
            )
            saved = store.save_project(proj)

    return {
        "ok": True,
        "report": report,
        "placed": placed,
        "accessories": MICROBIT_ACCESSORIES,
        "project": saved,
    }


@router.post("/projects/{project_id}/research/add-component")
async def add_researched_component_to_project(
    request: Request,
    project_id: str,
    payload: AddResearchedComponentRequest,
) -> Dict[str, Any]:
    """Register a researched module in the custom library and wire it onto the active 3D canvas."""
    from src.api.routes_policy import get_policy_gate
    from src.microbit.ai_copilot import compile_rules_to_board_code
    from src.microbit.web_research import register_and_place_researched_component

    store, proj, _ws = _get_scoped_project(request, project_id)

    gate = get_policy_gate(request)
    if gate is not None:
        gate.evaluate(
            "research:add_component",
            "mutate_sim",
            actor="hardware_lab_ui",
            project_id=project_id,
            args_summary=str(payload.component.get("name") or "")[:120],
        )

    res = register_and_place_researched_component(proj, payload.component, pin_override=payload.pin)
    board_id = str(proj.get("board_id") or "microbit_v2")
    if res.get("ok"):
        proj["attachments"] = res["attachments"]
        proj["code"] = compile_rules_to_board_code(
            proj["attachments"],
            proj.get("sim_rules") or [],
            board_id=board_id,
            project_name=str(proj.get("name") or "Prototype"),
        )
    saved = store.save_project(proj)
    return {
        "ok": bool(res.get("ok")),
        "component": res.get("component"),
        "attachment": res.get("attachment"),
        "verdict": res.get("verdict"),
        "accessories": MICROBIT_ACCESSORIES,
        "project": saved,
    }


@router.delete("/projects/{project_id}")
async def delete_microbit_project(request: Request, project_id: str) -> Dict[str, Any]:
    """Delete a micro:bit prototype project with multi-tenant workspace ownership enforcement."""
    workspace_id = _resolve_workspace_id(request)
    store = _get_store(request)
    existing = store.get_project(project_id)
    if existing is not None and workspace_id is not None and not project_belongs_to_workspace(existing, workspace_id):
        raise HTTPException(
            status_code=403,
            detail="Cross-tenant access denied: project belongs to a different workspace.",
        )
    removed = store.delete_project(project_id)
    return {"ok": True, "removed": removed}


@router.post("/projects/{project_id}/generate-code")
async def generate_project_code(request: Request, project_id: str) -> Dict[str, Any]:
    """Auto-generate MicroPython code for all accessories attached to this project."""
    store, proj, _ws = _get_scoped_project(request, project_id, not_found_detail="micro:bit project not found.")
    code = generate_prototype_code(
        proj.get("attachments") or [],
        project_name=proj.get("name") or "Prototype",
        board_id=str(proj.get("board_id") or "microbit_v2"),
    )
    proj["code"] = code
    saved = store.save_project(proj)
    return {"ok": True, "code": code, "project": saved}


@router.post("/projects/{project_id}/enclosure/auto-fit")
async def auto_fit_project_enclosure(request: Request, project_id: str) -> Dict[str, Any]:
    """Auto-fit a parametric 3D-printable enclosure around the project's live 3D hardware layout."""
    store, proj, _ws = _get_scoped_project(request, project_id)
    fitted = auto_fit_enclosure_config(
        str(proj.get("board_id") or "microbit_v2"),
        proj.get("attachments") or [],
        proj.get("custom_shapes") or [],
        existing=proj.get("enclosure_config"),
    )
    proj["enclosure_config"] = fitted
    saved = store.save_project(proj)
    return {"ok": True, "enclosure_config": saved["enclosure_config"], "project": saved}


@router.post("/projects/{project_id}/enclosure/export.stl")
async def export_project_enclosure_stl(request: Request, project_id: str) -> Response:
    """Export the project's parametric enclosure and custom 3D shapes as a slicer-ready binary STL (mm)."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    cfg = proj.get("enclosure_config") or auto_fit_enclosure_config(
        str(proj.get("board_id") or "microbit_v2"),
        proj.get("attachments") or [],
        proj.get("custom_shapes") or [],
    )
    stl_bytes, stats = await asyncio.to_thread(
        export_enclosure_stl,
        cfg,
        proj.get("custom_shapes") or [],
    )
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(proj.get("name") or "enclosure"))[:40]
    return Response(
        content=stl_bytes,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}_enclosure.stl"',
            "X-STL-Stats": json.dumps(stats),
            "Access-Control-Expose-Headers": "X-STL-Stats, Content-Disposition",
        },
    )


@router.post("/projects/{project_id}/shapes/from-photo")
async def create_shape_from_photo(
    request: Request,
    project_id: str,
    payload: PhotoShapeRequest,
) -> Dict[str, Any]:
    """Convert an uploaded reference photo into a metric 3D-printable relief shape in the project."""
    store, proj, _ws = _get_scoped_project(request, project_id)
    try:
        raw_b64 = payload.image_b64.split(",")[-1]
        img_bytes = base64.b64decode(raw_b64)
        shape = create_photo_shape_spec(
            img_bytes,
            name=payload.name,
            width_mm=payload.width_mm,
            length_mm=payload.length_mm,
            height_mm=payload.height_mm,
            invert=payload.invert,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Photo-to-3D conversion failed: {exc}") from exc
    shapes = list(proj.get("custom_shapes") or [])
    shapes.append(shape)
    proj["custom_shapes"] = sanitize_custom_shapes(shapes)
    saved = store.save_project(proj)
    return {"ok": True, "shape": shape, "project": saved}


@router.get("/cad/materials")
async def get_cad_materials_and_printers() -> Dict[str, Any]:
    """Return 3D-printing engineering materials, printer build volumes, and heat-set insert specs."""
    return {
        "ok": True,
        "materials": list(PRINT_MATERIALS.values()),
        "printers": list(PRINTER_PROFILES.values()),
        "heat_set_inserts": HEAT_SET_INSERTS,
    }


@router.post("/projects/{project_id}/cad/pro-case")
async def generate_pro_hardware_case(request: Request, project_id: str) -> Dict[str, Any]:
    """Generate a real CSG Boolean Feature Tree (Shell + M3 Heat-Set Bosses + Auto Cutouts + Vents)."""
    store, proj, _ws = _get_scoped_project(request, project_id)
    doc = sanitize_cad_document(proj.get("cad_document"))
    doc["features"] = build_pro_hardware_case_features(
        str(proj.get("board_id") or "microbit_v2"),
        proj.get("attachments") or [],
        material_id=doc["material_id"],
    )
    proj["cad_document"] = doc
    _, dfm, _ = await asyncio.to_thread(evaluate_cad_document, doc, board_id=str(proj.get("board_id") or "microbit_v2"))
    saved = store.save_project(proj)
    return {"ok": True, "dfm": dfm, "project": saved}


@router.post("/projects/{project_id}/cad/import-mesh")
async def import_cad_mesh_feature(
    request: Request,
    project_id: str,
    file: UploadFile = File(...),
    operation: str = Form("join"),
) -> Dict[str, Any]:
    """Import an external .STL, .OBJ, or .GLB mesh into the project's CSG Feature Tree."""
    store, proj, _ws = _get_scoped_project(request, project_id)
    raw = await file.read()
    try:
        meta = await asyncio.to_thread(save_imported_mesh_file, file.filename or "import.stl", raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    doc = sanitize_cad_document(proj.get("cad_document"))
    op = operation.strip().lower()
    if op not in {"join", "cut", "intersect"}:
        op = "join"
    feat = {
        "id": f"ft_{uuid.uuid4().hex[:6]}",
        "name": f"Import: {meta['mesh_filename']}",
        "kind": "imported_mesh",
        "operation": op,
        "enabled": True,
        "size_mm": meta["size_mm"],
        "position_mm": [0.0, 0.0, 0.0],
        "rotation_deg": [0.0, 0.0, 0.0],
        "mesh_file_id": meta["mesh_file_id"],
        "mesh_filename": meta["mesh_filename"],
        "scale": 1.0,
    }
    doc["features"].append(feat)
    proj["cad_document"] = sanitize_cad_document(doc)
    saved = store.save_project(proj)
    return {"ok": True, "imported": meta, "feature": feat, "project": saved}


@router.post("/projects/{project_id}/cad/evaluate")
async def evaluate_project_cad(request: Request, project_id: str) -> Dict[str, Any]:
    """Evaluate the CSG Feature Tree and return full DFM printability telemetry."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    doc = sanitize_cad_document(proj.get("cad_document"))
    _, dfm, _ = await asyncio.to_thread(
        evaluate_cad_document,
        doc,
        board_id=str(proj.get("board_id") or "microbit_v2"),
    )
    return {"ok": True, "dfm": dfm}


class PhotoCadFeatureRequest(BaseModel):
    """Add a Photo-to-3D Emboss (JOIN) or Deboss (CUT) feature directly into the CSG Feature Tree."""

    name: str = Field(default="Photo Relief", max_length=64)
    image_b64: str = Field(..., min_length=16)
    operation: str = Field(default="join", max_length=16)
    width_mm: float = Field(default=36.0, ge=5.0, le=200.0)
    length_mm: float = Field(default=36.0, ge=5.0, le=200.0)
    height_mm: float = Field(default=4.0, ge=1.0, le=40.0)
    invert: bool = Field(default=False)


@router.post("/projects/{project_id}/cad/photo-feature")
async def add_photo_cad_feature(
    request: Request,
    project_id: str,
    payload: PhotoCadFeatureRequest,
) -> Dict[str, Any]:
    """Convert an uploaded picture into a JOIN (emboss) or CUT (deboss) CSG Feature Tree item."""
    store, proj, _ws = _get_scoped_project(request, project_id)
    try:
        img_bytes = base64.b64decode(payload.image_b64.split(",")[-1])
        shp = create_photo_shape_spec(
            img_bytes,
            name=payload.name,
            width_mm=payload.width_mm,
            length_mm=payload.length_mm,
            height_mm=payload.height_mm,
            invert=payload.invert,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Photo-to-3D feature failed: {exc}") from exc

    doc = sanitize_cad_document(proj.get("cad_document"))
    op = payload.operation.strip().lower()
    if op not in {"join", "cut", "intersect"}:
        op = "join"
    feat = {
        "id": f"ft_{uuid.uuid4().hex[:6]}",
        "name": shp["name"],
        "kind": "photo_relief",
        "operation": op,
        "enabled": True,
        "size_mm": shp["size_mm"],
        "position_mm": [0.0, 0.0, 2.0],
        "rotation_deg": [0.0, 0.0, 0.0],
        "heightmap_b64": shp.get("heightmap_b64"),
    }
    doc["features"].append(feat)
    proj["cad_document"] = sanitize_cad_document(doc)
    saved = store.save_project(proj)
    return {"ok": True, "feature": feat, "project": saved}


@router.get("/projects/{project_id}/cad/preview.glb")
async def get_project_cad_preview_glb(
    request: Request,
    project_id: str,
    plate: bool = False,
    overhang: bool = False,
) -> Response:
    """Stream the exact manifold3d boolean-evaluated CAD solid as a Three.js-ready .GLB."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    doc = sanitize_cad_document(proj.get("cad_document"))
    glb_bytes, dfm = await asyncio.to_thread(
        export_cad_mesh,
        doc,
        board_id=str(proj.get("board_id") or "microbit_v2"),
        fmt="glb",
        for_viewport_glb=True,
        print_plate_mode=plate,
        show_overhang_heatmap=overhang,
    )
    return Response(
        content=glb_bytes,
        media_type="model/gltf-binary",
        headers={
            "Cache-Control": "no-store",
            "X-CAD-DFM": json.dumps({k: v for k, v in dfm.items() if k not in {"material", "printer"}}),
            "Access-Control-Expose-Headers": "X-CAD-DFM",
        },
    )


@router.post("/projects/{project_id}/cad/export/{fmt}")
async def export_project_cad_file(
    request: Request,
    project_id: str,
    fmt: str,
    plate: bool = True,
) -> Response:
    """Export the evaluated CSG solid as .3mf, .stl, .glb, or .step (with optional shrinkage compensation)."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    clean_fmt = fmt.lower().lstrip(".")
    if clean_fmt not in {"stl", "3mf", "glb", "step"}:
        raise HTTPException(status_code=400, detail="Supported formats: stl, 3mf, glb, step.")
    doc = sanitize_cad_document(proj.get("cad_document"))
    board_id = str(proj.get("board_id") or "microbit_v2")
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(proj.get("name") or "cad_enclosure"))[:40]

    if clean_fmt == "step":
        export_step_fn = getattr(cad_kernel, "export_cad_step_bytes", None)
        if export_step_fn is None:
            raise HTTPException(status_code=501, detail="STEP export kernel is not available.")
        try:
            step_bytes = await asyncio.to_thread(export_step_fn, doc, board_id=board_id)
        except Exception as exc:
            sys.stderr.write(f"[api.microbit.cad_export_step] Error: {exc}\n")
            raise HTTPException(status_code=500, detail=f"STEP export failed: {exc}") from exc
        return Response(
            content=step_bytes,
            media_type="application/step",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}_{doc["material_id"]}.step"',
                "Access-Control-Expose-Headers": "Content-Disposition",
            },
        )

    data, dfm = await asyncio.to_thread(
        export_cad_mesh,
        doc,
        board_id=board_id,
        fmt=clean_fmt,
        for_viewport_glb=False,
        print_plate_mode=plate and bool(doc.get("split_lid_enabled")),
    )
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}_{doc["material_id"]}.{clean_fmt}"',
            "X-CAD-DFM": json.dumps({k: v for k, v in dfm.items() if k not in {"material", "printer"}}),
            "Access-Control-Expose-Headers": "X-CAD-DFM, Content-Disposition",
        },
    )


@router.get("/projects/{project_id}/prototype/summary")
async def get_project_prototype_summary(request: Request, project_id: str) -> Dict[str, Any]:
    """Return live 4-gate engineering readiness, power budget, BOM, wire cut list & bring-up checklist."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    summary = await asyncio.to_thread(build_prototype_summary, proj)
    return {"ok": True, **summary}


@router.get("/projects/{project_id}/prototype/template.svg")
async def get_project_mounting_template_svg(request: Request, project_id: str) -> Response:
    """Download a true 1:1 millimeter-scale SVG drill and mounting fit-check template."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    svg_text = await asyncio.to_thread(generate_mounting_template_svg, proj)
    return Response(
        content=svg_text,
        media_type="image/svg+xml",
        headers={
            "Content-Disposition": 'attachment; filename="mounting_template_1to1.svg"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.post("/projects/{project_id}/prototype/export.zip")
async def export_project_prototype_zip(request: Request, project_id: str) -> Response:
    """Download the complete Open-Source Hardware Maker Release Package (.zip)."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    zip_bytes, filename = await asyncio.to_thread(build_prototype_release_zip, proj)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.get("/projects/{project_id}/pcb/layout")
async def get_project_pcb_layout(request: Request, project_id: str) -> Dict[str, Any]:
    """Generate and return 2-layer carrier PCB geometry, traces, vias, and DRC checks."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    layout = await asyncio.to_thread(generate_carrier_pcb_layout, proj)
    return {"ok": True, **layout}


@router.get("/projects/{project_id}/pcb/gerbers.zip")
async def download_project_pcb_gerbers(request: Request, project_id: str) -> Response:
    """Download JLCPCB/PCBWay-ready RS-274X Gerber + Excellon NC Drill + BOM/CPL archive."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    zbytes, zname = await asyncio.to_thread(export_gerbers_zip, proj)
    return Response(
        content=zbytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{zname}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.get("/projects/{project_id}/pcb/kicad")
async def download_project_kicad_pcb(request: Request, project_id: str) -> Response:
    """Download an editable KiCad 8/9 S-expression .kicad_pcb file."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    kicad_txt, kicad_name = await asyncio.to_thread(export_kicad_pcb, proj)
    return Response(
        content=kicad_txt,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{kicad_name}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.get("/projects/{project_id}/cad/collisions")
async def get_project_cad_collisions(
    request: Request,
    project_id: str,
    clearance_mm: float = 0.0,
) -> Dict[str, Any]:
    """Run real 3D solid boolean interference (hardware ^ enclosure) on the live project."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    report = await asyncio.to_thread(check_cad_collisions, proj, max(0.0, min(5.0, float(clearance_mm))))
    return {"ok": True, **report}


@router.post("/projects/{project_id}/cad/auto-clear")
async def auto_clear_project_cad_collisions(request: Request, project_id: str) -> Dict[str, Any]:
    """Carve material-tolerance clearance pockets for any colliding hardware components."""
    store, proj, _ws = _get_scoped_project(request, project_id)
    result = await asyncio.to_thread(auto_clear_cad_collisions, proj)
    proj["cad_document"] = result["cad_document"]
    saved = store.save_project(proj)
    _, dfm, _ = await asyncio.to_thread(
        evaluate_cad_document, saved["cad_document"], board_id=str(saved.get("board_id") or "microbit_v2")
    )
    return {
        "ok": True,
        "added_cuts": result["added_cuts"],
        "before": result["before"],
        "after": result["after"],
        "dfm": dfm,
        "project": saved,
    }


class CreateCustomComponentRequest(BaseModel):
    """User-defined custom hardware component specification."""

    name: str = Field(..., min_length=2, max_length=64)
    category: str = Field(default="sensor")
    dimensions_mm: List[float] = Field(default_factory=lambda: [30.0, 22.0, 10.0])
    voltage_v: float = Field(default=3.3, ge=1.8, le=24.0)
    current_ma: float = Field(default=25.0, ge=0.0, le=5000.0)
    unit_cost_usd: float = Field(default=4.5, ge=0.0, le=2000.0)
    protocol: str = Field(default="Digital GPIO")
    color_hex: str = Field(default="#14b8a6")
    i2c_address: Optional[str] = None
    summary: Optional[str] = None


@router.post("/catalog/custom")
async def create_custom_catalog_component(payload: CreateCustomComponentRequest) -> Dict[str, Any]:
    """Create and persist a user-defined custom hardware component."""
    spec = add_custom_component(payload.model_dump())
    return {"ok": True, "component": spec, "accessories": MICROBIT_ACCESSORIES}


@router.delete("/catalog/custom/{part_id}")
async def remove_custom_catalog_component(part_id: str) -> Dict[str, Any]:
    """Delete a previously created custom hardware component."""
    removed = delete_custom_component(part_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Custom component not found or is a built-in catalog item.")
    return {"ok": True, "removed": part_id, "accessories": MICROBIT_ACCESSORIES}


class VisualReviewRequest(BaseModel):
    """Request an AI visual + DFM + ERC review of the current 3D workbench canvas."""

    canvas_image_b64: Optional[str] = Field(default=None)


class DatasheetExtractRequest(BaseModel):
    """Create a custom part from pasted/uploaded datasheet text or image."""

    filename: str = Field(default="sensor_datasheet.txt", max_length=120)
    raw_text: str = Field(default="", max_length=12000)
    image_b64: Optional[str] = Field(default=None)


@router.post("/projects/{project_id}/copilot/visual-review")
async def run_project_visual_review(
    request: Request,
    project_id: str,
    payload: VisualReviewRequest,
) -> Dict[str, Any]:
    """Run multimodal OpenRouter Vision + deterministic CAD/ERC review on the active project."""
    from src.microbit.multimodal_critic import run_visual_layout_critic

    _store, proj, _ws = _get_scoped_project(request, project_id)
    ai_keys = _resolve_ai_keys(request)
    return await run_visual_layout_critic(
        proj,
        payload.canvas_image_b64,
        openrouter_api_key=ai_keys["openrouter_api_key"],
        openrouter_model=ai_keys["openrouter_model"],
    )


@router.post("/design/parse")
async def parse_full_design_text(request: Request, payload: ParseDesignRequest) -> Dict[str, Any]:
    """Parse pasted Markdown/Text/CSV/JSON design specification into a multi-unit Blueprint."""
    from src.microbit.design_importer import parse_design_document

    ai_keys = _resolve_ai_keys(request)
    merged_settings = {
        "openrouter_api_key": ai_keys["openrouter_api_key"] or "",
        "perplexity_api_key": ai_keys["perplexity_api_key"] or "",
        "perplexity_base_url": ai_keys["perplexity_base_url"],
    }
    try:
        blueprint = await parse_design_document(
            payload.content,
            filename=payload.filename,
            use_ai=payload.use_ai,
            enrich_web=payload.enrich_web,
            settings=merged_settings,
        )
        return {"ok": True, "blueprint": blueprint}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/design/parse-file")
async def parse_full_design_file(
    request: Request,
    file: UploadFile = File(...),
    use_ai: bool = Form(default=False),
    enrich_web: bool = Form(default=False),
) -> Dict[str, Any]:
    """Upload a full design specification file (.md, .txt, .csv, .json) and parse units & enclosures."""
    from src.microbit.design_importer import MAX_DESIGN_BYTES, parse_design_document

    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_DESIGN_BYTES:
        raise HTTPException(status_code=400, detail="Design file exceeds 512 KB size limit.")
    content = raw_bytes.decode("utf-8", errors="replace")

    ai_keys = _resolve_ai_keys(request)
    merged_settings = {
        "openrouter_api_key": ai_keys["openrouter_api_key"] or "",
        "perplexity_api_key": ai_keys["perplexity_api_key"] or "",
        "perplexity_base_url": ai_keys["perplexity_base_url"],
    }
    try:
        blueprint = await parse_design_document(
            content,
            filename=file.filename or "design_spec.md",
            use_ai=use_ai,
            enrich_web=enrich_web,
            settings=merged_settings,
        )
        return {"ok": True, "blueprint": blueprint}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/design/build")
async def build_design_units_on_canvas(request: Request, payload: BuildDesignRequest) -> Dict[str, Any]:
    """Assemble all units in a reviewed DesignBlueprint into linked canvas projects + CAD enclosures."""
    from src.microbit.design_importer import assemble_design_blueprint

    workspace_id = _resolve_workspace_id(request)
    store = _get_store(request)
    try:
        result = await asyncio.to_thread(
            assemble_design_blueprint,
            store,
            payload.blueprint,
            build_enclosures=payload.build_enclosures,
            generate_firmware=payload.generate_firmware,
        )
        if workspace_id is not None and isinstance(result.get("created_projects"), list):
            scoped_projects: List[Dict[str, Any]] = []
            for created in result["created_projects"]:
                if isinstance(created, dict) and created.get("id"):
                    created["workspace_id"] = workspace_id
                    scoped_projects.append(store.save_project(created))
            result["created_projects"] = scoped_projects
        return {"ok": True, "accessories": MICROBIT_ACCESSORIES, **result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/catalog/from-datasheet")
async def create_component_from_datasheet(
    request: Request,
    payload: DatasheetExtractRequest,
) -> Dict[str, Any]:
    """Extract specs from a sensor datasheet (text/image), register custom part, and generate driver."""
    from src.microbit.multimodal_critic import extract_component_from_datasheet

    ai_keys = _resolve_ai_keys(request)
    res = await extract_component_from_datasheet(
        filename=payload.filename,
        raw_text=payload.raw_text,
        image_b64=payload.image_b64,
        openrouter_api_key=ai_keys["openrouter_api_key"],
        openrouter_model=ai_keys["openrouter_model"],
    )
    return {**res, "accessories": MICROBIT_ACCESSORIES}


@router.post("/validate-connection")
async def validate_interface_connection(payload: ValidateConnectionRequest) -> Dict[str, Any]:
    """Validate whether a board interface pin can be connected to a hardware module."""
    verdict = evaluate_interface_connection(
        board_id=payload.board_id,
        accessory_id=payload.accessory_id,
        target_pin=payload.target_pin,
        target_role=payload.target_role,
        existing_attachments=payload.existing_attachments,
        attachment_id=payload.attachment_id,
    )
    return {"ok": True, **verdict}


@router.get("/hardware/status")
async def get_microbit_hardware_status(
    request: Request,
    board_id: str = "microbit_v2",
    host_robot_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Probe target hardware readiness across micro:bit, XIAO MG24 Sense, Raspberry Pi, or PuppyPi."""
    robot_store = getattr(request.app.state, "robot_store", None)
    try:
        res = await asyncio.to_thread(probe_board_hardware, board_id, robot_store, host_robot_id)
        return {"ok": True, **res}
    except Exception as exc:
        sys.stderr.write(f"[api.hardware.status] Warning: {exc}\n")
        return {"ok": False, "connected": False, "board_id": board_id, "error": str(exc)}


@router.post("/hardware/deploy")
async def deploy_to_microbit(request: Request, payload: DeployCodeRequest) -> Dict[str, Any]:
    """Deploy board-specific firmware/code (micro:bit USB, Pi/PuppyPi SSH, or XIAO MG24 Arduino/Bridge)."""
    bid = str(payload.board_id or "microbit_v2")
    gate = getattr(request.app.state, "policy_gate", None)
    runtime = getattr(request.app.state, "runtime", None)
    estop_active = bool(getattr(runtime, "estop_active", False))
    if gate is not None:
        verdict = gate.evaluate(
            f"hardware:deploy:{bid}",
            "privileged_hw",
            actor="hardware_lab_ui",
            project_id=payload.project_id,
            lease_id=payload.lease_id,
            estop_active=estop_active,
            args_summary=f"board={bid} project={payload.project_name}",
        )
        if verdict.get("decision") == "deny":
            raise HTTPException(
                status_code=423,
                detail="; ".join(verdict.get("reasons") or ["Deploy blocked by PolicyGate."]),
            )

    if bid in XIAO_BOARD_IDS or bid == "esp32_cam_ov2640":
        profile = BOARD_PROFILES.get(bid) or BOARD_PROFILES["xiao_mg24_sense"]
        dl = f"/api/microbit/projects/{payload.project_id}/firmware/platformio.zip" if payload.project_id else None
        live = get_xiao_live_state()
        usb_ids = profile.get("usb_ids") or {}
        vid_pid = f"{str(usb_ids.get('vid', '0x2886')).replace('0x', '')}:{str(usb_ids.get('pid', '0x0062')).replace('0x', '')}"
        return {
            "ok": True,
            "board_id": bid,
            "deploy_mode": "usb_arduino",
            "host_name": live.get("port") or f"MacBook USB (/dev/cu.usbmodem* · {vid_pid})",
            "download_url": dl,
            "webserial_baud": 115200,
            "bridge_cmd": ".venv/bin/python -m src.bridge.mac_xiao_bridge",
            "upload": f"Arduino C++ (.ino) + PlatformIO firmware ready for {profile['name']}.",
            "boot": "Flash via Arduino IDE / PlatformIO bundle or connect WebSerial @ 115200 baud.",
        }

    robot_store = getattr(request.app.state, "robot_store", None)
    try:
        ip, user, pw, host_name = resolve_microbit_host(robot_store, payload.host_robot_id)
        if bid in {"rpi5_16gb", "rpi4_8gb", "rpi_zero2w", "universal_pi", "puppypi_pro"}:
            res = await asyncio.to_thread(
                deploy_ssh_python_project,
                ip,
                user,
                pw,
                payload.project_name,
                payload.code,
                is_ros2=(bid == "puppypi_pro"),
            )
            return {"ok": bool(res.get("ok")), "board_id": bid, "host_name": host_name, **res}

        res = await asyncio.to_thread(deploy_micropython_code, ip, user, pw, payload.code)
        return {"ok": bool(res.get("ok")), "board_id": bid, "host_name": host_name, **res}
    except Exception as exc:
        sys.stderr.write(f"[api.hardware.deploy] Error: {exc}\n")
        raise HTTPException(status_code=502, detail=str(exc)) from exc


class FieldTestRunRequest(BaseModel):
    """Submit WebSerial, CSV, or JSON field telemetry for pass/fail hardware launch-gate evaluation."""

    raw_text: Optional[str] = Field(default=None, max_length=500000)
    telemetry_text: Optional[str] = Field(default=None, max_length=500000)
    log_text: Optional[str] = Field(default=None, max_length=500000)
    telemetry: Any = Field(default=None)
    fmt: str = Field(default="auto", max_length=16)
    criteria: Optional[Dict[str, Any]] = Field(default=None)
    save_result: bool = Field(default=True)


@router.get("/projects/{project_id}/field-tests")
async def list_project_field_tests(request: Request, project_id: str) -> Dict[str, Any]:
    """Return the project's normalized ``device_link_protocol`` and saved field-test runs."""
    from src.microbit.field_test import sanitize_device_link_protocol

    _store, proj, _ws = _get_scoped_project(request, project_id)
    fam = proj.get("product_family") if isinstance(proj.get("product_family"), dict) else {}
    protocol = sanitize_device_link_protocol(proj.get("device_link_protocol") or fam.get("device_link_protocol"))
    return {
        "ok": True,
        "project_id": proj["id"],
        "protocol": protocol,
        "runs": list(proj.get("field_tests") or []),
    }


@router.post("/projects/{project_id}/field-tests")
async def run_project_field_test(
    request: Request,
    project_id: str,
    payload: FieldTestRunRequest,
) -> Dict[str, Any]:
    """Evaluate field-test telemetry logs against the project's ``device_link_protocol``."""
    from src.microbit.field_test import evaluate_field_test_run

    store, proj, _ws = _get_scoped_project(request, project_id)
    raw_str = payload.raw_text
    if raw_str is None:
        raw_str = payload.telemetry_text if payload.telemetry_text is not None else payload.log_text
    if raw_str is None and payload.telemetry is not None:
        raw_str = payload.telemetry if isinstance(payload.telemetry, str) else json.dumps(payload.telemetry)
    if not str(raw_str or "").strip():
        raise HTTPException(status_code=400, detail="Field-test telemetry payload is empty.")

    result = await asyncio.to_thread(
        evaluate_field_test_run,
        proj,
        str(raw_str),
        payload.criteria,
        fmt=str(payload.fmt or "auto"),
    )
    if payload.save_result:
        runs = list(proj.get("field_tests") or [])
        runs.append(
            {
                "evaluated_at": result.get("evaluated_at"),
                "passed": bool(result.get("passed")),
                "summary": result.get("summary"),
                "metrics": result.get("metrics"),
                "checks": result.get("checks"),
                "evidence_items": result.get("evidence_items"),
            }
        )
        proj["field_tests"] = runs[-20:]
        store.save_project(proj)
    return result


@router.get("/projects/{project_id}/firmware/platformio.zip")
async def download_project_platformio_zip(request: Request, project_id: str) -> Response:
    """Download ready-to-flash Arduino IDE + PlatformIO firmware archive for a project."""
    _store, proj, _ws = _get_scoped_project(request, project_id)
    zbytes, zname = await asyncio.to_thread(build_xiao_platformio_zip, proj)
    return Response(
        content=zbytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{zname}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.post("/hardware/xiao-heartbeat")
async def post_xiao_bridge_heartbeat(payload: XiaoHeartbeatRequest) -> Dict[str, Any]:
    """Receive live serial/USB heartbeat from host macOS ``mac_xiao_bridge``."""
    return {"ok": True, **update_xiao_heartbeat(payload.model_dump())}


@router.get("/hardware/xiao-live")
async def get_xiao_bridge_live() -> Dict[str, Any]:
    """Return latest live USB telemetry state for Seeed XIAO MG24 Sense."""
    return {"ok": True, **get_xiao_live_state()}


@router.get("/hardware/sensors")
async def read_microbit_sensors(request: Request) -> Dict[str, Any]:
    """Read live accelerometer, temperature, light, sound, and button state from micro:bit v2.2."""
    robot_store = getattr(request.app.state, "robot_store", None)
    try:
        ip, user, pw, _ = resolve_microbit_host(robot_store)
        return await asyncio.to_thread(read_microbit_live_sensors, ip, user, pw, False)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/hardware/self-test")
async def run_microbit_self_test(request: Request) -> Dict[str, Any]:
    """Trigger a live LED + chime hardware self-test and return sensor telemetry."""
    robot_store = getattr(request.app.state, "robot_store", None)
    try:
        ip, user, pw, _ = resolve_microbit_host(robot_store)
        return await asyncio.to_thread(read_microbit_live_sensors, ip, user, pw, True)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
