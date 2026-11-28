"""Unit and API tests for the Hardware Lab AI Co-Pilot CLI commands and live canvas context."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes_microbit import router as microbit_router
from src.microbit.ai_copilot import execute_copilot_cli_command


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(microbit_router)
    return TestClient(app)


def test_cli_help_and_status_reflect_canvas_context() -> None:
    """/help lists commands and /status reports board, placed parts, and selected canvas item."""
    proj = {
        "name": "Lab Test",
        "board_id": "microbit_v2",
        "attachments": [
            {"id": "att_1", "accessory_id": "sg90_servo", "label": "SG90 Micro Servo", "pin": "P0", "position_mm": [10.0, -30.0, 0.0]}
        ],
        "sim_rules": [],
    }
    h = execute_copilot_cli_command(proj, "/help")
    assert "/status" in h["assistant_reply"]
    assert "/wire" in h["assistant_reply"]

    st = execute_copilot_cli_command(
        proj,
        "/status",
        canvas_context={"view_mode": "schematic", "render_mode": "translucent", "selected_attachment_id": "att_1"},
    )
    assert "SCHEMATIC" in st["assistant_reply"]
    assert "SG90 Micro Servo" in st["assistant_reply"]
    assert "Selected: SG90 Micro Servo" in st["assistant_reply"]


def test_cli_add_wire_move_enclosure_and_stl() -> None:
    """CLI commands /add, /wire (permit + deny), /move, /enclosure, and /stl work end-to-end."""
    proj = {"name": "CLI Proto", "board_id": "microbit_v2", "attachments": [], "sim_rules": []}

    # /add temp -> AHT10 on P19/P20
    r1 = execute_copilot_cli_command(proj, "/add temp")
    assert len(r1["attachments"]) == 1
    assert r1["attachments"][0]["pin"] == "P19"
    proj["attachments"] = r1["attachments"]

    # /wire temp P0 -> DENIED (I2C required)
    r_deny = execute_copilot_cli_command(proj, "/wire temp P0")
    assert "[DENIED]" in r_deny["assistant_reply"]
    assert r_deny["attachments"][0]["pin"] == "P19"

    # /move temp 25 -40 5
    r_move = execute_copilot_cli_command(proj, "/move temp 25 -40 5")
    assert r_move["attachments"][0]["position_mm"] == [25.0, -40.0, 5.0]
    proj["attachments"] = r_move["attachments"]

    # /enclosure snap 3.0
    r_enc = execute_copilot_cli_command(proj, "/enclosure snap 3.0")
    assert r_enc["enclosure_config"]["enabled"] is True
    assert r_enc["enclosure_config"]["style"] == "snap_fit_case"
    assert r_enc["enclosure_config"]["wall_mm"] == 3.0

    # /stl triggers client_action
    r_stl = execute_copilot_cli_command(proj, "/stl")
    assert r_stl["client_action"] == "export_stl"


def test_chat_endpoint_accepts_canvas_context_and_cli() -> None:
    """POST /api/microbit/projects/{id}/chat accepts canvas_context and runs CLI commands."""
    client = _client()
    created = client.post("/api/microbit/projects", json={"name": "CLI API Test", "board_id": "microbit_v2"})
    pid = created.json()["project"]["id"]

    res = client.post(
        f"/api/microbit/projects/{pid}/chat",
        json={
            "message": "/enclosure stand 2.8",
            "canvas_context": {"view_mode": "structure", "render_mode": "wireframe", "selected_attachment_id": None},
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["provider"] == "hardware_lab_cli"
    assert body["project"]["enclosure_config"]["style"] == "desk_stand"
    assert body["project"]["enclosure_config"]["wall_mm"] == 2.8
