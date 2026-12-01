"""Tests for Full Design File Importer, Multi-Unit Auto-Assembler, XIAO ESP32S3/nRF52840 & Snapmaker U1."""

from __future__ import annotations

import asyncio
import io
import json
import zipfile
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_microbit as routes_microbit
from src.db.audit_store import InMemoryAuditStore
from src.db.repository import InMemoryTwinRepository
from src.microbit.ai_copilot import run_microbit_copilot_turn
from src.microbit.bridge import build_xiao_platformio_zip
from src.microbit.cad_kernel import check_cad_collisions, export_cad_mesh
from src.microbit.catalog import BOARD_PROFILES
from src.microbit.design_importer import parse_design_document
from src.microbit.print_materials import PRINTER_PROFILES
from src.microbit.project_store import MicrobitProjectStore
from src.security.policy_gate import PolicyGate

BAGGAGE_PRO_DUO_SPEC = """Here is your complete prototype build list for both units of the Baggage Claims Pro Duo, followed by the business plan and sales approach built around this two-unit flagship.
Build List: Unit A — Carry-On Pro (~$42 Prototype)
Component
Exact Spec / Model
Qty
Est. Price
Where to Buy
MCU
Seeed XIAO ESP32S3 (8 MB Flash, BLE 5.0, built-in Li-Po charger) pre-soldered X004IJNBVP
1
$7.50
Micro Center / DigiKey / Amazon
Audio Amp
MAX98357A 3.2W Class-D I2S mono breakout [manuals](https://manuals.plus/m/0fdc6367ab1f71e5fbda00220b55e21c349d274550a64d17d10b17b11b795445)
1
$5.95
Adafruit / Amazon
Speaker
40 mm 4 Ω 3W full-range mini speaker (enclosed/cavity style)
1
$4.00
Amazon / DigiKey
Handle Sensor
Interlink FSR 408 strip (100 mm or 200 mm, solder tabs)
1
$3.99
Interlink / DigiKey / Adafruit
Motion Sensor
LSM6DS3 (or MPU-6050) 6-axis IMU I2C breakout
1
$6.00
Amazon / SparkFun
Battery
3.7V 1000 mAh Li-Po with JST-PH connector (cabin-legal)
1
$8.95
Adafruit / Amazon
Misc / Wrap
10 kΩ resistor (FSR divider), neoprene luggage handle wrap, 26 AWG wire
1 lot
$6.00
Amazon / Hardware store
Total Unit A Prototype: ~$42.40 (drops to ~$11–$14 at 1,000-unit custom PCB production).
Build List: Unit B — Baggage Tag Sidekick (~$16 Prototype)
Component
Exact Spec / Model
Qty
Est. Price
Where to Buy
MCU
Seeed XIAO MG24 or XIAO nRF52840 (ultra-low-power BLE)
1
$9.16
Micro Center / Seeed
Voice Module
WT588F02B-8S (or DFPlayer Mini for bench testing)
1
$2.50
AliExpress / Amazon
Speaker
20 mm 8 Ω 0.5W ultra-thin mylar/mini speaker
1
$1.50
Amazon / DigiKey
Power
2× CR2032 coin-cell holder + 2× CR2032 cells (add M2 screw on case for UL 4200A)
1
$2.00
Amazon / DigiKey
Tag Hardware
Braided steel luggage-tag cable loop
1
$1.00
Amazon
Total Unit B Prototype: ~$16.16 (drops to ~$4.50–$6.00 at 1,000-unit production).
Business Plan & Unit Economics
SKU
Target Retail
Est. Landed COGS (1k units)
Gross Margin (DTC)
Strategic Role
Baggage Tag (Robotic Solo)
$24.99
$6.50
~74%
Impulse gift / stocking stuffer
Carry-On Pro (Studio Voice)
$49.99
$14.50
~71%
Core traveler product
The Pro Duo (Carry-On + Tag)
$64.99
$21.00
~68%
Hero SKU (2-way BLE banter)
"""

WEEKEND_PUCK_SPEC = """Hardware and Build Cost
This is a weekend prototype with commodity parts:
MCU + audio: ESP32-S3 or, cheaper and simpler, a DFPlayer Mini MP3 module ($5.90 retail, ~$1.30 in quantity) triggered by a basic microcontroller — it plays MP3/WAV off a microSD card and directly drives a 3W speaker[dfrobot](https://www.dfrobot.com/product-1121.html)
MEMS accelerometer (MPU-6050 class, ~$1–2) for impact, free-fall, orientation, and pattern detection
3W mini cavity speaker, about $2.50–3.50[amazon](https://www.amazon.com/esp32-speaker/s?k=esp32+speaker)
MicroSD card, AA battery holder, strap/Velcro mount, 3D-printed enclosure

This is for ; The Concept: "Baggage Claims"
A palm-sized puck (think an old-school tape measure or a hockey puck) that straps to a luggage handle or drops into an exterior pocket. One button: on/off/volume.
"""


def _make_client() -> tuple[TestClient, FastAPI]:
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


def test_xiao_esp32s3_nrf52840_and_snapmaker_u1_profiles() -> None:
    """XIAO ESP32S3 (X004IJNBVP), XIAO nRF52840 & Snapmaker U1 are completely specified."""
    esp = BOARD_PROFILES["xiao_esp32s3"]
    assert "X004IJNBVP" in esp["name"]
    assert esp["dimensions_mm"] == [21.0, 17.8, 11.8]
    assert esp["usb_ids"]["vid"] == "0x303A"

    nrf = BOARD_PROFILES["xiao_nrf52840"]
    assert nrf["dimensions_mm"] == [21.0, 17.8, 7.2]
    assert nrf["usb_ids"]["vid"] == "0x2886"

    u1 = PRINTER_PROFILES["snapmaker_u1"]
    assert u1["bed_mm"] == [270, 270, 270]
    assert u1["toolheads"] == 4
    assert u1["enclosed"] is True

    zbytes, zname = build_xiao_platformio_zip(
        {"name": "Carry-On Pro", "board_id": "xiao_esp32s3", "code": "void setup(){}"}
    )
    assert "xiao_esp32s3" in zname
    with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
        ini = zf.read("platformio.ini").decode("utf-8")
        assert "seeed_xiao_esp32s3" in ini
        assert "X004IJNBVP" in ini


def test_parse_baggage_claims_pro_duo_and_weekend_puck() -> None:
    """Verifies verbatim multi-unit Pro Duo spec, economics table, and Weekend Puck PoC."""
    bp = asyncio.run(parse_design_document(BAGGAGE_PRO_DUO_SPEC, filename="baggage_claims_pro_duo.md"))
    assert bp["family_name"] == "Baggage Claims Pro Duo"
    assert len(bp["units"]) == 2

    unit_a, unit_b = bp["units"][0], bp["units"][1]
    assert unit_a["board_id"] == "xiao_esp32s3"
    assert len(unit_a["parts"]) == 5  # Amp, 40mm speaker, FSR 408, LSM6DS3, 1000mAh Li-Po
    assert unit_b["board_id"] == "xiao_mg24_sense"
    assert len(unit_b["parts"]) == 4  # WT588F02B-8S, 20mm speaker, 2xCR2032, Steel cable loop
    assert len(bp["economics"]) == 3
    assert bp["economics"][2]["sku"].startswith("The Pro Duo")

    puck_bp = asyncio.run(parse_design_document(WEEKEND_PUCK_SPEC, filename="weekend_poc.md"))
    assert len(puck_bp["units"]) == 1
    puck_unit = puck_bp["units"][0]
    assert puck_unit["shape_style"] == "puck"
    assert puck_unit["board_id"] == "xiao_esp32s3"
    keys = {p["key"] for p in puck_unit["parts"]}
    assert {"dfplayer_mini", "mpu6050_imu", "speaker_40mm_3w", "aa_battery_holder", "tactile_button_vol"} <= keys


def test_parse_csv_and_json_formats() -> None:
    """Design importer supports structured CSV and JSON multi-unit documents."""
    csv_text = (
        "Unit,Component,Spec,Qty,Price,Where to Buy\n"
        "Unit A,MCU,Seeed XIAO ESP32S3,1,$7.50,DigiKey\n"
        "Unit A,Motion Sensor,LSM6DS3 IMU Breakout,1,$6.00,SparkFun\n"
        "Unit B,MCU,Seeed XIAO nRF52840,1,$9.90,Seeed\n"
    )
    csv_bp = asyncio.run(parse_design_document(csv_text, filename="duo_bom.csv"))
    assert len(csv_bp["units"]) == 2
    assert csv_bp["units"][0]["board_id"] == "xiao_esp32s3"
    assert csv_bp["units"][1]["board_id"] == "xiao_nrf52840"

    json_text = json.dumps({"family_name": "JSON Tag Pair", "units": csv_bp["units"], "economics": []})
    json_bp = asyncio.run(parse_design_document(json_text, filename="duo_bom.json"))
    assert json_bp["family_name"] == "JSON Tag Pair"
    assert len(json_bp["units"]) == 2


def test_api_design_parse_file_and_build_multi_unit_with_zero_collisions() -> None:
    """End-to-end API upload -> preview -> build for Pro Duo (A+B) & Puck with 0 ERC/CAD collisions & valid STL/3MF."""
    client, _ = _make_client()

    # 1. File upload parse for Pro Duo
    up = client.post(
        "/api/microbit/design/parse-file",
        files={"file": ("pro_duo.md", BAGGAGE_PRO_DUO_SPEC.encode("utf-8"), "text/markdown")},
    )
    assert up.status_code == 200
    duo_bp = up.json()["blueprint"]

    # 2. Build Pro Duo (Unit A + Unit B)
    built = client.post(
        "/api/microbit/design/build",
        json={"blueprint": duo_bp, "build_enclosures": True, "generate_firmware": True},
    )
    assert built.status_code == 200
    data = built.json()
    assert len(data["created_projects"]) == 2
    proj_a, proj_b = data["created_projects"]

    assert proj_a["board_id"] == "xiao_esp32s3"
    assert proj_b["board_id"] == "xiao_mg24_sense"
    assert proj_a["wiring"]["ok"] is True
    assert proj_b["wiring"]["ok"] is True
    assert proj_a["product_family"]["family_id"] == proj_b["product_family"]["family_id"]
    assert set(proj_a["product_family"]["sibling_project_ids"]) == {proj_a["id"], proj_b["id"]}
    assert proj_a["cad_document"]["printer_id"] == "snapmaker_u1"
    assert proj_b["cad_document"]["printer_id"] == "snapmaker_u1"

    # Domain-aware enclosure features verified
    feat_names_a = " ".join(f["name"] for f in proj_a["cad_document"]["features"])
    feat_names_b = " ".join(f["name"] for f in proj_b["cad_document"]["features"])
    assert "Speaker Acoustic Grille" in feat_names_a
    assert "FSR Handle Flex-Ribbon Slot" in feat_names_a
    assert "UL 4200A M2 Captive Coin-Cell Screw Boss" in feat_names_b
    assert "Luggage Tag Cable Loop Eyelet" in feat_names_b

    # Collision check & STL/3MF export verified for both Unit A & Unit B
    for proj in (proj_a, proj_b):
        col = check_cad_collisions(proj)
        assert col["collision_count"] == 0
        stl_bytes, _ = export_cad_mesh(proj["cad_document"], board_id=proj["board_id"], fmt="stl")
        threemf_bytes, _ = export_cad_mesh(proj["cad_document"], board_id=proj["board_id"], fmt="3mf")
        assert len(stl_bytes) > 1000
        assert len(threemf_bytes) > 1000

    # 3. Parse + Build Weekend Puck PoC
    puck_parse = client.post(
        "/api/microbit/design/parse",
        json={"filename": "weekend_puck.md", "content": WEEKEND_PUCK_SPEC},
    )
    assert puck_parse.status_code == 200
    puck_built = client.post(
        "/api/microbit/design/build",
        json={"blueprint": puck_parse.json()["blueprint"], "build_enclosures": True, "generate_firmware": True},
    )
    assert puck_built.status_code == 200
    puck_proj = puck_built.json()["created_projects"][0]
    assert puck_proj["wiring"]["ok"] is True
    assert check_cad_collisions(puck_proj)["collision_count"] == 0
    assert len(puck_proj["sim_rules"]) >= 6


def test_copilot_import_design_cli_and_pasted_bom_detection() -> None:
    """Co-Pilot /import-design and pasted multi-unit BOMs return structured blueprints."""
    proj = {"id": "p_imp", "name": "Demo", "board_id": "xiao_esp32s3", "attachments": [], "sim_rules": []}

    cli_res = asyncio.run(
        run_microbit_copilot_turn(
            project=proj,
            user_message="/import-design " + BAGGAGE_PRO_DUO_SPEC,
        )
    )
    assert cli_res["provider"] == "design_parser"
    assert len(cli_res["design_blueprint"]["units"]) == 2

    auto_res = asyncio.run(
        run_microbit_copilot_turn(
            project=proj,
            user_message=BAGGAGE_PRO_DUO_SPEC,
        )
    )
    assert auto_res["provider"] == "design_parser"
    assert auto_res["design_blueprint"]["family_name"] == "Baggage Claims Pro Duo"


def test_delivered_amazon_inventory_and_snapmaker_u1_catalog() -> None:
    """Verify all 14 delivered/ordered accessories, 11 boards, stock metadata, and Snapmaker U1."""
    client, _ = _make_client()
    res = client.get("/api/microbit/catalog")
    assert res.status_code == 200
    payload = res.json()

    boards = payload["boards"]
    assert len(boards) == 11
    for new_bid in ("xiao_esp32s3_sense", "esp32_cam_ov2640", "xiao_esp32s3"):
        assert new_bid in boards
        dims = boards[new_bid].get("dimensions_mm")
        assert isinstance(dims, list) and len(dims) == 3 and all(v > 0 for v in dims)

    acc_by_id = {item["id"]: item for item in payload["accessories"]}
    expected_items = {
        "noyito_lsm6ds3_imu",
        "lsm6ds3tr_c_qwiic_imu",
        "nulllab_ns4168_i2s_amp_spk",
        "dfplayer_pro_128mb",
        "seeed_xiao_round_display",
        "meccanixity_fsr408_strip",
        "meccanixity_20mm_05w_spk",
        "qteatak_2xcr2032_switch_holder",
        "qwork_braided_steel_cable",
        "resistor_10k_fsr_divider",
        "eastbull_microsd_32gb",
        "geeekpi_35_touch_rpi",
        "miuzei_rpi4_case_psu",
        "anker_usbc_7in1_hub",
    }
    assert expected_items <= set(acc_by_id.keys())
    for item_id in expected_items:
        item = acc_by_id[item_id]
        dims = item.get("dimensions_mm")
        assert isinstance(dims, list) and len(dims) == 3 and all(v > 0 for v in dims), item_id
        assert item.get("in_stock") is True or bool(item.get("order_status")), item_id

    # Verify QTEATAK 6V series warning and Snapmaker U1 270x270x270 profile
    assert "6V series" in acc_by_id["qteatak_2xcr2032_switch_holder"]["power_note"]
    printers_res = client.get("/api/microbit/cad/materials")
    assert printers_res.status_code == 200
    printers = {p["id"]: p for p in printers_res.json().get("printers", [])}
    assert "snapmaker_u1" in printers
    assert printers["snapmaker_u1"]["bed_mm"] == [270, 270, 270]
    assert printers["snapmaker_u1"].get("toolheads") == 4
