"""Unit and API tests for the manifold3d CSG Boolean CAD Kernel, 3D-Print Materials & DFM Engine."""

from __future__ import annotations

import trimesh
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes_microbit import router as microbit_router
from src.microbit.cad_kernel import (
    build_pro_hardware_case_features,
    evaluate_cad_document,
    export_cad_mesh,
    save_imported_mesh_file,
)
from src.microbit.print_materials import PRINT_MATERIALS, PRINTER_PROFILES


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(microbit_router)
    return TestClient(app)


def test_csg_boolean_join_cut_intersect_watertight() -> None:
    """manifold3d CSG evaluates real JOIN + CUT + M3 Heat-Set Boss into a watertight solid."""
    doc = {
        "material_id": "petg",
        "printer_id": "bambu_x1c",
        "nozzle_mm": 0.4,
        "infill_pct": 25,
        "features": [
            {
                "id": "f1",
                "name": "Base Shell",
                "kind": "shell_enclosure",
                "operation": "join",
                "enabled": True,
                "size_mm": [80, 60, 28],
                "position_mm": [0, 0, 0],
                "rotation_deg": [0, 0, 0],
                "wall_mm": 2.4,
                "corner_radius_mm": 4.0,
            },
            {
                "id": "f2",
                "name": "M3 Heat-Set Boss",
                "kind": "heat_set_boss",
                "operation": "join",
                "enabled": True,
                "size_mm": [7.4, 7.4, 6.0],
                "position_mm": [16, 16, 2.4],
                "rotation_deg": [0, 0, 0],
                "insert_size": "M3",
            },
            {
                "id": "f3",
                "name": "USB Port Cutout",
                "kind": "rounded_box",
                "operation": "cut",
                "enabled": True,
                "size_mm": [14, 10, 8],
                "position_mm": [0, 29, 6],
                "rotation_deg": [0, 0, 0],
            },
            {
                "id": "f4",
                "name": "Vent Grille Cut",
                "kind": "vent_grille_array",
                "operation": "cut",
                "enabled": True,
                "size_mm": [26, 10, 10],
                "position_mm": [0, -29, 8],
                "rotation_deg": [0, 0, 0],
                "slot_count": 5,
            },
        ],
    }
    mesh, dfm, errs = evaluate_cad_document(doc, board_id="microbit_v2")
    assert not errs
    assert mesh.is_watertight is True
    assert dfm["is_watertight"] is True
    assert dfm["mass_g"] > 5.0
    assert dfm["estimated_cost_usd"] > 0.0
    assert dfm["status"] in {"pass", "warn"}

    # Export .3MF, .STL, and viewport .GLB
    stl_b, _ = export_cad_mesh(doc, fmt="stl")
    threemf_b, _ = export_cad_mesh(doc, fmt="3mf")
    glb_b, _ = export_cad_mesh(doc, fmt="glb", for_viewport_glb=True)
    assert len(stl_b) > 500
    assert len(threemf_b) > 500
    assert glb_b[:4] == b"glTF"


def test_dfm_warns_on_pla_for_pi5_and_open_frame_abs() -> None:
    """DFM catches PLA thermal HDT risk on Raspberry Pi 5 and ABS warp risk on open-frame printers."""
    feats = build_pro_hardware_case_features("rpi5_16gb", [], material_id="pla_plus")
    _, dfm_pla, _ = evaluate_cad_document(
        {"material_id": "pla_plus", "printer_id": "bambu_x1c", "features": feats},
        board_id="rpi5_16gb",
    )
    assert any("55°C" in w or "HDT" in w for w in dfm_pla["warnings"])

    _, dfm_abs, _ = evaluate_cad_document(
        {"material_id": "abs", "printer_id": "ender_3", "features": feats},
        board_id="rpi5_16gb",
    )
    assert any("enclosed" in w.lower() for w in dfm_abs["warnings"])


def test_import_stl_mesh_and_cad_api_routes(tmp_path, monkeypatch) -> None:
    """Importing an external STL file into the CSG Feature Tree & exporting .3MF/.GLB works end-to-end."""
    import src.microbit.cad_kernel as ck

    monkeypatch.setattr(ck, "CAD_IMPORTS_DIR", tmp_path)
    box_stl = bytes(trimesh.creation.box([20, 20, 12]).export(file_type="stl"))
    meta = save_imported_mesh_file("custom_bracket.stl", box_stl)
    assert meta["mesh_file_id"].startswith("cad_")
    assert meta["triangle_count"] == 12

    client = _client()
    # Materials catalog
    m_res = client.get("/api/microbit/cad/materials")
    assert m_res.status_code == 200
    assert len(m_res.json()["materials"]) == len(PRINT_MATERIALS)
    assert len(m_res.json()["printers"]) == len(PRINTER_PROFILES)

    # Create project -> Build Pro Case -> Import STL -> Preview GLB -> Export 3MF
    pid = client.post("/api/microbit/projects", json={"name": "Pro CAD", "board_id": "microbit_v2"}).json()["project"]["id"]
    pro_res = client.post(f"/api/microbit/projects/{pid}/cad/pro-case")
    assert pro_res.status_code == 200
    assert len(pro_res.json()["project"]["cad_document"]["features"]) >= 5

    imp_res = client.post(
        f"/api/microbit/projects/{pid}/cad/import-mesh",
        files={"file": ("bracket.stl", box_stl, "application/octet-stream")},
        data={"operation": "join"},
    )
    assert imp_res.status_code == 200
    assert imp_res.json()["feature"]["kind"] == "imported_mesh"

    glb_res = client.get(f"/api/microbit/projects/{pid}/cad/preview.glb")
    assert glb_res.status_code == 200
    assert glb_res.content[:4] == b"glTF"

    exp_res = client.post(f"/api/microbit/projects/{pid}/cad/export/3mf")
    assert exp_res.status_code == 200
    assert len(exp_res.content) > 500

    # Split-Lid + Print Plate + Overhang Heatmap preview & Photo->3D CAD feature
    doc = client.get("/api/microbit/projects").json()["projects"][0]["cad_document"]
    doc["split_lid_enabled"] = True
    doc["split_z_mm"] = 18.0
    client.patch(f"/api/microbit/projects/{pid}", json={"cad_document": doc})

    plate_glb = client.get(f"/api/microbit/projects/{pid}/cad/preview.glb?plate=true&overhang=true")
    assert plate_glb.status_code == 200
    assert plate_glb.content[:4] == b"glTF"

    import base64
    import cv2
    import numpy as np

    img = np.full((32, 32), 200, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    photo_res = client.post(
        f"/api/microbit/projects/{pid}/cad/photo-feature",
        json={"name": "Emboss Crest", "image_b64": f"data:image/png;base64,{b64}", "operation": "join", "width_mm": 28, "length_mm": 28, "height_mm": 4},
    )
    assert photo_res.status_code == 200
    assert photo_res.json()["feature"]["kind"] == "photo_relief"
