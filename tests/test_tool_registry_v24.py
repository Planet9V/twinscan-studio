"""Tests for TwinScanToolRegistry, bounded AI tool-calling loop, and position_mm preservation."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from src.ai.tool_registry import TwinScanToolRegistry
from src.db.audit_store import InMemoryAuditStore
from src.microbit.ai_copilot import run_microbit_copilot_turn
from src.security.policy_gate import PolicyGate


def _sample_project() -> dict:
    return {
        "id": "proj_v24_test",
        "name": "Telemetry Pod",
        "board_id": "microbit_v2",
        "attachments": [
            {
                "id": "att_ultra1",
                "accessory_id": "hiwonder_ultrasonic_v56",
                "label": "Hiwonder Ultrasonic",
                "pin": "P19",
                "secondary_pin": "P20",
                "position_mm": [-28.0, -40.0, 0.0],
                "rotation_deg": [0.0, 0.0, 45.0],
            }
        ],
        "sim_rules": [],
        "cad_document": {"material_id": "petg", "printer_id": "bambu_x1c", "features": []},
        "chat_history": [
            {"role": "user", "text": "Place ultrasonic at -28, -40"},
            {"role": "assistant", "text": "Placed ultrasonic on P19/P20."},
        ],
    }


def test_tool_registry_cad_and_electrical_guardrails() -> None:
    """ToolRegistry executes Pro-Case, Collision Auto-Clear, Cutout Auto-Tracking, and blocks bad wiring."""
    store = InMemoryAuditStore()
    gate = PolicyGate(store)
    reg = TwinScanToolRegistry(gate)
    proj = _sample_project()

    # 1. Attempting to add OLED display onto P0 (requires I2C P19/P20 on micro:bit) must be DENIED by PolicyGate + ERC
    bad_wire = reg.execute_hardware_tool("add_part", {"part": "oled_ssd1306", "pin": "P0"}, proj)
    assert bad_wire["ok"] is False
    assert bad_wire["decision"] == "deny"

    # 2. Build Pro-Case -> creates linked cutouts
    r_case = reg.execute_hardware_tool("build_pro_case", {"material_id": "pla_plus"}, proj)
    assert r_case["ok"] is True
    proj = r_case["project"]
    assert proj["cad_document"]["material_id"] == "pla_plus"
    assert len(proj["cad_document"]["features"]) >= 2

    # 3. Move ultrasonic -> auto-tracks linked cutout!
    linked_before = next(f for f in proj["cad_document"]["features"] if f.get("linked_attachment_id") == "att_ultra1")
    bx, by, _ = linked_before["position_mm"]
    r_mv = reg.execute_hardware_tool("move_part", {"part": "ultrasonic", "x_mm": -18.0, "y_mm": -30.0}, proj)
    assert r_mv["ok"] is True
    proj = r_mv["project"]
    linked_after = next(f for f in proj["cad_document"]["features"] if f.get("linked_attachment_id") == "att_ultra1")
    assert linked_after["position_mm"][0] == round(bx + 10.0, 2)
    assert linked_after["position_mm"][1] == round(by + 10.0, 2)
    # Existing rotation_deg preserved
    assert proj["attachments"][0]["rotation_deg"] == [0.0, 0.0, 45.0]

    # 4. request_deploy without lease -> step_up
    r_dep = reg.execute_hardware_tool("request_deploy", {"reason": "test"}, proj)
    assert r_dep["ok"] is False
    assert r_dep["decision"] == "step_up"
    assert r_dep["requires_approval"] is True


@pytest.mark.asyncio
async def test_copilot_tool_loop_preserves_coords_and_uses_history() -> None:
    """LLM tool-calling turn preserves position_mm/rotation_deg and records tool_trace."""
    proj = _sample_project()
    captured_payloads = []

    class _FakeResp:
        def __init__(self, body: dict) -> None:
            self._body = body

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._body

    responses = [
        _FakeResp(
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": "build_pro_case", "arguments": json.dumps({"material_id": "abs"})},
                                },
                                {
                                    "id": "call_2",
                                    "type": "function",
                                    "function": {"name": "toggle_split_lid", "arguments": json.dumps({"enabled": True, "split_z_mm": 21})},
                                },
                                {
                                    "id": "call_3",
                                    "type": "function",
                                    "function": {"name": "request_deploy", "arguments": json.dumps({"reason": "flash"})},
                                },
                            ],
                        }
                    }
                ]
            }
        ),
        _FakeResp(
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Built an ABS Split-Lid Pro-Case and queued USB deploy for your approval.",
                        }
                    }
                ]
            }
        ),
    ]

    async def _fake_post(url, headers=None, json=None):
        captured_payloads.append(json)
        return responses.pop(0)

    with patch("src.microbit.ai_copilot.httpx.AsyncClient.post", new=AsyncMock(side_effect=_fake_post)):
        out = await run_microbit_copilot_turn(
            project=proj,
            user_message="Build an ABS split-lid enclosure and deploy it",
            openrouter_api_key="or-test-key",
        )

    assert len(out["tool_trace"]) == 3
    assert len(out["pending_approvals"]) == 1
    assert out["pending_approvals"][0]["tool"] == "request_deploy"
    assert out["cad_document"]["material_id"] == "abs"
    assert out["cad_document"]["split_lid_enabled"] is True
    # Verify coordinates & rotation preserved
    assert out["attachments"][0]["position_mm"] == [-28.0, -40.0, 0.0]
    assert out["attachments"][0]["rotation_deg"] == [0.0, 0.0, 45.0]
    # Verify rolling chat_history included in OpenRouter messages
    first_msgs = captured_payloads[0]["messages"]
    assert any("Place ultrasonic at -28, -40" in str(m.get("content", "")) for m in first_msgs)
