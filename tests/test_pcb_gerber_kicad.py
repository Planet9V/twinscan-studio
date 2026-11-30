"""Unit and API tests for 2-Layer Carrier PCB auto-router, RS-274X Gerbers, KiCad export & ZIP bundling."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from src.app.config import Settings
from src.app.factory import create_app
from src.microbit.pcb_exporter import export_gerbers_zip, export_kicad_pcb, generate_carrier_pcb_layout
from src.microbit.prototype_pack import build_prototype_release_zip


def _sample_project() -> dict:
    """Return a realistic wired Hardware Lab project."""
    return {
        "id": "proj-pcb-test",
        "name": "EnvStation Carrier",
        "board_id": "microbit_v2",
        "attachments": [
            {
                "id": "att-1",
                "accessory_id": "hiwonder_temp_hum_v11",
                "label": "Temp & Humidity",
                "pin_id": "I2C",
                "protocol": "I2C",
            },
            {
                "id": "att-2",
                "accessory_id": "sg90_servo",
                "label": "Gate Servo",
                "pin_id": "P0",
                "protocol": "PWM",
            },
        ],
        "code": "# test",
    }


def test_carrier_pcb_layout_and_drc_pass() -> None:
    """Carrier PCB layout places host header, module headers, mounting holes, traces, and passes DRC."""
    layout = generate_carrier_pcb_layout(_sample_project())
    assert layout["board"]["layers"] == 2
    assert len(layout["mounting_holes"]) == 4
    assert len(layout["footprints"]) == 3  # J1 host + J2 + J3
    assert len(layout["traces"]) > 0
    assert layout["drc"]["status"] == "PASS"


def test_gerber_zip_and_kicad_pcb_syntax() -> None:
    """Exported Gerbers ZIP has all RS-274X layers + Excellon drills + BOM/CPL and valid KiCad S-expression."""
    proj = _sample_project()
    zbytes, zname = export_gerbers_zip(proj)
    assert zname.endswith(".zip")
    with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
        names = set(zf.namelist())
        for req in ("board.gtl", "board.gbl", "board.gts", "board.gbs", "board.gto", "board.gbo", "board.gko", "board.drl", "bom_jlcpcb.csv", "cpl_jlcpcb.csv"):
            assert req in names
        gtl = zf.read("board.gtl").decode("utf-8")
        assert "%FSLAX46Y46*%" in gtl
        assert "M02*" in gtl
        drl = zf.read("board.drl").decode("utf-8")
        assert "M48" in drl and "M30" in drl

    kicad_txt, kicad_name = export_kicad_pcb(proj)
    assert kicad_name.endswith(".kicad_pcb")
    assert kicad_txt.startswith("(kicad_pcb (version 20240108)")
    assert kicad_txt.count("(") == kicad_txt.count(")")


def test_pcb_endpoints_and_prototype_zip_bundle() -> None:
    """PCB routes return HTTP 200 and Maker Release .ZIP includes PCB_Fabrication/ assets."""
    settings = Settings(database_url="", openrouter_api_key="")
    app = create_app(settings=settings)
    with TestClient(app) as client:
        created = client.post("/api/microbit/projects", json={"name": "PCB Integration Test", "board_id": "rpi5_16gb"})
        assert created.status_code == 200
        pid = created.json()["project"]["id"]

        layout_r = client.get(f"/api/microbit/projects/{pid}/pcb/layout")
        assert layout_r.status_code == 200
        assert layout_r.json()["drc"]["status"] == "PASS"

        gerber_r = client.get(f"/api/microbit/projects/{pid}/pcb/gerbers.zip")
        assert gerber_r.status_code == 200
        with zipfile.ZipFile(io.BytesIO(gerber_r.content), "r") as zf:
            assert "board.gtl" in zf.namelist()

        kicad_r = client.get(f"/api/microbit/projects/{pid}/pcb/kicad")
        assert kicad_r.status_code == 200
        assert "(kicad_pcb" in kicad_r.text

    pack_bytes, _ = build_prototype_release_zip(_sample_project())
    with zipfile.ZipFile(io.BytesIO(pack_bytes), "r") as pz:
        pnames = set(pz.namelist())
        assert "PCB_Fabrication/gerbers_jlcpcb.zip" in pnames
        assert "PCB_Fabrication/carrier_board.kicad_pcb" in pnames
