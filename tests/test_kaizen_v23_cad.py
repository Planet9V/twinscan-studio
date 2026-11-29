"""Unit tests for Kaizen v2.3 CAD Backend upgrades.

Covers:
- Stepped tongue-and-groove mating registration lip & countersunk M3 lid screw holes
- Separate print-ready Base & flat-flipped Lid STL export (`export_split_lid_parts`)
- Parametric BREP ISO-10303-21 `.step` export (`export_cad_step_bytes`) + graceful degradation
- `linked_attachment_id` preservation & auto-tagging on sensor/port cutouts
- 4 Power & Battery catalog modules in `MICROBIT_ACCESSORIES`
"""

from __future__ import annotations

import builtins
import io
import sys
from typing import Any, Dict

import manifold3d as m3d
import pytest
import trimesh

from src.microbit.cad_kernel import (
    _split_manifold_into_base_and_lid,
    _split_manifold_parts,
    build_pro_hardware_case_features,
    export_cad_mesh,
    export_cad_step_bytes,
    export_split_lid_parts,
    sanitize_cad_document,
)
from src.microbit.catalog import ACCESSORY_BY_ID, MICROBIT_ACCESSORIES


def _sample_closed_case_doc(material_id: str = "petg") -> Dict[str, Any]:
    """Return a closed-top CAD document with heat-set bosses for split-lid & STEP testing."""
    return {
        "material_id": material_id,
        "printer_id": "bambu_x1c",
        "nozzle_mm": 0.4,
        "infill_pct": 25,
        "split_lid_enabled": True,
        "split_z_mm": 18.0,
        "lid_explode_mm": 0.0,
        "features": [
            {
                "id": "f_shell",
                "name": "Base Shell Enclosure",
                "kind": "shell_enclosure",
                "operation": "join",
                "enabled": True,
                "size_mm": [80.0, 60.0, 26.0],
                "position_mm": [0.0, 0.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "wall_mm": 2.4,
                "corner_radius_mm": 4.0,
            },
            {
                "id": "f_roof",
                "name": "Closed Top Roof",
                "kind": "rounded_box",
                "operation": "join",
                "enabled": True,
                "size_mm": [80.0, 60.0, 3.0],
                "position_mm": [0.0, 0.0, 23.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "corner_radius_mm": 4.0,
            },
            {
                "id": "f_boss_1",
                "name": "M3 Boss Left",
                "kind": "heat_set_boss",
                "operation": "join",
                "enabled": True,
                "size_mm": [7.4, 7.4, 6.0],
                "position_mm": [-16.0, 16.5, 2.4],
                "rotation_deg": [0.0, 0.0, 0.0],
                "insert_size": "M3",
            },
            {
                "id": "f_boss_2",
                "name": "M3 Boss Right",
                "kind": "heat_set_boss",
                "operation": "join",
                "enabled": True,
                "size_mm": [7.4, 7.4, 6.0],
                "position_mm": [16.0, 16.5, 2.4],
                "rotation_deg": [0.0, 0.0, 0.0],
                "insert_size": "M3",
            },
            {
                "id": "f_usb",
                "name": "USB Port Cutout",
                "kind": "rounded_box",
                "operation": "cut",
                "enabled": True,
                "size_mm": [14.0, 8.0, 8.0],
                "position_mm": [0.0, 29.0, 6.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "corner_radius_mm": 1.5,
            },
        ],
    }


def test_split_manifold_stepped_mating_lip_and_countersunk_m3_lid_holes() -> None:
    """Split-lid creates a 1.6mm stepped registration lip with zero overlap and drills M3 countersunk lid holes."""
    # Closed solid box 80x60x26 centered at XY=0, Z in [0, 26]
    solid = m3d.Manifold.cube([80.0, 60.0, 26.0], center=True).translate([0.0, 0.0, 13.0])

    # 1. Without boss holes: check stepped 1.6mm lip and zero interference between base and lid
    base, lid_no_holes = _split_manifold_parts(
        solid,
        split_z_mm=18.0,
        wall_mm=2.4,
        corner_radius_mm=4.0,
        snap_tolerance_mm=0.30,
        boss_positions_xy=(),
    )
    assert not base.is_empty()
    assert not lid_no_holes.is_empty()

    # Base rises 1.6 mm above split_z_mm due to the stepped registration tongue
    base_bbox = base.bounding_box()
    assert base_bbox[5] == pytest.approx(19.6, abs=0.05)

    # Base and lid must have zero solid overlap (material snap_tolerance_mm clearance)
    overlap = base ^ lid_no_holes
    assert overlap.is_empty() or overlap.volume() < 1e-3

    # 2. With boss_positions_xy: lid gets aligned 3.4mm bore + 6.2mm countersunk M3 holes
    boss_xy = [(-16.0, 16.5), (16.0, 16.5)]
    _, lid_with_holes = _split_manifold_parts(
        solid,
        split_z_mm=18.0,
        wall_mm=2.4,
        corner_radius_mm=4.0,
        snap_tolerance_mm=0.30,
        boss_positions_xy=boss_xy,
    )
    assert not lid_with_holes.is_empty()
    # Two M3 through-holes (r=1.7, h=8) + countersinks remove > 140 mm^3 of material
    removed_vol = lid_no_holes.volume() - lid_with_holes.volume()
    assert removed_vol > 140.0

    # Verify _split_manifold_into_base_and_lid accepts boss_positions_xy directly
    combined = _split_manifold_into_base_and_lid(
        solid,
        split_z_mm=18.0,
        print_plate_mode=True,
        wall_mm=2.4,
        snap_tolerance_mm=0.30,
        boss_positions_xy=boss_xy,
    )
    assert not combined.is_empty()

    # Verify export_cad_mesh passes boss XY coords and exports watertight STL
    stl_bytes, _ = export_cad_mesh(_sample_closed_case_doc(), fmt="stl", print_plate_mode=True)
    assert len(stl_bytes) > 500


def test_export_split_lid_parts_returns_watertight_base_and_flat_lid_stl() -> None:
    """export_split_lid_parts returns separate base_stl and flat-flipped lid_stl meshes."""
    doc = _sample_closed_case_doc(material_id="petg")
    parts = export_split_lid_parts(doc, board_id="microbit_v2")

    assert set(parts.keys()) == {"base_stl", "lid_stl"}
    assert len(parts["base_stl"]) > 500
    assert len(parts["lid_stl"]) > 500

    base_mesh = trimesh.load(io.BytesIO(parts["base_stl"]), file_type="stl")
    lid_mesh = trimesh.load(io.BytesIO(parts["lid_stl"]), file_type="stl")

    assert base_mesh.is_watertight
    assert lid_mesh.is_watertight
    # Base rests on Z=0 and includes the 1.6mm lip above split_z=18.0
    assert base_mesh.bounds[0][2] == pytest.approx(0.0, abs=0.1)
    assert base_mesh.bounds[1][2] == pytest.approx(19.6, abs=0.15)
    # Lid is flipped flat onto the build plate (Z_min == 0)
    assert lid_mesh.bounds[0][2] == pytest.approx(0.0, abs=0.1)
    assert lid_mesh.bounds[1][2] == pytest.approx(8.0, abs=0.2)


def test_export_cad_step_bytes_iso_10303_21_and_missing_dep_fallback(monkeypatch) -> None:
    """export_cad_step_bytes emits valid ISO-10303-21 STEP bytes and degrades cleanly if build123d is absent."""
    doc = _sample_closed_case_doc()
    step_bytes = export_cad_step_bytes(doc, board_id="microbit_v2")

    assert isinstance(step_bytes, bytes)
    assert len(step_bytes) > 1000
    assert step_bytes.startswith(b"ISO-10303-21;")
    assert b"END-ISO-10303-21;" in step_bytes

    # Simulate missing build123d to confirm graceful ImportError -> RuntimeError handling
    real_import = builtins.__import__

    def _blocked_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "build123d" or name.startswith("build123d."):
            raise ImportError("simulated missing build123d")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "build123d", raising=False)
    monkeypatch.setattr(builtins, "__import__", _blocked_import)
    with pytest.raises(RuntimeError, match="build123d"):
        export_cad_step_bytes(doc, board_id="microbit_v2")


def test_linked_attachment_id_preserved_and_assigned_on_sensor_cutouts() -> None:
    """linked_attachment_id is preserved by sanitize_cad_document and set on auto-generated cutouts."""
    attachments = [
        {"id": "att_ultra_1", "accessory_id": "hiwonder_ultrasonic_v56", "position_mm": [5.0, -34.0, 0.0]},
        {"id": "att_aht_2", "accessory_id": "hiwonder_temp_hum_v11", "position_mm": [-12.0, -34.0, 0.0]},
    ]
    feats = build_pro_hardware_case_features("microbit_v2", attachments, material_id="petg")

    ultra_cuts = [f for f in feats if "Ultrasonic" in f["name"]]
    aht_cuts = [f for f in feats if "AHT10" in f["name"]]
    assert len(ultra_cuts) == 2
    assert all(f.get("linked_attachment_id") == "att_ultra_1" for f in ultra_cuts)
    assert len(aht_cuts) == 1
    assert aht_cuts[0].get("linked_attachment_id") == "att_aht_2"

    # Sanitize round-trip preserves linked_attachment_id and defaults missing ones to None
    sanitized = sanitize_cad_document({"features": feats})
    san_by_id = {f["id"]: f for f in sanitized["features"]}
    for f in ultra_cuts:
        assert san_by_id[f["id"]]["linked_attachment_id"] == "att_ultra_1"
    assert san_by_id[aht_cuts[0]["id"]]["linked_attachment_id"] == "att_aht_2"
    base_shell = next(f for f in sanitized["features"] if f["kind"] == "shell_enclosure")
    assert base_shell["linked_attachment_id"] is None


def test_four_power_battery_catalog_modules() -> None:
    """All 4 power/battery catalog parts exist with exact dimensions, mass, capacity, and voltage specs."""
    expected = {
        "lipo_2s_1000": ([55.0, 30.0, 14.0], 48.0, 1000, 7.4),
        "battery_18650_holder": ([77.0, 21.0, 20.0], 58.0, 2600, 5.0),
        "aaa_2x_pack": ([63.0, 26.0, 15.0], 34.0, 1000, 3.0),
        "usbc_pd_5v_breakout": ([22.0, 14.0, 5.0], 4.0, 0, 5.0),
    }

    catalog_ids = {a["id"] for a in MICROBIT_ACCESSORIES}
    for part_id, (dims, mass_g, mah, volt) in expected.items():
        assert part_id in catalog_ids
        spec = ACCESSORY_BY_ID[part_id]
        assert spec["category"] == "power"
        assert spec["svg_icon_kind"] == "power"
        assert spec["dimensions_mm"] == dims
        assert spec["mass_g"] == pytest.approx(mass_g)
        assert spec["battery_mah"] == mah
        assert spec["battery_v"] == pytest.approx(volt)
        assert spec["voltage_min_v"] > 0.0
        assert spec["voltage_max_v"] >= spec["voltage_min_v"]
