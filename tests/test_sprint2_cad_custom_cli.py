"""Unit and API tests for Sprint 2: 3D Collision Check, Custom Components, and CSG CLI."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from src.app.factory import create_app
from src.microbit import catalog as mb_catalog


def _make_client() -> TestClient:
    app = create_app()
    return TestClient(app)


def test_cad_collision_detection_and_auto_clear() -> None:
    """Real 3D boolean interference detects overlapping parts and 1-Click Auto-Clear carves pockets."""
    client = _make_client()
    proj = client.post("/api/microbit/projects", json={"name": "Collision Test", "board_id": "microbit_v2"}).json()["project"]
    pid = proj["id"]

    # Place a part intentionally overlapping the shell wall (x=40, y=0) after building a small box enclosure
    proj["attachments"] = [
        {
            "id": "att_overlap",
            "accessory_id": "sg90_servo",
            "label": "SG90 Servo",
            "pin": "P0",
            "position_mm": [30.0, 0.0, 0.0],
            "rotation_deg": [0.0, 0.0, 0.0],
        }
    ]
    client.patch(f"/api/microbit/projects/{pid}", json={"attachments": proj["attachments"]})

    # Create a tight shell_enclosure whose wall runs right through x=30 (width=62 -> wall at x=28..31)
    cad_doc = {
        "material_id": "petg",
        "printer_id": "bambu_x1c",
        "features": [
            {
                "id": "ft_tight_shell",
                "name": "Tight Shell",
                "kind": "shell_enclosure",
                "operation": "join",
                "enabled": True,
                "size_mm": [62.0, 54.0, 30.0],
                "position_mm": [0.0, 0.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "wall_mm": 3.0,
                "corner_radius_mm": 2.0,
            }
        ],
    }
    res_put = client.patch(f"/api/microbit/projects/{pid}", json={"cad_document": cad_doc})
    assert res_put.status_code == 200

    res_col = client.get(f"/api/microbit/projects/{pid}/cad/collisions")
    assert res_col.status_code == 200
    body = res_col.json()
    assert body["has_enclosure"] is True
    assert body["collision_count"] >= 1
    assert "att_overlap" in body["colliding_ids"]
    assert body["total_overlap_mm3"] > 0

    # Run 1-Click Auto-Clear
    res_clr = client.post(f"/api/microbit/projects/{pid}/cad/auto-clear")
    assert res_clr.status_code == 200
    clr = res_clr.json()
    assert len(clr["added_cuts"]) >= 1
    assert clr["after"]["collision_count"] == 0


def test_custom_component_create_and_delete(tmp_path: Path, monkeypatch) -> None:
    """Users can create custom mm-accurate parts and delete them cleanly."""
    monkeypatch.setattr(mb_catalog, "CUSTOM_COMPONENTS_PATH", tmp_path / "custom_components.json")
    client = _make_client()

    res = client.post(
        "/api/microbit/catalog/custom",
        json={
            "name": "SparkFun BME680",
            "category": "sensor",
            "dimensions_mm": [25.4, 25.4, 4.5],
            "voltage_v": 3.3,
            "current_ma": 12.0,
            "unit_cost_usd": 18.95,
            "protocol": "I2C (0x77)",
            "i2c_address": "0x77",
            "color_hex": "#e11d48",
        },
    )
    assert res.status_code == 200
    comp = res.json()["component"]
    part_id = comp["id"]
    assert comp["custom"] is True
    assert comp["dimensions_mm"] == [25.4, 25.4, 4.5]
    assert part_id in mb_catalog.ACCESSORY_BY_ID

    # Built-in parts cannot be deleted
    res_builtin = client.delete("/api/microbit/catalog/custom/sg90_servo")
    assert res_builtin.status_code == 404

    # Custom part can be deleted
    res_del = client.delete(f"/api/microbit/catalog/custom/{part_id}")
    assert res_del.status_code == 200
    assert part_id not in mb_catalog.ACCESSORY_BY_ID


def test_ai_copilot_csg_cli_commands() -> None:
    """AI Co-Pilot CLI supports /procase, /split-lid, /material, /check-collisions, and /pack."""
    client = _make_client()
    proj = client.post("/api/microbit/projects", json={"name": "CLI CAD Test", "board_id": "microbit_v2"}).json()["project"]
    pid = proj["id"]

    # /procase
    r1 = client.post(f"/api/microbit/projects/{pid}/chat", json={"message": "/procase"})
    assert r1.status_code == 200
    assert r1.json()["client_action"] == "refresh_cad"
    assert len(r1.json()["project"]["cad_document"]["features"]) >= 1

    # /split-lid on 20
    r2 = client.post(f"/api/microbit/projects/{pid}/chat", json={"message": "/split-lid on 20"})
    assert r2.status_code == 200
    assert r2.json()["project"]["cad_document"]["split_lid_enabled"] is True
    assert r2.json()["project"]["cad_document"]["split_z_mm"] == 20.0

    # /material abs
    r3 = client.post(f"/api/microbit/projects/{pid}/chat", json={"message": "/material abs"})
    assert r3.status_code == 200
    assert r3.json()["project"]["cad_document"]["material_id"] == "abs"

    # /check-collisions
    r4 = client.post(f"/api/microbit/projects/{pid}/chat", json={"message": "/check-collisions"})
    assert r4.status_code == 200
    assert ("PASS" in r4.json()["assistant_reply"]) or ("INTERFERENCE" in r4.json()["assistant_reply"])

    # /pack
    r5 = client.post(f"/api/microbit/projects/{pid}/chat", json={"message": "/pack"})
    assert r5.status_code == 200
    assert r5.json()["client_action"] == "download_pack"
    assert "Prototype Pack" in r5.json()["assistant_reply"]
