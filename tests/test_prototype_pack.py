"""Unit and API tests for the Engineering Concept-to-3D-Printed-Prototype Package Engine."""

from __future__ import annotations

import io
import zipfile

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes_microbit import router as microbit_router
from src.microbit.prototype_pack import (
    build_prototype_release_zip,
    compute_engineering_bom,
    compute_power_budget,
    compute_wire_cut_list,
)


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(microbit_router)
    return TestClient(app)


def test_power_budget_catches_3v3_overload_and_computes_125pct_psu() -> None:
    """Connecting a servo + NeoPixels on micro:bit flags 3.3V peak overload (>190mA) and 125% PSU."""
    atts = [
        {"id": "a1", "accessory_id": "sg90_servo", "label": "SG90 Servo", "pin": "P0"},
        {"id": "a2", "accessory_id": "neopixel_8", "label": "NeoPixel 8", "pin": "P1"},
    ]
    pb = compute_power_budget("microbit_v2", atts)
    assert pb["status"] == "warn"
    assert pb["ext_3v3_peak_ma"] > pb["rail_3v3_limit_ma"]
    assert pb["recommended_psu_ma"] >= int(pb["total_peak_ma"] * 1.25)
    assert len(pb["warnings"]) >= 1


def test_unified_bom_counts_brass_inserts_screws_and_wire_lengths() -> None:
    """BOM auto-counts M3 brass heat-set inserts + SHCS screws and wire cut list computes mm lengths."""
    atts = [
        {
            "id": "a1",
            "accessory_id": "hiwonder_temp_hum_v11",
            "label": "AHT10",
            "pin": "P19",
            "secondary_pin": "P20",
            "position_mm": [20.0, -45.0, 0.0],
        }
    ]
    cad_doc = {
        "material_id": "petg",
        "infill_pct": 25,
        "nozzle_mm": 0.4,
        "features": [
            {"id": "b1", "kind": "heat_set_boss", "enabled": True, "insert_size": "M3"},
            {"id": "b2", "kind": "heat_set_boss", "enabled": True, "insert_size": "M3"},
        ],
    }
    bom = compute_engineering_bom("microbit_v2", atts, cad_doc, dfm={"mass_g": 28.0, "estimated_cost_usd": 0.73})
    cats = {i["category"] for i in bom["items"]}
    assert {"Controller", "Electronics", "Heat-Set Insert", "Fastener", "3D Print"} <= cats
    assert bom["total_cost_usd"] > 20.0
    assert bom["total_mass_g"] > 30.0

    cuts = compute_wire_cut_list("microbit_v2", atts)
    assert len(cuts) == 4
    assert all(c["length_mm"] >= 45 for c in cuts)
    assert any(c["awg"] == "22 AWG" for c in cuts)
    assert any(c["awg"] == "26 AWG" for c in cuts)


def test_prototype_summary_and_release_zip_api_routes() -> None:
    """GET summary and POST export.zip work both with empty CAD and with a full Pro Hardware Case."""
    client = _client()
    pid = client.post("/api/microbit/projects", json={"name": "Maker Kit", "board_id": "microbit_v2"}).json()["project"]["id"]

    # Empty CAD still exports cleanly (Constraint Guardian C2)
    z_empty = client.post(f"/api/microbit/projects/{pid}/prototype/export.zip")
    assert z_empty.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z_empty.content)) as zf:
        names = set(zf.namelist())
        assert {"BOM/bom.csv", "Electronics/wire_cut_list.csv", "Electronics/firmware.py", "Documentation/ASSEMBLY_AND_BRINGUP.md"} <= names

    # Build Pro Case -> ZIP includes watertight .3mf and .stl too!
    client.post(f"/api/microbit/projects/{pid}/cad/pro-case")
    sum_res = client.get(f"/api/microbit/projects/{pid}/prototype/summary")
    assert sum_res.status_code == 200
    body = sum_res.json()
    assert len(body["readiness"]["gates"]) == 4
    assert len(body["bringup_checklist"]) >= 5

    z_full = client.post(f"/api/microbit/projects/{pid}/prototype/export.zip")
    assert z_full.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z_full.content)) as zf:
        names = zf.namelist()
        assert any(n.endswith(".3mf") for n in names)
        assert any(n.endswith(".stl") for n in names)
        guide = zf.read("Documentation/ASSEMBLY_AND_BRINGUP.md").decode("utf-8")
        assert "MULTIMETER CONTINUITY CHECK" in guide
