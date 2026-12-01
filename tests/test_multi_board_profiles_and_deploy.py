"""Multi-board Hardware Lab v2.6.0 tests (7 bases, XIAO MG24 Sense, ERC, PCB & Deploy)."""

from __future__ import annotations

import io
import zipfile
from types import SimpleNamespace
from typing import Any, Dict

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_microbit as routes_microbit
from src.data.knowledge_pipeline import build_silver_knowledge_records
from src.db.audit_store import InMemoryAuditStore
from src.db.repository import InMemoryTwinRepository
from src.microbit.catalog import BOARD_PROFILES, add_custom_component, validate_project_wiring
from src.microbit.interface_rules import evaluate_interface_connection
from src.microbit.project_store import MicrobitProjectStore
from src.microbit.prototype_pack import build_prototype_release_zip
from src.security.policy_gate import PolicyGate

EXPECTED_BOARDS = {
    "xiao_esp32s3",
    "xiao_esp32s3_sense",
    "xiao_mg24_sense",
    "xiao_nrf52840",
    "esp32_cam_ov2640",
    "microbit_v2",
    "rpi5_16gb",
    "rpi4_8gb",
    "puppypi_pro",
    "rpi_zero2w",
    "universal_pi",
}


def _make_client() -> tuple[TestClient, FastAPI]:
    """Create an isolated FastAPI test app wired with in-memory stores and PolicyGate."""
    app = FastAPI()
    repo = InMemoryTwinRepository()
    store = MicrobitProjectStore()
    store.attach_repository(repo)
    audit = InMemoryAuditStore()
    app.state.twin_repo = repo
    app.state.microbit_store = store
    app.state.policy_gate = PolicyGate(audit)
    app.state.runtime = SimpleNamespace(estop_active=False)
    app.include_router(routes_microbit.router)
    return TestClient(app), app


def test_seven_hardware_bases_in_catalog_and_rag() -> None:
    """Catalog and RAG index all 7 hardware bases with complete mechanical & USB metadata."""
    client, _ = _make_client()
    res = client.get("/api/microbit/catalog")
    assert res.status_code == 200
    boards = res.json()["boards"]
    assert set(boards.keys()) == EXPECTED_BOARDS

    for bid, profile in boards.items():
        assert profile["short_name"], bid
        assert profile["category"] in {"mcu", "sbc", "robot"}
        assert profile["deploy_mode"] in {"usb_arduino", "usb_micropython", "ssh_python", "ssh_ros2"}
        assert len(profile["dimensions_mm"]) == 3
        assert isinstance(profile["mounting_holes_mm"], list)
        assert len(profile["pins"]) >= 8

    xiao = boards["xiao_mg24_sense"]
    assert xiao["usb_ids"]["vid"] == "0x2886"
    assert xiao["usb_ids"]["pid"] == "0x0062"

    chunks = build_silver_knowledge_records()
    doc_ids = {str(c.get("doc_id", "")) for c in chunks}
    joined = "\n".join(str(c.get("snippet", "")) for c in chunks)
    assert "board:xiao_mg24_sense" in doc_ids
    assert "EFR32MG24" in joined


def test_per_board_project_create_save_and_reload() -> None:
    """Create, save, and reload independent projects on every new hardware basis."""
    client, _ = _make_client()

    expected_snippets = {
        "xiao_mg24_sense": "Wire.begin()",
        "rpi4_8gb": "smbus2",
        "rpi_zero2w": "smbus2",
        "universal_pi": "smbus2",
        "puppypi_pro": "rclpy",
    }
    created_ids: Dict[str, str] = {}

    for bid, snippet in expected_snippets.items():
        create_res = client.post(
            "/api/microbit/projects",
            json={"name": f"Basis {bid}", "board_id": bid},
        )
        assert create_res.status_code == 200, create_res.text
        proj = create_res.json()["project"]
        assert proj["board_id"] == bid
        assert snippet in proj["code"]
        created_ids[bid] = proj["id"]

    list_res = client.get("/api/microbit/projects")
    assert list_res.status_code == 200
    by_id = {p["id"]: p for p in list_res.json()["projects"]}
    for bid, pid in created_ids.items():
        assert pid in by_id
        assert by_id[pid]["board_id"] == bid


def test_xiao_mg24_accessories_custom_part_and_erc() -> None:
    """Supports shared I2C (D4/D5), conflict detection (D10), and custom parts on XIAO MG24."""
    custom_spec = add_custom_component(
        {
            "name": "Custom Soil Probe",
            "category": "sensor",
            "dimensions_mm": [22.0, 14.0, 6.0],
            "voltage_v": 3.3,
            "current_ma": 15,
            "unit_cost_usd": 3.5,
            "protocol": "Analog/GPIO",
            "color_hex": "#22c55e",
        }
    )
    assert "xiao_mg24_sense" in custom_spec["default_pins_by_board"]

    valid_att = [
        {"id": "a1", "accessory_id": "hiwonder_temp_hum_v11", "label": "AHT10", "pin": "D4", "secondary_pin": "D5"},
        {"id": "a2", "accessory_id": "sg90_servo", "label": "Servo", "pin": "D10"},
        {"id": "a3", "accessory_id": custom_spec["id"], "label": custom_spec["name"], "pin": "D0"},
    ]
    erc_ok = validate_project_wiring(valid_att, board_id="xiao_mg24_sense")
    assert erc_ok["ok"] is True
    assert len(erc_ok["conflicts"]) == 0

    verdict = evaluate_interface_connection(
        board_id="xiao_mg24_sense",
        accessory_id="oled_ssd1306",
        target_pin="D4",
        target_role="signal",
        existing_attachments=valid_att,
    )
    assert verdict["allowed"] is True
    assert verdict["auto_secondary_pin"] == "D5"

    conflict_att = [
        {"id": "b1", "accessory_id": "sg90_servo", "label": "Servo 1", "pin": "D10"},
        {"id": "b2", "accessory_id": "hiwonder_touch_sensor", "label": "Touch", "pin": "D10"},
    ]
    erc_bad = validate_project_wiring(conflict_att, board_id="xiao_mg24_sense")
    assert erc_bad["ok"] is False
    assert any("D10" in c for c in erc_bad["conflicts"])


def test_xiao_mg24_platformio_zip_release_pack_and_pcb_drc() -> None:
    """Exports Arduino/PlatformIO ZIP, Maker Pack .ino, and DRC-clean 2-layer carrier PCB."""
    client, _ = _make_client()
    create_res = client.post(
        "/api/microbit/projects",
        json={"name": "XIAO Sense Node", "board_id": "xiao_mg24_sense"},
    )
    assert create_res.status_code == 200
    proj = create_res.json()["project"]
    pid = proj["id"]

    patch_res = client.patch(
        f"/api/microbit/projects/{pid}",
        json={
            "attachments": [
                {
                    "id": "att_th",
                    "accessory_id": "hiwonder_temp_hum_v11",
                    "label": "AHT10",
                    "pin": "D4",
                    "secondary_pin": "D5",
                },
                {
                    "id": "att_srv",
                    "accessory_id": "sg90_servo",
                    "label": "Gate Servo",
                    "pin": "D10",
                },
            ]
        },
    )
    assert patch_res.status_code == 200
    updated_proj = patch_res.json()["project"]

    pio_res = client.get(f"/api/microbit/projects/{pid}/firmware/platformio.zip")
    assert pio_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(pio_res.content), "r") as zf:
        names = set(zf.namelist())
        assert "platformio.ini" in names
        assert "src/main.cpp" in names
        assert "FLASH_INSTRUCTIONS.md" in names
        assert any(n.endswith(".ino") for n in names)
        assert "seeed_xiao_mg24" in zf.read("platformio.ini").decode("utf-8")

    pcb_res = client.get(f"/api/microbit/projects/{pid}/pcb/layout")
    assert pcb_res.status_code == 200
    pcb = pcb_res.json()
    assert pcb["drc"]["status"] == "PASS"

    pack_bytes, _ = build_prototype_release_zip(updated_proj)
    with zipfile.ZipFile(io.BytesIO(pack_bytes), "r") as zf:
        assert "Electronics/firmware.ino" in set(zf.namelist())


def test_multi_target_deploy_heartbeat_and_estop_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """Dispatches deploy per board type, ingests XIAO USB heartbeats, and obeys E-STOP."""
    client, app = _make_client()

    hb = client.post(
        "/api/microbit/hardware/xiao-heartbeat",
        json={
            "connected": True,
            "port": "/dev/cu.usbmodemFFE85CC43",
            "usb_ids": "2886:0062",
            "serial_number": "FFE85CC4",
            "firmware": "xiao_mg24_sense",
        },
    )
    assert hb.status_code == 200

    live = client.get("/api/microbit/hardware/xiao-live")
    assert live.status_code == 200
    assert live.json()["connected"] is True
    assert live.json()["port"] == "/dev/cu.usbmodemFFE85CC43"

    st = client.get("/api/microbit/hardware/status?board_id=xiao_mg24_sense")
    assert st.status_code == 200
    assert st.json()["connected"] is True
    assert st.json()["deploy_mode"] == "usb_arduino"
    assert st.json()["serial_port"] == "/dev/cu.usbmodemFFE85CC43"

    proj = client.post(
        "/api/microbit/projects",
        json={"name": "XIAO Live", "board_id": "xiao_mg24_sense"},
    ).json()["project"]

    dep_xiao = client.post(
        "/api/microbit/hardware/deploy",
        json={
            "code": proj["code"],
            "board_id": "xiao_mg24_sense",
            "project_id": proj["id"],
            "project_name": proj["name"],
        },
    )
    assert dep_xiao.status_code == 200
    body_xiao = dep_xiao.json()
    assert body_xiao["ok"] is True
    assert body_xiao["deploy_mode"] == "usb_arduino"
    assert body_xiao["webserial_baud"] == 115200
    assert body_xiao["download_url"].endswith(f"/projects/{proj['id']}/firmware/platformio.zip")

    calls: list[tuple[str, Dict[str, Any]]] = []

    def fake_resolve(robot_store: Any, host_robot_id: Any = None) -> tuple[str, str, str, str]:
        return ("192.168.1.231", "pi", "pw", "PuppyPi-Test")

    def fake_ssh_deploy(
        ip: str, user: str, pw: str, project_name: str, code: str, *, is_ros2: bool = False
    ) -> Dict[str, Any]:
        calls.append(("ssh", {"ip": ip, "project_name": project_name, "is_ros2": is_ros2}))
        return {"ok": True, "deploy_mode": "ssh_ros2" if is_ros2 else "ssh_python", "upload": "ok", "boot": "ok"}

    def fake_mpy_deploy(ip: str, user: str, pw: str, code: str) -> Dict[str, Any]:
        calls.append(("mpy", {"ip": ip}))
        return {"ok": True, "deploy_mode": "usb_micropython", "upload": "ok", "boot": "ok"}

    monkeypatch.setattr(routes_microbit, "resolve_microbit_host", fake_resolve)
    monkeypatch.setattr(routes_microbit, "deploy_ssh_python_project", fake_ssh_deploy)
    monkeypatch.setattr(routes_microbit, "deploy_micropython_code", fake_mpy_deploy)

    dep_pi4 = client.post(
        "/api/microbit/hardware/deploy",
        json={"code": "print('pi4')", "board_id": "rpi4_8gb", "project_name": "Pi4 Node"},
    )
    assert dep_pi4.status_code == 200
    assert dep_pi4.json()["deploy_mode"] == "ssh_python"

    dep_puppy = client.post(
        "/api/microbit/hardware/deploy",
        json={"code": "print('ros2')", "board_id": "puppypi_pro", "project_name": "PuppyPi Node"},
    )
    assert dep_puppy.status_code == 200
    assert dep_puppy.json()["deploy_mode"] == "ssh_ros2"

    dep_mbit = client.post(
        "/api/microbit/hardware/deploy",
        json={"code": "from microbit import *", "board_id": "microbit_v2", "project_name": "Bit Node"},
    )
    assert dep_mbit.status_code == 200
    assert dep_mbit.json()["deploy_mode"] == "usb_micropython"

    assert calls == [
        ("ssh", {"ip": "192.168.1.231", "project_name": "Pi4 Node", "is_ros2": False}),
        ("ssh", {"ip": "192.168.1.231", "project_name": "PuppyPi Node", "is_ros2": True}),
        ("mpy", {"ip": "192.168.1.231"}),
    ]

    # E-STOP blocks privileged hardware deploy with HTTP 423 Locked
    app.state.runtime.estop_active = True
    blocked = client.post(
        "/api/microbit/hardware/deploy",
        json={"code": "void setup(){}", "board_id": "xiao_mg24_sense", "project_name": "Blocked"},
    )
    assert blocked.status_code == 423
    assert len(BOARD_PROFILES) == 11
