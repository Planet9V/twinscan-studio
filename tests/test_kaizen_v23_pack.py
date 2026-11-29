"""Unit and API tests for Kaizen v23 Prototype Pack, 1:1 SVG Template, STEP Export & Multi-Board Compiler."""

from __future__ import annotations

import io
import re
import zipfile

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes_microbit import router as microbit_router
from src.microbit.ai_copilot import (
    compile_rules_to_board_code,
    compile_rules_to_micropython,
    execute_copilot_cli_command,
)
from src.microbit.prototype_pack import (
    build_prototype_release_zip,
    compute_engineering_bom,
    compute_power_budget,
    compute_wire_cut_list,
    generate_assembly_and_bringup_md,
    generate_mounting_template_svg,
)


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(microbit_router)
    return TestClient(app)


def test_power_budget_battery_runtime_calculation_and_markdown() -> None:
    """Attached battery packs compute 85% usable typical/peak runtime and appear in the assembly guide."""
    # Without battery
    pb_none = compute_power_budget("microbit_v2", [])
    assert pb_none["battery_pack_name"] is None
    assert pb_none["battery_mah"] == 0
    assert pb_none["estimated_runtime_typical_hr"] is None
    assert pb_none["estimated_runtime_peak_hr"] is None

    # With 18650 (2600 mAh) + temp sensor
    atts = [
        {"id": "b1", "accessory_id": "battery_18650_holder", "label": "18650 Pack", "pin": "5V"},
        {"id": "s1", "accessory_id": "hiwonder_temp_hum_v11", "label": "AHT10", "pin": "P19", "secondary_pin": "P20"},
    ]
    pb = compute_power_budget("microbit_v2", atts)
    assert pb["battery_mah"] == 2600
    assert pb["battery_pack_name"] == "18650 Pack"
    expected_typ = round(0.85 * 2600 / pb["total_normal_ma"], 2)
    expected_peak = round(0.85 * 2600 / pb["total_peak_ma"], 2)
    assert pb["estimated_runtime_typical_hr"] == expected_typ
    assert pb["estimated_runtime_peak_hr"] == expected_peak

    # With LiPo 2S 1000mAh
    pb_lipo = compute_power_budget("rpi5_16gb", [{"id": "b2", "accessory_id": "lipo_2s_1000", "pin": "5V"}])
    assert pb_lipo["battery_mah"] == 1000
    assert pb_lipo["estimated_runtime_typical_hr"] == round(0.85 * 1000 / pb_lipo["total_normal_ma"], 2)

    # Assembly markdown mentions battery runtime
    project = {"name": "Field Node", "board_id": "microbit_v2", "attachments": atts}
    bom = compute_engineering_bom("microbit_v2", atts, {"material_id": "petg", "features": []}, dfm=None)
    cuts = compute_wire_cut_list("microbit_v2", atts)
    md = generate_assembly_and_bringup_md(project, bom, pb, cuts, dfm=None, checklist=[])
    assert "2600 mAh" in md
    assert "Est. Runtime" in md


def test_mounting_template_svg_endpoint_and_scale() -> None:
    """GET .../prototype/template.svg returns true 1:1 mm SVG with crosshairs, modules, and 50 mm scale bar."""
    client = _client()
    pid = client.post("/api/microbit/projects", json={"name": "Drill Jig", "board_id": "rpi5_16gb"}).json()["project"]["id"]
    client.patch(
        f"/api/microbit/projects/{pid}",
        json={
            "attachments": [
                {
                    "id": "att_1",
                    "accessory_id": "hiwonder_ultrasonic_v56",
                    "label": "Ultrasonic Front",
                    "pin": "GPIO3",
                    "secondary_pin": "GPIO2",
                    "position_mm": [0.0, -52.0, 0.0],
                }
            ]
        },
    )

    resp = client.get(f"/api/microbit/projects/{pid}/prototype/template.svg")
    assert resp.status_code == 200
    assert "image/svg+xml" in resp.headers.get("content-type", "")
    assert 'filename="mounting_template_1to1.svg"' in resp.headers.get("content-disposition", "")

    svg = resp.text
    assert re.search(r'width="\d+(?:\.\d+)?mm"\s+height="\d+(?:\.\d+)?mm"\s+viewBox="0 0 \d+(?:\.\d+)? \d+(?:\.\d+)?"', svg)
    assert 'id="board-outline"' in svg
    assert 'id="attached-modules"' in svg
    assert 'id="calibration-scale-bar"' in svg
    assert 'width="50.0"' in svg
    assert "Ultrasonic Front" in svg
    assert "<circle " in svg


def test_cad_export_step_endpoint() -> None:
    """POST .../cad/export/step returns application/step with ISO-10303-21 STEP payload."""
    client = _client()
    pid = client.post("/api/microbit/projects", json={"name": "STEP Case", "board_id": "microbit_v2"}).json()["project"]["id"]
    client.post(f"/api/microbit/projects/{pid}/cad/pro-case")

    resp = client.post(f"/api/microbit/projects/{pid}/cad/export/step")
    assert resp.status_code == 200
    assert "application/step" in resp.headers.get("content-type", "")
    assert resp.headers.get("content-disposition", "").endswith('.step"')
    assert b"ISO-10303-21" in resp.content


def test_release_zip_includes_svg_split_lid_parts_and_step() -> None:
    """Release ZIP bundles mounting_template_1to1.svg, separate base/lid STLs when split_lid_enabled, and STEP."""
    client = _client()
    pid = client.post("/api/microbit/projects", json={"name": "Split Box", "board_id": "microbit_v2"}).json()["project"]["id"]
    pro_res = client.post(f"/api/microbit/projects/{pid}/cad/pro-case").json()
    cad_doc = dict(pro_res["project"]["cad_document"])
    cad_doc["split_lid_enabled"] = True
    cad_doc["split_z_mm"] = 18.0
    client.patch(f"/api/microbit/projects/{pid}", json={"cad_document": cad_doc})

    z_resp = client.post(f"/api/microbit/projects/{pid}/prototype/export.zip")
    assert z_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z_resp.content)) as zf:
        names = set(zf.namelist())
        assert "Documentation/mounting_template_1to1.svg" in names
        assert "3D_Printing/enclosure_base.stl" in names
        assert "3D_Printing/enclosure_lid.stl" in names
        assert "3D_Printing/enclosure.step" in names
        assert len(zf.read("3D_Printing/enclosure_base.stl")) > 84
        assert len(zf.read("3D_Printing/enclosure_lid.stl")) > 84
        assert b"ISO-10303-21" in zf.read("3D_Printing/enclosure.step")


def test_compile_rules_to_board_code_for_all_boards() -> None:
    """compile_rules_to_board_code targets micro:bit MicroPython, Pi 5 gpiozero/smbus2, and PuppyPi ROS 2."""
    atts = [
        {"id": "a1", "accessory_id": "sg90_servo", "label": "Pan Servo", "pin": "GPIO18"},
        {"id": "a2", "accessory_id": "hiwonder_touch_sensor", "label": "Touch Pad", "pin": "GPIO17"},
        {"id": "a3", "accessory_id": "hiwonder_ultrasonic_v56", "label": "Ultrasonic", "pin": "GPIO3"},
    ]
    rules = [
        {
            "trigger": "button_a",
            "led_icon": "HEART",
            "speak_text": "Hello Robot",
            "sound_effect": "chime",
            "servo_angle": 120,
            "neopixel_hex": "#22d3ee",
        },
        {
            "trigger": "ultrasonic_near",
            "led_icon": "SURPRISED",
            "speak_text": "Obstacle ahead",
            "sound_effect": "slide",
            "servo_angle": 45,
            "neopixel_hex": "#ef4444",
        },
    ]

    # micro:bit v2 delegates to compile_rules_to_micropython
    mb_code = compile_rules_to_board_code(atts, rules, board_id="microbit_v2", project_name="MB Bot")
    assert mb_code == compile_rules_to_micropython(atts, rules, project_name="MB Bot")
    assert "from microbit import *" in mb_code

    # Raspberry Pi 5 -> gpiozero + smbus2 valid Python 3
    pi_code = compile_rules_to_board_code(atts, rules, board_id="rpi5_16gb", project_name="Pi5 Rover")
    assert "from gpiozero import" in pi_code
    assert "import smbus2" in pi_code
    assert "AngularServo(18" in pi_code
    assert "Hello Robot" in pi_code
    compile(pi_code, "<rpi5_code>", "exec")

    # PuppyPi Pro -> ROS 2 Humble rclpy Node valid Python 3
    puppy_code = compile_rules_to_board_code(atts, rules, board_id="puppypi_pro", project_name="Puppy Guardian")
    assert "import rclpy" in puppy_code
    assert "from rclpy.node import Node" in puppy_code
    assert "class PuppyPiPrototypeNode(Node):" in puppy_code
    assert "Obstacle ahead" in puppy_code
    compile(puppy_code, "<puppypi_code>", "exec")

    # CLI command uses board-aware compiler
    cli_res = execute_copilot_cli_command(
        {"name": "Pi5 CLI", "board_id": "rpi5_16gb", "attachments": atts, "sim_rules": rules},
        "/status",
    )
    assert "import smbus2" in cli_res["code"]
