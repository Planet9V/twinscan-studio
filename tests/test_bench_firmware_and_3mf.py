"""Unit tests for generalized field-test engine, 4-body Snapmaker U1 .3MF, and delivered XIAO firmware bundles."""

from __future__ import annotations

import asyncio
import io
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict

import pytest

from src.db.repository import InMemoryTwinRepository
from src.microbit.bridge import build_wiring_and_bringup_md, build_xiao_platformio_zip
from src.microbit.cad_kernel import (
    auto_clear_cad_collisions,
    build_pro_hardware_case_features,
    check_cad_collisions,
    export_cad_mesh,
    sanitize_cad_document,
)
from src.microbit.design_importer import (
    BAGGAGE_CLAIMS_GAG_RULES,
    assemble_design_blueprint,
    parse_design_document,
)
from src.microbit.field_test import (
    build_default_device_link_protocol,
    evaluate_field_test_run,
    parse_field_telemetry,
    sanitize_device_link_protocol,
)
from src.microbit.project_store import MicrobitProjectStore
from tests.test_design_file_importer import BAGGAGE_PRO_DUO_SPEC


def test_field_test_engine_generic_iot_pair_csv_kv_json() -> None:
    """Field-test parser and evaluator work cleanly on a generic non-Baggage-Claims IoT pair."""
    generic_proto = sanitize_device_link_protocol(
        {
            "protocol_name": "Greenhouse Mesh Sensor Link",
            "transport": "esp_now",
            "roles": [
                {"unit_id": "gateway_01", "label": "Greenhouse Gateway", "role": "gateway", "board_id": "xiao_esp32s3"},
                {"unit_id": "soil_node_01", "label": "Soil Moisture Node", "role": "node", "board_id": "xiao_mg24_sense"},
                {"unit_id": "vent_node_02", "label": "Roof Vent Actuator", "role": "node", "board_id": "xiao_mg24_sense"},
            ],
            "trigger_rules": {
                "trigger_rssi_dbm": -70,
                "rearm_rssi_dbm": -84,
                "cooldown_s": 15.0,
                "event_bits": [
                    {"bit": 0, "name": "soil_dry", "description": "Moisture < 25%", "severity": "warn"},
                    {"bit": 1, "name": "temp_high", "description": "Air temp > 34C", "severity": "critical"},
                ],
                "sensor_thresholds": {"min_battery_v": 3.2},
            },
            "payload_schema": {
                "manufacturer_id": "0x02E5",
                "byte_length": 10,
                "crc_mode": "crc8",
            },
            "interaction_scripts": [
                {
                    "id": "irrigate_cycle",
                    "name": "Auto-Irrigation Handshake",
                    "trigger_event": "soil_dry",
                    "turns": [
                        {"actor_unit_id": "soil_node_01", "action": "publish_alert", "cue_id": "cue_soil_dry", "delay_ms": 0},
                        {"actor_unit_id": "gateway_01", "action": "open_valve", "cue_id": "cue_valve_open", "delay_ms": 400},
                    ],
                }
            ],
        }
    )
    assert generic_proto["transport"] == "esp_now"
    assert len(generic_proto["roles"]) == 3
    assert generic_proto["payload_schema"]["manufacturer_id"] == "0x02E5"
    assert len(generic_proto["interaction_scripts"][0]["turns"]) == 2

    generic_project = {
        "id": "mb_greenhouse_01",
        "name": "Greenhouse Gateway",
        "board_id": "xiao_esp32s3",
        "device_link_protocol": generic_proto,
    }

    # 1. CSV telemetry passing all gates (2 RSSI trigger crossings with rearm hysteresis)
    csv_log = (
        "ts_ms,unit_id,event,rssi_dbm,vbat_v,crc_ok,payload_hex\n"
        "1000,gateway_01,scan,-88,3.86,true,E50201020100140F01AA\n"
        "2000,gateway_01,soil_dry,-65,3.84,true,E50201020100140F02BB\n"
        "3000,gateway_01,scan,-86,3.83,true,E50201020000140F03CC\n"
        "4000,gateway_01,temp_high,-62,3.81,true,E50201020200140F04DD\n"
    )
    res_csv = evaluate_field_test_run(generic_project, csv_log)
    assert res_csv["passed"] is True
    assert res_csv["parse_info"]["format"] == "csv"
    assert res_csv["metrics"]["event_count"] == 4
    assert res_csv["metrics"]["rssi_trigger_crossings"] == 2
    assert res_csv["metrics"]["rssi_rearm_count"] == 1
    assert res_csv["metrics"]["brownout_detected"] is False
    assert res_csv["metrics"]["packets_valid"] == 4
    assert len(res_csv["evidence_items"]) == 4

    # 2. WebSerial key=value log catching brownout + CRC failure
    kv_log = (
        "[1000ms] unit=gateway_01 event=scan rssi=-75 vbat=3.55 crc=ok payload=E50201020100140F01AA\n"
        "[2000ms] unit=gateway_01 event=brownout_reset rssi=-64 vbat=2.85 crc=fail payload=E50201\n"
    )
    parsed_kv = parse_field_telemetry(kv_log)
    assert parsed_kv["format"] == "kv"
    assert parsed_kv["parsed_count"] == 2
    res_kv = evaluate_field_test_run(generic_project, kv_log)
    assert res_kv["passed"] is False
    assert res_kv["metrics"]["brownout_detected"] is True
    assert res_kv["metrics"]["packets_invalid"] == 1
    assert "FAIL" in res_kv["summary"]


def test_field_test_engine_baggage_claims_pro_duo_and_importer_protocol() -> None:
    """Design importer populates device_link_protocol and field_test evaluates NDJSON Pro Duo runs."""
    repo = InMemoryTwinRepository()
    store = MicrobitProjectStore()
    store.attach_repository(repo)

    bp = asyncio.run(parse_design_document(BAGGAGE_PRO_DUO_SPEC, filename="baggage_claims_pro_duo.md"))
    assert "device_link_protocol" in bp
    assert bp["device_link_protocol"]["transport"] == "ble_adv_gatt"
    assert len(bp["device_link_protocol"]["roles"]) == 2

    built = assemble_design_blueprint(store, bp, build_enclosures=True, generate_firmware=True)
    proj_a, proj_b = built["created_projects"]
    dlp_a = proj_a["product_family"]["device_link_protocol"]
    assert dlp_a["trigger_rules"]["trigger_rssi_dbm"] == -68
    assert dlp_a["trigger_rules"]["rearm_rssi_dbm"] == -82
    assert {r.get("project_id") for r in dlp_a["roles"]} == {proj_a["id"], proj_b["id"]}

    ndjson_log = "\n".join(
        [
            json.dumps({"ts_ms": 100, "unit_id": "unit_a", "event": "boot", "vbat_v": 4.02}),
            json.dumps({
                "ts_ms": 1500,
                "unit_id": "unit_a",
                "event": "proximity_match",
                "rssi_dbm": -63,
                "vbat_v": 3.92,
                "event_mask": 3,
                "crc_ok": True,
                "payload_hex": "FFFF01020300B80B01C4",
            }),
            json.dumps({
                "ts_ms": 4000,
                "unit_id": "unit_a",
                "event": "ble_adv_rx",
                "rssi_dbm": -85,
                "vbat_v": 3.90,
                "crc_ok": True,
                "payload_hex": "FFFF01020300B80B02D1",
            }),
        ]
    )
    report = evaluate_field_test_run(proj_a, ndjson_log)
    assert report["passed"] is True
    assert report["parse_info"]["format"] == "jsonl"
    assert report["metrics"]["rssi_trigger_crossings"] == 1
    assert report["metrics"]["rssi_rearm_count"] == 1
    assert report["metrics"]["battery_min_v"] == pytest.approx(3.90, abs=0.01)
    assert report["metrics"]["packets_valid"] == 2
    assert report["metrics"]["packets_invalid"] == 0


def test_snapmaker_u1_four_body_3mf_and_xiao_esp32s3_clearance() -> None:
    """Snapmaker U1 .3MF exports 4 watertight <object id='1..4'> bodies mapped to extruders 1..4 with >=15mm XIAO clearance."""
    # Even if given a shallow shell, xiao_esp32s3 enforces >= 15.0 mm internal height for 11.8 mm X004IJNBVP headers
    shallow_doc: Dict[str, Any] = {
        "name": "Carry-On Pro Shallow Test",
        "material_id": "petg",
        "printer_id": "snapmaker_u1",
        "features": [
            {
                "id": "f_shell",
                "name": "Base Shell",
                "kind": "shell_enclosure",
                "operation": "join",
                "enabled": True,
                "size_mm": [58.0, 48.0, 14.0],
                "position_mm": [0.0, 0.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "wall_mm": 2.4,
                "corner_radius_mm": 4.0,
            }
        ],
    }
    raw_3mf, _ = export_cad_mesh(shallow_doc, board_id="xiao_esp32s3", fmt="3mf")
    with zipfile.ZipFile(io.BytesIO(raw_3mf), "r") as zf:
        names = set(zf.namelist())
        assert {"3D/3dmodel.model", "Metadata/model_settings.config", "Metadata/snapmaker_u1_manifest.json"} <= names

        model_root = ET.fromstring(zf.read("3D/3dmodel.model"))
        ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        objects = model_root.findall(".//m:resources/m:object", ns)
        assert [o.attrib["id"] for o in objects] == ["1", "2", "3", "4"]
        build_items = model_root.findall(".//m:build/m:item", ns)
        assert [it.attrib["objectid"] for it in build_items] == ["1", "2", "3", "4"]

        cfg_xml = zf.read("Metadata/model_settings.config").decode("utf-8")
        for idx in ("1", "2", "3", "4"):
            assert f'<metadata key="extruder" value="{idx}"/>' in cfg_xml

        manifest = json.loads(zf.read("Metadata/snapmaker_u1_manifest.json").decode("utf-8"))
        assert manifest["toolheads"] == 4
        assert manifest["internal_height_mm"] >= 15.0
        assert manifest["xiao_header_clearance_ok"] is True
        assert len(manifest["bodies"]) == 4
        assert all(b["watertight"] is True for b in manifest["bodies"])
        # T1 accent inlay plate is 0.4 mm thick
        t1_body = next(b for b in manifest["bodies"] if b["toolhead"] == "T1")
        assert t1_body["extents_mm"][2] == pytest.approx(0.4, abs=0.05)


def test_delivered_three_bench_units_platformio_zips_and_wiring_sheets() -> None:
    """Unit A, Unit B, and Weekend Puck PlatformIO ZIPs have real lib_deps, C++ drivers, and safety wiring sheets."""
    duo_proto = build_default_device_link_protocol(
        "Baggage Claims Pro Duo",
        [
            {"unit_label": "Unit A", "name": "Carry-On Pro", "board_id": "xiao_esp32s3", "role": "BLE Central"},
            {"unit_label": "Unit B", "name": "Baggage Tag Sidekick", "board_id": "xiao_nrf52840", "role": "BLE Peripheral"},
        ],
    )

    # 1. Unit A (XIAO ESP32S3 + NS4168 on VBAT + LSM6DS3 0x6A + FSR408 ADC1 D0 + NimBLE Central)
    unit_a = {
        "name": "Baggage Claims Pro Duo — Unit A: Carry-On Pro",
        "board_id": "xiao_esp32s3",
        "attachments": [
            {"id": "a1", "accessory_id": "nulllab_ns4168_i2s_amp_spk", "label": "NULLLAB NS4168 I2S Amp", "pin": "D1", "secondary_pin": "D2"},
            {"id": "a2", "accessory_id": "noyito_lsm6ds3_imu", "label": "NOYITO LSM6DS3 IMU", "pin": "D4", "secondary_pin": "D5"},
            {"id": "a3", "accessory_id": "meccanixity_fsr408_strip", "label": "MECCANIXITY FSR408 Strip", "pin": "D0"},
            {"id": "a4", "accessory_id": "resistor_10k_fsr_divider", "label": "10kΩ FSR Divider", "pin": "MECH"},
        ],
        "sim_rules": BAGGAGE_CLAIMS_GAG_RULES,
        "device_link_protocol": duo_proto,
    }
    z_a, _ = build_xiao_platformio_zip(unit_a, regenerate_firmware=True)
    with zipfile.ZipFile(io.BytesIO(z_a), "r") as zf:
        ini_a = zf.read("platformio.ini").decode("utf-8")
        cpp_a = zf.read("src/main.cpp").decode("utf-8")
        md_a = zf.read("WIRING_AND_BRINGUP.md").decode("utf-8")
        assert "platform = espressif32@6.9.0" in ini_a
        assert "NimBLE-Arduino" in ini_a
        assert "SparkFun LSM6DS3 Breakout" in ini_a
        assert "#include <NimBLEDevice.h>" in cpp_a
        assert "#include <SparkFunLSM6DS3.h>" in cpp_a
        assert 'NimBLEDevice::init("Baggage Claims Pro Duo Unit")' in cpp_a
        assert "#include <driver/i2s.h>" in cpp_a
        assert "0x6A" in cpp_a
        assert "FSR_HANDLE_PIN" in cpp_a
        assert "-68" in cpp_a and "-82" in cpp_a
        assert "0xFF" in cpp_a
        assert "VBAT" in md_a and "NEVER 3V3" in md_a
        assert "ADC1" in md_a

    # 2. Unit B (XIAO nRF52840 + DFPlayer Pro D6/D7 + 20mm 0.5W speaker + QTEATAK 2xCR2032 -> 3.0V parallel!)
    unit_b = {
        "name": "Baggage Claims Pro Duo — Unit B: Baggage Tag Sidekick",
        "board_id": "xiao_nrf52840",
        "attachments": [
            {"id": "b1", "accessory_id": "dfplayer_pro_128mb", "label": "DFPlayer Pro 128MB", "pin": "D6", "secondary_pin": "D7"},
            {"id": "b2", "accessory_id": "meccanixity_20mm_05w_spk", "label": "MECCANIXITY 20mm 0.5W Speaker", "pin": "SPK_OUT"},
            {"id": "b3", "accessory_id": "qteatak_2xcr2032_switch_holder", "label": "QTEATAK 2xCR2032 Holder", "pin": "3V3"},
        ],
        "sim_rules": BAGGAGE_CLAIMS_GAG_RULES,
        "device_link_protocol": duo_proto,
    }
    z_b, _ = build_xiao_platformio_zip(unit_b, regenerate_firmware=True)
    with zipfile.ZipFile(io.BytesIO(z_b), "r") as zf:
        ini_b = zf.read("platformio.ini").decode("utf-8")
        cpp_b = zf.read("src/main.cpp").decode("utf-8")
        md_b = zf.read("WIRING_AND_BRINGUP.md").decode("utf-8")
        assert "https://github.com/maxgerhardt/platform-nordicnrf52.git" in ini_b
        assert "board = xiaoblesense" in ini_b
        assert "ArduinoBLE" in ini_b
        assert "DFRobot_DF1201S" in ini_b
        assert "SparkFun LSM6DS3 Breakout" in ini_b
        assert "#include <ArduinoBLE.h>" in cpp_b
        assert 'BLE.setLocalName("Baggage Claims Pro Duo U")' in cpp_b
        assert "#include <DFRobot_DF1201S.h>" in cpp_b
        assert "setManufacturerData" in cpp_b
        assert "0xFF" in cpp_b
        assert "3.0V PARALLEL" in cpp_b.upper()
        assert "3.0V parallel" in md_b
        assert "UL 4200A" in md_b

    # 3. Weekend Puck PoC (XIAO ESP32S3 + DFPlayer Pro + LSM6DS3 + 3W speaker -> all 10 Ranked Gags classifier)
    puck = {
        "name": "Baggage Claims — Weekend Puck PoC",
        "board_id": "xiao_esp32s3",
        "attachments": [
            {"id": "p1", "accessory_id": "dfplayer_pro_128mb", "label": "DFPlayer Pro 128MB", "pin": "D6", "secondary_pin": "D7"},
            {"id": "p2", "accessory_id": "noyito_lsm6ds3_imu", "label": "NOYITO LSM6DS3 IMU", "pin": "D4", "secondary_pin": "D5"},
            {"id": "p3", "accessory_id": "external_speaker", "label": "40mm 3W Speaker", "pin": "SPK_OUT"},
        ],
        "sim_rules": BAGGAGE_CLAIMS_GAG_RULES,
    }
    z_p, _ = build_xiao_platformio_zip(puck, regenerate_firmware=True)
    with zipfile.ZipFile(io.BytesIO(z_p), "r") as zf:
        ini_p = zf.read("platformio.ini").decode("utf-8")
        cpp_p = zf.read("src/main.cpp").decode("utf-8")
        md_p = zf.read("WIRING_AND_BRINGUP.md").decode("utf-8")
        assert "DFRobot_DF1201S" in ini_p
        assert "SparkFun LSM6DS3 Breakout" in ini_p
        assert "classifyTenRankedGags" in cpp_p
        assert "01_drop_impact" in cpp_p and "10_scanner_double_tap" in cpp_p
        assert "playDfProTrack" in cpp_p
        assert "1 kΩ" in md_p or "1kΩ" in md_p

    # Also verify standalone helper returns non-empty wiring doc
    assert "Cold-Test Multimeter" in build_wiring_and_bringup_md(unit_a)


def test_exported_bench_kit_deliverables_exist_and_open_cleanly(tmp_path: Path) -> None:
    """Verify Snapmaker U1 .3MF and PlatformIO .zip bench deliverables export and open cleanly."""
    duo_proto = build_default_device_link_protocol(
        "Baggage Claims Pro Duo",
        [
            {"unit_label": "Unit A", "name": "Carry-On Pro", "board_id": "xiao_esp32s3", "role": "BLE Central"},
            {"unit_label": "Unit B", "name": "Baggage Tag Sidekick", "board_id": "xiao_nrf52840", "role": "BLE Peripheral"},
        ],
    )
    units = [
        (
            "unit_a_carry_on_pro",
            "xiao_esp32s3",
            "box",
            [
                {"id": "a1", "accessory_id": "nulllab_ns4168_i2s_amp_spk", "pin": "D1", "secondary_pin": "D2", "position_mm": [0.0, 32.0, 0.0]},
                {"id": "a2", "accessory_id": "noyito_lsm6ds3_imu", "pin": "D4", "secondary_pin": "D5", "position_mm": [-30.0, 0.0, 0.0]},
                {"id": "a3", "accessory_id": "meccanixity_fsr408_strip", "pin": "D0", "position_mm": [0.0, -30.0, 0.0]},
            ],
            duo_proto,
        ),
        (
            "unit_b_baggage_tag_sidekick",
            "xiao_nrf52840",
            "box",
            [
                {"id": "b1", "accessory_id": "dfplayer_pro_128mb", "pin": "D6", "secondary_pin": "D7", "position_mm": [0.0, 28.0, 0.0]},
                {"id": "b2", "accessory_id": "meccanixity_20mm_05w_spk", "pin": "SPK_OUT", "position_mm": [-28.0, 0.0, 0.0]},
                {"id": "b3", "accessory_id": "qteatak_2xcr2032_switch_holder", "pin": "3V3", "position_mm": [0.0, -32.0, 0.0]},
            ],
            duo_proto,
        ),
        (
            "weekend_puck_poc",
            "xiao_esp32s3",
            "puck",
            [
                {"id": "p1", "accessory_id": "dfplayer_pro_128mb", "pin": "D6", "secondary_pin": "D7", "position_mm": [0.0, 28.0, 0.0]},
                {"id": "p2", "accessory_id": "noyito_lsm6ds3_imu", "pin": "D4", "secondary_pin": "D5", "position_mm": [-28.0, 0.0, 0.0]},
                {"id": "p3", "accessory_id": "external_speaker", "pin": "SPK_OUT", "position_mm": [0.0, -36.0, 0.0]},
            ],
            None,
        ),
    ]
    for slug, bid, shape, atts, proto in units:
        feats = build_pro_hardware_case_features(bid, atts, material_id="petg", shape_style=shape)
        cad_doc = sanitize_cad_document(
            {
                "name": slug,
                "material_id": "petg",
                "printer_id": "snapmaker_u1",
                "split_lid_enabled": True,
                "split_z_mm": round(max(12.0, float(feats[0]["size_mm"][2]) - 4.0), 1),
                "features": feats,
            }
        )
        proj = {
            "id": slug,
            "name": slug,
            "board_id": bid,
            "attachments": atts,
            "sim_rules": BAGGAGE_CLAIMS_GAG_RULES,
            "device_link_protocol": proto,
            "cad_document": cad_doc,
        }
        proj["cad_document"] = auto_clear_cad_collisions(proj)["cad_document"]
        assert check_cad_collisions(proj)["collision_count"] == 0

        raw_3mf, _ = export_cad_mesh(proj["cad_document"], board_id=bid, fmt="3mf")
        out_3mf = tmp_path / f"{slug}_snapmaker_u1.3mf"
        out_3mf.write_bytes(raw_3mf)
        with zipfile.ZipFile(out_3mf, "r") as zf:
            manifest = json.loads(zf.read("Metadata/snapmaker_u1_manifest.json").decode("utf-8"))
            assert len(manifest["bodies"]) == 4
            assert all(b["watertight"] for b in manifest["bodies"])
            if bid in {"xiao_esp32s3", "xiao_esp32s3_sense"}:
                assert manifest["internal_height_mm"] >= 15.0

        raw_zip, _ = build_xiao_platformio_zip(proj, regenerate_firmware=True)
        out_zip = tmp_path / f"{slug}_{bid}_firmware.zip"
        out_zip.write_bytes(raw_zip)
        with zipfile.ZipFile(out_zip, "r") as zf:
            assert {"platformio.ini", "src/main.cpp", "WIRING_AND_BRINGUP.md"} <= set(zf.namelist())

    # Also verify pre-exported bench kit directory when running on the local workbench host
    bench_dir = Path("/Users/jim/.gemini/antigravity/brain/ed53e82f-22ae-43cb-aa27-99b3d98d7534/scratch/bench_kit")
    if bench_dir.exists():
        for fname in (
            "unit_a_carry_on_pro_snapmaker_u1.3mf",
            "unit_b_baggage_tag_sidekick_snapmaker_u1.3mf",
            "weekend_puck_poc_snapmaker_u1.3mf",
        ):
            with zipfile.ZipFile(bench_dir / fname, "r") as zf:
                manifest = json.loads(zf.read("Metadata/snapmaker_u1_manifest.json").decode("utf-8"))
                assert len(manifest["bodies"]) == 4
                assert all(b["watertight"] for b in manifest["bodies"])
        for fname in (
            "unit_a_carry_on_pro_xiao_esp32s3_firmware.zip",
            "unit_b_baggage_tag_sidekick_xiao_nrf52840_firmware.zip",
            "weekend_puck_poc_xiao_esp32s3_firmware.zip",
        ):
            with zipfile.ZipFile(bench_dir / fname, "r") as zf:
                assert {"platformio.ini", "src/main.cpp", "WIRING_AND_BRINGUP.md"} <= set(zf.namelist())
