"""3D-Printing Engineering Materials, Printer Profiles, Heat-Set Inserts & DFM Analyzer."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np
import trimesh

PRINT_MATERIALS: Dict[str, Dict[str, Any]] = {
    "pla_plus": {
        "id": "pla_plus",
        "name": "PLA+ Matte Engineering",
        "process": "FDM",
        "density_g_cm3": 1.24,
        "shrinkage_pct": 0.20,
        "hdt_c": 55,
        "min_wall_mm": 0.8,
        "max_overhang_deg": 55,
        "snap_tolerance_mm": 0.25,
        "nozzle_temp_c": 210,
        "bed_temp_c": 60,
        "cost_usd_per_kg": 22.0,
        "color_hex": "#38bdf8",
        "roughness": 0.42,
        "metalness": 0.04,
        "clearcoat": 0.15,
        "transmission": 0.0,
        "notes": "Easy to print, crisp dimensional accuracy, low warp. Avoid enclosed high-heat SBCs (>50°C).",
    },
    "petg": {
        "id": "petg",
        "name": "PETG Translucent / Tough",
        "process": "FDM",
        "density_g_cm3": 1.27,
        "shrinkage_pct": 0.35,
        "hdt_c": 70,
        "min_wall_mm": 1.0,
        "max_overhang_deg": 48,
        "snap_tolerance_mm": 0.30,
        "nozzle_temp_c": 240,
        "bed_temp_c": 80,
        "cost_usd_per_kg": 26.0,
        "color_hex": "#0ea5e9",
        "roughness": 0.18,
        "metalness": 0.02,
        "clearcoat": 0.85,
        "transmission": 0.35,
        "notes": "Ideal for robot brackets, snap-fit enclosures, and light-diffusing sensor covers.",
    },
    "abs": {
        "id": "abs",
        "name": "ABS Functional Enclosure",
        "process": "FDM",
        "density_g_cm3": 1.05,
        "shrinkage_pct": 0.65,
        "hdt_c": 92,
        "min_wall_mm": 1.2,
        "max_overhang_deg": 42,
        "snap_tolerance_mm": 0.35,
        "nozzle_temp_c": 250,
        "bed_temp_c": 100,
        "cost_usd_per_kg": 28.0,
        "color_hex": "#64748b",
        "roughness": 0.36,
        "metalness": 0.05,
        "clearcoat": 0.35,
        "transmission": 0.0,
        "notes": "High heat resistance for Raspberry Pi 5 cases. Enable shrinkage compensation (0.65%) & enclosed printer.",
    },
    "asa": {
        "id": "asa",
        "name": "ASA UV-Resistant Outdoor",
        "process": "FDM",
        "density_g_cm3": 1.07,
        "shrinkage_pct": 0.55,
        "hdt_c": 96,
        "min_wall_mm": 1.2,
        "max_overhang_deg": 42,
        "snap_tolerance_mm": 0.35,
        "nozzle_temp_c": 255,
        "bed_temp_c": 105,
        "cost_usd_per_kg": 34.0,
        "color_hex": "#e05a10",
        "roughness": 0.44,
        "metalness": 0.04,
        "clearcoat": 0.18,
        "transmission": 0.0,
        "notes": "UV-stable, weatherproof housings for outdoor LiDAR/sensor rigs and field robots.",
    },
    "tpu_95a": {
        "id": "tpu_95a",
        "name": "TPU 95A Flexible Bumper",
        "process": "FDM",
        "density_g_cm3": 1.21,
        "shrinkage_pct": 0.60,
        "hdt_c": 68,
        "min_wall_mm": 1.5,
        "max_overhang_deg": 35,
        "snap_tolerance_mm": 0.40,
        "nozzle_temp_c": 225,
        "bed_temp_c": 50,
        "cost_usd_per_kg": 38.0,
        "color_hex": "#10b981",
        "roughness": 0.68,
        "metalness": 0.0,
        "clearcoat": 0.1,
        "transmission": 0.0,
        "notes": "Shock-absorbing robot bumpers, speaker gaskets, and vibration-damping mounts.",
    },
    "pa_cf": {
        "id": "pa_cf",
        "name": "PA-CF (Nylon Carbon Fiber)",
        "process": "FDM",
        "density_g_cm3": 1.20,
        "shrinkage_pct": 0.40,
        "hdt_c": 160,
        "min_wall_mm": 1.0,
        "max_overhang_deg": 52,
        "snap_tolerance_mm": 0.30,
        "nozzle_temp_c": 285,
        "bed_temp_c": 95,
        "cost_usd_per_kg": 78.0,
        "color_hex": "#1e293b",
        "roughness": 0.62,
        "metalness": 0.22,
        "clearcoat": 0.08,
        "transmission": 0.0,
        "notes": "Aerospace-grade stiffness & 160°C HDT for structural robot decks and Pi 5 industrial enclosures.",
    },
    "sla_tough": {
        "id": "sla_tough",
        "name": "SLA Tough Engineering Resin",
        "process": "SLA",
        "density_g_cm3": 1.18,
        "shrinkage_pct": 0.15,
        "hdt_c": 80,
        "min_wall_mm": 0.6,
        "max_overhang_deg": 45,
        "snap_tolerance_mm": 0.15,
        "nozzle_temp_c": 0,
        "bed_temp_c": 0,
        "cost_usd_per_kg": 55.0,
        "color_hex": "#8b5cf6",
        "roughness": 0.16,
        "metalness": 0.04,
        "clearcoat": 0.9,
        "transmission": 0.15,
        "notes": "Ultra-fine 0.05 mm layer detail for precision micro:bit light pipes and tight snap fits.",
    },
}

PRINTER_PROFILES: Dict[str, Dict[str, Any]] = {
    "snapmaker_u1": {
        "id": "snapmaker_u1",
        "name": "Snapmaker U1 (4-Toolhead CoreXY · Klipper/Moonraker)",
        "bed_mm": [270, 270, 270],
        "enclosed": True,
        "toolheads": 4,
        "firmware": "klipper_moonraker",
    },
    "bambu_x1c": {"id": "bambu_x1c", "name": "Bambu Lab X1C / P1S", "bed_mm": [256, 256, 256], "enclosed": True},
    "bambu_a1_mini": {"id": "bambu_a1_mini", "name": "Bambu Lab A1 Mini", "bed_mm": [180, 180, 180], "enclosed": False},
    "prusa_mk4": {"id": "prusa_mk4", "name": "Prusa MK4S", "bed_mm": [250, 210, 220], "enclosed": False},
    "ender_3": {"id": "ender_3", "name": "Creality Ender-3 V3", "bed_mm": [220, 220, 250], "enclosed": False},
    "formlabs_sla": {"id": "formlabs_sla", "name": "Formlabs Form 4 (SLA)", "bed_mm": [200, 125, 210], "enclosed": True},
}

HEAT_SET_INSERTS: Dict[str, Dict[str, float]] = {
    "M2": {"hole_d_mm": 3.2, "boss_od_mm": 6.2, "depth_mm": 4.5},
    "M2.5": {"hole_d_mm": 3.6, "boss_od_mm": 6.8, "depth_mm": 5.0},
    "M3": {"hole_d_mm": 4.0, "boss_od_mm": 7.4, "depth_mm": 6.0},
}


def get_material(material_id: Optional[str]) -> Dict[str, Any]:
    """Fetch a 3D-printing material profile with safe fallback to PLA+."""
    return PRINT_MATERIALS.get(str(material_id or "petg")) or PRINT_MATERIALS["petg"]


def get_printer(printer_id: Optional[str]) -> Dict[str, Any]:
    """Fetch a 3D-printer build-volume profile with safe fallback to Bambu X1C."""
    return PRINTER_PROFILES.get(str(printer_id or "bambu_x1c")) or PRINTER_PROFILES["bambu_x1c"]


def analyze_mesh_dfm(
    mesh: trimesh.Trimesh,
    *,
    material_id: str = "petg",
    printer_id: str = "bambu_x1c",
    board_id: str = "microbit_v2",
    wall_mm: float = 2.4,
    nozzle_mm: float = 0.4,
    infill_pct: int = 25,
) -> Dict[str, Any]:
    """Run automated Design-for-Manufacturing (DFM) checks on an evaluated CSG solid mesh.

    Checks watertight manifold integrity, printer build-volume fit, overhang percentage
    against the selected material's overhang limit, minimum wall thickness vs nozzle,
    thermal HDT compatibility with the active controller board, and mass/cost/time.
    """
    mat = get_material(material_id)
    printer = get_printer(printer_id)
    bounds = mesh.bounds
    extents = [round(float(bounds[1][i] - bounds[0][i]), 1) for i in range(3)]

    vol_mm3 = abs(float(mesh.volume)) if mesh.is_volume else float(mesh.bounding_box.volume * 0.25)
    vol_cm3 = round(vol_mm3 / 1000.0, 2)
    eff_density = float(mat["density_g_cm3"]) * (0.45 + 0.55 * max(0.1, min(1.0, infill_pct / 100.0)))
    mass_g = round(max(1.0, vol_cm3 * eff_density), 1)
    cost_usd = round((mass_g / 1000.0) * float(mat["cost_usd_per_kg"]), 2)
    # Approximate print time scaled by nozzle diameter
    speed_factor = (0.4 / max(0.2, float(nozzle_mm))) ** 1.4
    print_min = int(max(10, round(mass_g * 2.4 * speed_factor)))

    # Overhang analysis via face normals (Z-up in STL/CAD space)
    overhang_pct = 0.0
    try:
        normals = mesh.face_normals
        areas = mesh.area_faces
        total_area = float(np.sum(areas)) or 1.0
        max_ang_rad = math.radians(float(mat["max_overhang_deg"]))
        # Downward-facing faces steeper than max_overhang_deg (excluding flat bottom Z=min_z)
        face_z = mesh.triangles_center[:, 2]
        min_z = float(bounds[0][2])
        thresh_nz = -math.cos(max_ang_rad)
        mask = (normals[:, 2] < thresh_nz) & (face_z > min_z + 0.4)
        overhang_pct = round(100.0 * float(np.sum(areas[mask])) / total_area, 1)
    except Exception:
        overhang_pct = 0.0

    warnings: List[str] = []
    errors: List[str] = []

    if not mesh.is_watertight:
        warnings.append("Mesh is not strictly watertight — run Auto-Repair or check imported STL.")

    bed = printer["bed_mm"]
    if extents[0] > bed[0] or extents[1] > bed[1] or extents[2] > bed[2]:
        errors.append(
            f"Exceeds {printer['name']} build volume ({bed[0]}×{bed[1]}×{bed[2]} mm): part is {extents[0]}×{extents[1]}×{extents[2]} mm."
        )

    min_wall = max(float(mat["min_wall_mm"]), float(nozzle_mm) * 2.0)
    if wall_mm < min_wall:
        warnings.append(
            f"Wall thickness ({wall_mm} mm) is below recommended minimum ({min_wall:.1f} mm) for {mat['name']} with {nozzle_mm} mm nozzle."
        )

    if board_id in {"rpi5_16gb", "puppypi_pro"} and int(mat["hdt_c"]) < 65:
        warnings.append(
            f"{mat['name']} softens at {mat['hdt_c']}°C HDT — Raspberry Pi 5 SoC can reach 70°C+. Switch to PETG, ABS, ASA, or PA-CF."
        )

    if mat["id"] in {"abs", "asa", "pa_cf"} and not printer["enclosed"]:
        warnings.append(
            f"{mat['name']} requires an enclosed chamber to prevent warping ({printer['name']} is open-frame)."
        )

    if overhang_pct > 12.0:
        warnings.append(
            f"{overhang_pct}% of surface exceeds {mat['max_overhang_deg']}° overhang limit — enable tree supports in slicer."
        )

    status = "fail" if errors else ("warn" if warnings else "pass")
    return {
        "status": status,
        "material": mat,
        "printer": printer,
        "is_watertight": bool(mesh.is_watertight),
        "triangle_count": int(len(mesh.faces)),
        "vertex_count": int(len(mesh.vertices)),
        "bounding_box_mm": extents,
        "volume_cm3": vol_cm3,
        "mass_g": mass_g,
        "estimated_cost_usd": cost_usd,
        "estimated_print_min": print_min,
        "overhang_pct": overhang_pct,
        "needs_supports": overhang_pct > 12.0,
        "shrinkage_scale": round(1.0 + float(mat["shrinkage_pct"]) / 100.0, 5),
        "errors": errors,
        "warnings": warnings,
    }
