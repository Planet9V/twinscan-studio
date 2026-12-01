"""Verification tests for Hardware & CAD Lab resizable/movable canvas workspace (v2.6.1)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_microbit as routes_microbit
from src.db.repository import InMemoryTwinRepository
from src.microbit.project_store import MicrobitProjectStore

ROOT = Path(__file__).resolve().parents[1]


def test_frontend_workspace_layout_unit_tests_pass() -> None:
    """Execute native Node TypeScript tests covering dock/float/min/max & camera presets."""
    node_bin = shutil.which("node")
    assert node_bin is not None, "node binary is required to run workspace layout TS unit tests"
    test_file = ROOT / "frontend" / "src" / "lib" / "__tests__" / "workspaceLayout.test.mjs"
    assert test_file.is_file()

    proc = subprocess.run(
        [node_bin, "--test", str(test_file)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "pass 7" in proc.stdout or "tests 7" in proc.stdout


def test_workspace_ui_symbols_and_no_main_py() -> None:
    """Verify workspace components, camera handles, and schematic flex rules exist cleanly."""
    assert not (ROOT / "main.py").exists()

    layout_ts = (ROOT / "frontend" / "src" / "lib" / "workspaceLayout.ts").read_text(encoding="utf-8")
    for sym in (
        "createDefaultWorkspaceLayout",
        "setPanelMode",
        "toggleCanvasMaximized",
        "swapPanelDockSide",
        "resizeDockedPanel",
        "moveFloatingPanel",
        "resizeFloatingPanel",
        "computeBoardCameraPreset",
    ):
        assert sym in layout_ts

    panel_tsx = (
        ROOT / "frontend" / "src" / "components" / "microbit" / "WorkspacePanelWindow.tsx"
    ).read_text(encoding="utf-8")
    assert "WorkspacePanelWindow" in panel_tsx
    assert "SplitResizeHandle" in panel_tsx

    canvas_tsx = (
        ROOT / "frontend" / "src" / "components" / "microbit" / "Microbit3DCanvas.tsx"
    ).read_text(encoding="utf-8")
    assert "fitView" in canvas_tsx
    assert "zoomBy" in canvas_tsx
    assert "screenSpacePanning = true" in canvas_tsx
    assert "computeBoardCameraPreset" in canvas_tsx

    schem_tsx = (
        ROOT / "frontend" / "src" / "components" / "microbit" / "ElectronicSchematicView.tsx"
    ).read_text(encoding="utf-8")
    assert "min-h-[380px] flex-1 w-full" in schem_tsx

    studio_tsx = (
        ROOT / "frontend" / "src" / "components" / "microbit" / "MicrobitLabStudio.tsx"
    ).read_text(encoding="utf-8")
    assert "WorkspacePanelWindow" in studio_tsx
    assert "SplitResizeHandle" in studio_tsx
    assert "Max Canvas (F)" in studio_tsx


def test_catalog_supplies_board_dimensions_for_3d_camera_framing() -> None:
    """Confirm backend catalog provides 3D dimensions for all 7 boards."""
    app = FastAPI()
    repo = InMemoryTwinRepository()
    store = MicrobitProjectStore()
    store.attach_repository(repo)
    app.state.twin_repo = repo
    app.state.microbit_store = store
    app.include_router(routes_microbit.router)
    client = TestClient(app)

    res = client.get("/api/microbit/catalog")
    assert res.status_code == 200
    boards = res.json()["boards"]
    assert len(boards) == 11
    for bid, profile in boards.items():
        dims = profile.get("dimensions_mm")
        assert isinstance(dims, list) and len(dims) == 3, bid
        assert all(isinstance(v, (int, float)) and v > 0 for v in dims), bid
