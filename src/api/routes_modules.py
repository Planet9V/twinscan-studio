"""Activatable Studio Modules, Submodules & Preset persistence API."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/studio/modules", tags=["studio-modules"])

_SETTINGS_KEY = "studio_modules_json"

MODULE_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "robot_ops",
        "title": "Robot Ops & Telemetry",
        "tagline": "Drive PuppyPi live, run patrol/explorer routes, record & replay MCAP telemetry.",
        "how_it_works": "Connects over ROSBridge/SSH for real-time velocity, patrol, and frontier exploration, while capturing synchronized LiDAR/pose/event frames to `.mcap`.",
        "hardware_note": "Simulator Built-In · Robot LAN Optional",
        "submodules": [
            {"id": "control", "label": "Drive & FPV", "route": "/control", "kind": "route"},
            {"id": "patrol", "label": "Waypoint Patrol", "route": "/patrol", "kind": "route"},
            {"id": "explore", "label": "Explore & Map", "route": "/explore", "kind": "route"},
            {"id": "playback", "label": "Telemetry Playback (.mcap)", "route": "/playback", "kind": "route"},
            {"id": "telemetry_recorder", "label": "Live Telemetry Recorder", "route": None, "kind": "feature"},
        ],
    },
    {
        "id": "spatial_twin",
        "title": "3D Spatial Twin & SLAM",
        "tagline": "Scan real rooms into metric 3D .glb meshes, run live SLAM, and fuse multi-cam Overwatch.",
        "how_it_works": "Fuses LD19 360° LiDAR rays with Depth Anything V2, OpenRouter scene boxing, and AprilTag/homography BEV camera triangulation.",
        "hardware_note": "LiDAR / Webcam / Simulator",
        "submodules": [
            {"id": "twin", "label": "Rooms & 3D Map", "route": "/twin", "kind": "route"},
            {"id": "slam", "label": "SLAM Mapping", "route": "/slam", "kind": "route"},
            {"id": "room_studio", "label": "Room Twin Studio", "route": "/room-studio", "kind": "route"},
            {"id": "overwatch", "label": "Overwatch Cameras", "route": "/overwatch", "kind": "route"},
        ],
    },
    {
        "id": "hardware_cad",
        "title": "Hardware, EDA & Fabrication",
        "tagline": "Wire Pi 5 / micro:bit / PuppyPi circuits, design split-lid CAD enclosures, and export Carrier PCB Gerbers.",
        "how_it_works": "Combines KiCad-style ERC schematics, manifold3d/build123d CSG CAD (.STEP/.3MF), 2-layer RS-274X Gerber/KiCad layout, and firmware flashing.",
        "hardware_note": "Zero Hardware Required · USB Optional",
        "submodules": [
            {"id": "microbit", "label": "Hardware & CAD Lab", "route": "/microbit", "kind": "route"},
            {"id": "pcb_fabrication", "label": "Carrier PCB & Gerber Fab", "route": None, "kind": "feature"},
            {"id": "architect", "label": "Lab Architect", "route": "/architect", "kind": "route"},
            {"id": "flash", "label": "Device Flasher", "route": "/flash", "kind": "route"},
        ],
    },
    {
        "id": "ai_cognition",
        "title": "AI Vision, Voice & Knowledge",
        "tagline": "Run local YOLO11n/Face ID, offline Piper/Whisper voice assistant, and Neo4j + pgvector graph search.",
        "how_it_works": "Processes camera feeds and Hey OX voice commands locally in Docker without cloud lock-in, backed by Neo4j G_CPDT + Postgres pgvector.",
        "hardware_note": "Webcam / Audio / Local Docker AI",
        "submodules": [
            {"id": "vision", "label": "AI Vision & People", "route": "/vision", "kind": "route"},
            {"id": "voice", "label": "Voice & OX", "route": "/voice", "kind": "route"},
            {"id": "graph", "label": "Knowledge Graph", "route": "/graph", "kind": "route"},
        ],
    },
    {
        "id": "core_system",
        "title": "Core System & Governance",
        "tagline": "Mission Control overview, Fleet BOM/SBOM, PolicyGate security audit, Settings, and Wiki.",
        "how_it_works": "Provides fleet health, OpenRouter/DB key encryption, PolicyGate JIT governance, SHA-256 audit verification, and onboarding.",
        "hardware_note": "Always Active",
        "locked": True,
        "submodules": [
            {"id": "mission", "label": "Mission Control", "route": "/", "kind": "route"},
            {"id": "catalog", "label": "Fleet & Parts", "route": "/catalog", "kind": "route"},
            {"id": "policy_audit", "label": "PolicyGate Audit & JIT", "route": None, "kind": "feature"},
            {"id": "config", "label": "Settings & Secrets", "route": "/config", "kind": "route"},
            {"id": "wiki", "label": "Wiki & Setup", "route": "/wiki", "kind": "route"},
            {"id": "welcome", "label": "Showcase", "route": "/welcome", "kind": "route"},
        ],
    },
]

_ALL_MODULE_IDS = [m["id"] for m in MODULE_CATALOG]
_ALL_SUBMODULE_IDS = [sub["id"] for m in MODULE_CATALOG for sub in m["submodules"]]

PRESETS: Dict[str, Dict[str, Any]] = {
    "guided_starter": {
        "id": "guided_starter",
        "label": "Guided Starter",
        "description": "Focuses on Hardware & CAD Prototyping + Core Robot Telemetry without overwhelming menus.",
        "active_modules": ["hardware_cad", "robot_ops", "core_system"],
        "active_submodules": [
            "microbit",
            "pcb_fabrication",
            "architect",
            "control",
            "playback",
            "telemetry_recorder",
            "mission",
            "catalog",
            "policy_audit",
            "config",
            "wiki",
            "welcome",
        ],
    },
    "hardware_maker": {
        "id": "hardware_maker",
        "label": "Hardware Maker",
        "description": "Zero robot polling overhead: pure 3D Hardware Lab, Schematic ERC, CSG CAD, Carrier PCB & Flasher.",
        "active_modules": ["hardware_cad", "core_system"],
        "active_submodules": [
            "microbit",
            "pcb_fabrication",
            "architect",
            "flash",
            "mission",
            "catalog",
            "policy_audit",
            "config",
            "wiki",
        ],
    },
    "robot_operator": {
        "id": "robot_operator",
        "label": "Robot Operator",
        "description": "Drive, Autonomous Patrol, Explore, SLAM, Live Rooms 3D & MCAP Telemetry Playback.",
        "active_modules": ["robot_ops", "spatial_twin", "core_system"],
        "active_submodules": [
            "control",
            "patrol",
            "explore",
            "playback",
            "telemetry_recorder",
            "twin",
            "slam",
            "mission",
            "catalog",
            "policy_audit",
            "config",
            "wiki",
        ],
    },
    "spatial_scanner": {
        "id": "spatial_scanner",
        "label": "Spatial Scanner",
        "description": "Rooms & 3D Map, SLAM Mapping, Photo-to-3D Room Studio, Overwatch Cameras & Playback.",
        "active_modules": ["spatial_twin", "robot_ops", "core_system"],
        "active_submodules": [
            "twin",
            "slam",
            "room_studio",
            "overwatch",
            "playback",
            "telemetry_recorder",
            "mission",
            "config",
            "wiki",
        ],
    },
    "full_studio": {
        "id": "full_studio",
        "label": "Full Studio (All 5 Modules)",
        "description": "Unlocks all 19 routes and every Robot, Spatial, Hardware/CAD, PCB, Vision & AI capability.",
        "active_modules": list(_ALL_MODULE_IDS),
        "active_submodules": list(_ALL_SUBMODULE_IDS),
    },
}


class ModuleUpdateBody(BaseModel):
    """Payload to update active studio modules and submodules."""

    preset: Optional[str] = Field(default=None, description="Optional preset identifier.")
    active_modules: List[str] = Field(default_factory=list, description="Enabled top-level module IDs.")
    active_submodules: List[str] = Field(default_factory=list, description="Enabled submodule IDs.")


class PresetApplyBody(BaseModel):
    """Payload to apply one of the predefined workspace presets."""

    preset_id: str = Field(..., description="Preset identifier (e.g. guided_starter, hardware_maker, full_studio).")


def _normalize_module_state(raw_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Normalize module state against canonical IDs while keeping core_system active."""
    base = PRESETS["guided_starter"]
    if not isinstance(raw_state, dict):
        return {
            "preset": base["id"],
            "active_modules": list(base["active_modules"]),
            "active_submodules": list(base["active_submodules"]),
        }

    mods = [str(m) for m in (raw_state.get("active_modules") or []) if str(m) in _ALL_MODULE_IDS]
    if "core_system" not in mods:
        mods.append("core_system")

    subs = [str(s) for s in (raw_state.get("active_submodules") or []) if str(s) in _ALL_SUBMODULE_IDS]
    for mandatory in ("mission", "config", "wiki"):
        if mandatory not in subs:
            subs.append(mandatory)

    preset = str(raw_state.get("preset") or "custom")
    if preset not in PRESETS and preset != "custom":
        preset = "custom"

    return {
        "preset": preset,
        "active_modules": mods,
        "active_submodules": subs,
    }


def _load_saved_state(request: Request) -> Dict[str, Any]:
    """Load persisted studio module state from the runtime repository."""
    rt = getattr(request.app.state, "runtime", None)
    if rt is None or getattr(rt, "repo", None) is None:
        return _normalize_module_state(None)
    raw_map = rt.repo.get_settings_raw()
    raw_json = raw_map.get(_SETTINGS_KEY)
    if not raw_json:
        return _normalize_module_state(None)
    try:
        parsed = json.loads(raw_json)
        return _normalize_module_state(parsed)
    except Exception:
        return _normalize_module_state(None)


def _save_state(request: Request, state: Dict[str, Any]) -> Dict[str, Any]:
    """Persist normalized studio module state via runtime repository settings."""
    normalized = _normalize_module_state(state)
    rt = getattr(request.app.state, "runtime", None)
    if rt is not None and getattr(rt, "repo", None) is not None:
        rt.repo.upsert_settings({_SETTINGS_KEY: json.dumps(normalized)}, source_ip="studio_ui")
    return normalized


@router.get("")
async def get_studio_modules(request: Request) -> Dict[str, Any]:
    """Return active studio modules, submodules, presets, and full module catalog."""
    state = _load_saved_state(request)
    return {
        **state,
        "catalog": MODULE_CATALOG,
        "presets": list(PRESETS.values()),
    }


@router.put("")
async def update_studio_modules(body: ModuleUpdateBody, request: Request) -> Dict[str, Any]:
    """Save custom active studio modules and submodules while protecting Core System access."""
    saved = _save_state(
        request,
        {
            "preset": body.preset or "custom",
            "active_modules": body.active_modules,
            "active_submodules": body.active_submodules,
        },
    )
    return {
        **saved,
        "catalog": MODULE_CATALOG,
        "presets": list(PRESETS.values()),
    }


@router.post("/preset")
async def apply_studio_preset(body: PresetApplyBody, request: Request) -> Dict[str, Any]:
    """Apply a named workspace preset and persist it."""
    preset = PRESETS.get(body.preset_id)
    if preset is None:
        raise HTTPException(status_code=404, detail=f"Unknown studio preset '{body.preset_id}'")
    saved = _save_state(
        request,
        {
            "preset": preset["id"],
            "active_modules": list(preset["active_modules"]),
            "active_submodules": list(preset["active_submodules"]),
        },
    )
    return {
        **saved,
        "catalog": MODULE_CATALOG,
        "presets": list(PRESETS.values()),
    }
