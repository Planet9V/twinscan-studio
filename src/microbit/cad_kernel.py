"""Professional CSG Boolean CAD Kernel powered by manifold3d + trimesh.

Evaluates a chronological Fusion 360 / Onshape-style Parametric Feature Tree
with guaranteed-watertight solid boolean operations (``join``, ``cut``,
``intersect``), supports imported ``.STL`` / ``.OBJ`` / ``.GLB`` meshes,
M2/M2.5/M3 brass heat-set insert bosses, ventilation grille arrays,
auto hardware cutouts, and exports ``.GLB`` (live viewport), ``.3MF``,
and binary ``.STL`` (with optional material shrinkage compensation).
"""

from __future__ import annotations

import io
import json
import math
import os
import sys
import tempfile
import uuid
import zipfile
from xml.sax.saxutils import escape as xml_escape
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import manifold3d as m3d
import numpy as np
import trimesh

from src.microbit.catalog import ACCESSORY_BY_ID, BOARD_PROFILES, XIAO_BOARD_IDS
from src.microbit.enclosure_cad import compute_layout_envelope, _heightmap_b64_to_trimesh
from src.microbit.print_materials import HEAT_SET_INSERTS, analyze_mesh_dfm, get_material

CAD_IMPORTS_DIR = Path(os.environ.get("CAD_IMPORTS_DIR", "data/uploads/cad_imports"))
MAX_IMPORT_BYTES = 25 * 1024 * 1024
MAX_IMPORT_TRIANGLES = 250_000
MAX_FEATURES = 48

_CAD_FILE_STORE: Any = None


def attach_cad_file_store(store: Any) -> None:
    """Attach a persistent CAD mesh store (PostgreSQL/InMemory) for container restart survival."""
    global _CAD_FILE_STORE
    _CAD_FILE_STORE = store


def get_cad_file_store() -> Any:
    """Return the currently attached persistent CAD mesh store, if any."""
    return _CAD_FILE_STORE

VALID_OPERATIONS = frozenset({"join", "cut", "intersect"})
VALID_FEATURE_KINDS = frozenset(
    {
        "shell_enclosure",
        "box",
        "rounded_box",
        "cylinder",
        "cone",
        "sphere",
        "torus",
        "l_bracket",
        "vent_grille_array",
        "heat_set_boss",
        "imported_mesh",
        "photo_relief",
    }
)


def default_cad_document() -> Dict[str, Any]:
    """Return default engineering CAD document state for a project."""
    return {
        "material_id": "petg",
        "printer_id": "bambu_x1c",
        "nozzle_mm": 0.4,
        "infill_pct": 25,
        "apply_shrinkage": False,
        "split_lid_enabled": False,
        "split_z_mm": 22.0,
        "lid_explode_mm": 0.0,
        "features": [],
    }


def sanitize_cad_document(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate and clamp a project's CAD Feature Tree document."""
    doc = default_cad_document()
    if not isinstance(raw, dict):
        return doc
    if isinstance(raw.get("material_id"), str):
        doc["material_id"] = raw["material_id"]
    if isinstance(raw.get("printer_id"), str):
        doc["printer_id"] = raw["printer_id"]
    if isinstance(raw.get("name"), str) and raw["name"].strip():
        doc["name"] = raw["name"].strip()[:96]
    if isinstance(raw.get("toolhead_map"), dict) and raw["toolhead_map"]:
        doc["toolhead_map"] = {str(k)[:16]: str(v)[:120] for k, v in raw["toolhead_map"].items()}
    doc["nozzle_mm"] = round(max(0.2, min(1.2, float(raw.get("nozzle_mm", 0.4)))), 2)
    doc["infill_pct"] = int(max(10, min(100, int(raw.get("infill_pct", 25)))))
    doc["apply_shrinkage"] = bool(raw.get("apply_shrinkage", False))
    doc["split_lid_enabled"] = bool(raw.get("split_lid_enabled", False))
    doc["split_z_mm"] = round(max(4.0, min(200.0, float(raw.get("split_z_mm", 22.0)))), 1)
    doc["lid_explode_mm"] = round(max(0.0, min(80.0, float(raw.get("lid_explode_mm", 0.0)))), 1)

    clean_feats: List[Dict[str, Any]] = []
    for item in (raw.get("features") or [])[:MAX_FEATURES]:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "box").strip().lower()
        if kind not in VALID_FEATURE_KINDS:
            kind = "box"
        op = str(item.get("operation") or "join").strip().lower()
        if op not in VALID_OPERATIONS:
            op = "join"
        sz = item.get("size_mm") or [30.0, 30.0, 15.0]
        pos = item.get("position_mm") or [0.0, 0.0, 0.0]
        rot = item.get("rotation_deg") or [0.0, 0.0, 0.0]
        linked_att_raw = item.get("linked_attachment_id")
        linked_attachment_id = str(linked_att_raw).strip() if linked_att_raw else None
        clean_feats.append(
            {
                "id": str(item.get("id") or f"ft_{uuid.uuid4().hex[:6]}"),
                "name": str(item.get("name") or kind.replace("_", " ").title())[:64],
                "kind": kind,
                "operation": op,
                "enabled": bool(item.get("enabled", True)),
                "size_mm": [
                    round(max(1.0, min(350.0, float(sz[0]))), 2),
                    round(max(1.0, min(350.0, float(sz[1]))), 2),
                    round(max(1.0, min(250.0, float(sz[2]))), 2),
                ],
                "position_mm": [
                    round(float(pos[0]), 2),
                    round(float(pos[1]), 2),
                    round(float(pos[2]), 2),
                ],
                "rotation_deg": [
                    round(float(rot[0]), 1),
                    round(float(rot[1]), 1),
                    round(float(rot[2]), 1),
                ],
                "wall_mm": round(max(1.0, min(8.0, float(item.get("wall_mm", 2.4)))), 2),
                "corner_radius_mm": round(max(0.0, min(20.0, float(item.get("corner_radius_mm", 3.0)))), 2),
                "insert_size": str(item.get("insert_size") or "M3"),
                "slot_count": int(max(2, min(16, int(item.get("slot_count", 5))))),
                "mesh_file_id": item.get("mesh_file_id"),
                "mesh_filename": item.get("mesh_filename"),
                "scale": round(max(0.05, min(20.0, float(item.get("scale", 1.0)))), 3),
                "heightmap_b64": item.get("heightmap_b64"),
                "linked_attachment_id": linked_attachment_id,
            }
        )
    doc["features"] = clean_feats
    return doc


def _trimesh_to_manifold(mesh: trimesh.Trimesh) -> m3d.Manifold:
    """Convert a Trimesh into a guaranteed-watertight manifold3d.Manifold with auto-repair."""
    t = mesh.copy()
    if not t.is_watertight:
        try:
            t.merge_vertices()
            trimesh.repair.fix_normals(t)
            trimesh.repair.fill_holes(t)
        except Exception:
            pass
    verts = np.ascontiguousarray(t.vertices, dtype=np.float32)
    faces = np.ascontiguousarray(t.faces, dtype=np.uint32)
    mf = m3d.Manifold(m3d.Mesh(vert_properties=verts, tri_verts=faces))
    if mf.is_empty():
        # Convex hull fallback for severely broken imported STLs (Objection S1)
        hull = t.convex_hull
        mf = m3d.Manifold(
            m3d.Mesh(
                vert_properties=np.ascontiguousarray(hull.vertices, dtype=np.float32),
                tri_verts=np.ascontiguousarray(hull.faces, dtype=np.uint32),
            )
        )
    return mf


def _manifold_to_trimesh(mf: m3d.Manifold) -> trimesh.Trimesh:
    """Convert a manifold3d.Manifold back into a Trimesh."""
    m_mesh = mf.to_mesh()
    verts = np.asarray(m_mesh.vert_properties)[:, :3]
    faces = np.asarray(m_mesh.tri_verts)
    tm = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    if not tm.is_watertight:
        raw = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        if raw.is_watertight:
            return raw
    return tm


def _rounded_box_manifold(w: float, l: float, h: float, r: float) -> m3d.Manifold:
    """Create a smooth vertically-filleted rounded box Manifold centered at XY=0, Z in [0, h]."""
    rad = max(0.0, min(r, min(w, l) * 0.45))
    if rad < 0.25:
        return m3d.Manifold.cube([w, l, h], center=True).translate([0.0, 0.0, h * 0.5])
    # Extrude 2D rounded rectangle polygon
    pts: List[Tuple[float, float]] = []
    segs = 6
    corners = [
        (w * 0.5 - rad, l * 0.5 - rad, 0.0),
        (-w * 0.5 + rad, l * 0.5 - rad, math.pi * 0.5),
        (-w * 0.5 + rad, -l * 0.5 + rad, math.pi),
        (w * 0.5 - rad, -l * 0.5 + rad, math.pi * 1.5),
    ]
    for cx, cy, start_a in corners:
        for i in range(segs + 1):
            a = start_a + (i / segs) * (math.pi * 0.5)
            pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    cs = m3d.CrossSection([np.array(pts, dtype=np.float64)])
    return m3d.Manifold.extrude(cs, h)


def _build_feature_manifold(feat: Dict[str, Any]) -> Tuple[m3d.Manifold, Optional[m3d.Manifold]]:
    """Build primary solid Manifold (and optional secondary bore-cut Manifold for heat-set bosses)."""
    kind = feat["kind"]
    w, l, h = feat["size_mm"]
    px, py, pz = feat["position_mm"]
    rx, ry, rz = feat["rotation_deg"]
    wall = float(feat.get("wall_mm", 2.4))
    rad = float(feat.get("corner_radius_mm", 3.0))
    # Epsilon overshoot for CUT features to prevent coplanar zero-thickness skins (Objection S3)
    eps = 0.4 if feat["operation"] == "cut" else 0.0

    bore_cut: Optional[m3d.Manifold] = None

    if kind == "shell_enclosure":
        outer = _rounded_box_manifold(w, l, h, rad)
        inner_w = max(2.0, w - 2.0 * wall)
        inner_l = max(2.0, l - 2.0 * wall)
        inner_h = max(2.0, h - wall + 0.5)
        inner = _rounded_box_manifold(inner_w, inner_l, inner_h, max(0.0, rad - wall * 0.6))
        inner = inner.translate([0.0, 0.0, wall])
        solid = outer - inner
    elif kind == "rounded_box":
        solid = _rounded_box_manifold(w + eps, l + eps, h + eps, rad)
    elif kind == "cylinder":
        solid = m3d.Manifold.cylinder(h + eps, (w + eps) * 0.5, (w + eps) * 0.5, 36, center=False)
    elif kind == "cone":
        solid = m3d.Manifold.cylinder(h + eps, (w + eps) * 0.5, max(0.2, (l + eps) * 0.15), 36, center=False)
    elif kind == "sphere":
        solid = m3d.Manifold.sphere((w + eps) * 0.5, 32).translate([0.0, 0.0, (w + eps) * 0.5])
    elif kind == "torus":
        major_r = max(2.0, w * 0.35)
        minor_r = max(1.0, h * 0.25)
        tm = trimesh.creation.torus(major_radius=major_r, minor_radius=minor_r, major_sections=32, minor_sections=16)
        solid = _trimesh_to_manifold(tm).translate([0.0, 0.0, minor_r])
    elif kind == "l_bracket":
        leg1 = m3d.Manifold.cube([w, l, wall], center=True).translate([0.0, 0.0, wall * 0.5])
        leg2 = m3d.Manifold.cube([w, wall, h], center=True).translate([0.0, -l * 0.5 + wall * 0.5, h * 0.5])
        solid = leg1 + leg2
    elif kind == "vent_grille_array":
        slots = int(feat.get("slot_count", 5))
        slot_w = max(1.6, (w / max(1, slots)) * 0.52)
        pitch = w / max(1, slots)
        parts = []
        for i in range(slots):
            sx = -w * 0.5 + pitch * (i + 0.5)
            parts.append(
                _rounded_box_manifold(slot_w, l + eps, h + eps, min(slot_w * 0.45, 1.0)).translate([sx, 0.0, 0.0])
            )
        solid = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    elif kind == "heat_set_boss":
        ins = HEAT_SET_INSERTS.get(str(feat.get("insert_size") or "M3"), HEAT_SET_INSERTS["M3"])
        boss_r = max(ins["boss_od_mm"] * 0.5, w * 0.5)
        hole_r = ins["hole_d_mm"] * 0.5
        solid = m3d.Manifold.cylinder(h, boss_r, boss_r, 28, center=False)
        bore_h = min(h + 0.6, ins["depth_mm"] + 1.0)
        bore_cut = m3d.Manifold.cylinder(bore_h, hole_r, hole_r, 24, center=False).translate(
            [0.0, 0.0, max(0.0, h - bore_h + 0.3)]
        )
    elif kind == "imported_mesh" and feat.get("mesh_file_id"):
        solid = load_imported_mesh_manifold(str(feat["mesh_file_id"]), scale=float(feat.get("scale", 1.0)))
    elif kind == "photo_relief" and feat.get("heightmap_b64"):
        tm = _heightmap_b64_to_trimesh(str(feat["heightmap_b64"]), w, l, h)
        solid = _trimesh_to_manifold(tm).translate([0.0, 0.0, h * 0.5])
    else:
        solid = m3d.Manifold.cube([w + eps, l + eps, h + eps], center=True).translate([0.0, 0.0, (h + eps) * 0.5])

    if rx or ry or rz:
        solid = solid.rotate([rx, ry, rz])
        if bore_cut is not None:
            bore_cut = bore_cut.rotate([rx, ry, rz])

    solid = solid.translate([px, py, pz])
    if bore_cut is not None:
        bore_cut = bore_cut.translate([px, py, pz])
    return solid, bore_cut


def save_imported_mesh_file(
    filename: str,
    raw_bytes: bytes,
    *,
    file_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate, repair, and persist an uploaded ``.STL``/``.OBJ``/``.GLB`` CAD mesh on disk and DB store."""
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise ValueError(f"Uploaded mesh exceeds 25 MB limit ({len(raw_bytes) // (1024 * 1024)} MB).")
    ext = Path(filename).suffix.lower() or ".stl"
    if ext not in {".stl", ".obj", ".glb", ".gltf", ".ply"}:
        raise ValueError(f"Unsupported mesh format '{ext}'. Expected .stl, .obj, .glb, or .ply.")

    loaded = trimesh.load(trimesh.util.wrap_as_stream(raw_bytes), file_type=ext.lstrip("."))
    if isinstance(loaded, trimesh.Scene):
        geoms = [g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)]
        if not geoms:
            raise ValueError("Uploaded scene contains no triangle meshes.")
        mesh = trimesh.util.concatenate(geoms)
    elif isinstance(loaded, trimesh.Trimesh):
        mesh = loaded
    else:
        raise ValueError("Unable to parse uploaded 3D file as a triangle mesh.")

    if len(mesh.faces) > MAX_IMPORT_TRIANGLES:
        raise ValueError(f"Mesh has {len(mesh.faces):,} triangles (limit: {MAX_IMPORT_TRIANGLES:,}).")

    # Center XY and rest bottom on Z=0 for predictable CAD placement
    bounds = mesh.bounds
    cx = float((bounds[0][0] + bounds[1][0]) * 0.5)
    cy = float((bounds[0][1] + bounds[1][1]) * 0.5)
    min_z = float(bounds[0][2])
    mesh.apply_translation([-cx, -cy, -min_z])

    CAD_IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
    clean_id = (
        "".join(c for c in str(file_id) if c.isalnum() or c in "_-")
        if file_id
        else f"cad_{uuid.uuid4().hex[:10]}"
    ) or f"cad_{uuid.uuid4().hex[:10]}"
    clean_name = Path(filename).name[:64]
    out_path = CAD_IMPORTS_DIR / f"{clean_id}.stl"
    mesh.export(out_path)
    if _CAD_FILE_STORE is not None:
        try:
            _CAD_FILE_STORE.save_file(clean_id, clean_name, out_path.read_bytes())
        except Exception as exc:
            sys.stderr.write(f"[cad_kernel.save] Warning persisting {clean_id} to CAD store: {exc}\n")
    extents = [round(float(mesh.bounds[1][i] - mesh.bounds[0][i]), 1) for i in range(3)]
    return {
        "mesh_file_id": clean_id,
        "mesh_filename": clean_name,
        "size_mm": extents,
        "triangle_count": int(len(mesh.faces)),
        "is_watertight": bool(mesh.is_watertight),
    }


def load_imported_mesh_manifold(file_id: str, scale: float = 1.0) -> m3d.Manifold:
    """Load a persisted imported CAD mesh as a watertight Manifold, rehydrating from DB/assets if wiped."""
    safe_id = "".join(c for c in file_id if c.isalnum() or c in "_-")
    path = CAD_IMPORTS_DIR / f"{safe_id}.stl"
    if not path.exists():
        restored: Optional[bytes] = None
        if _CAD_FILE_STORE is not None:
            try:
                restored = _CAD_FILE_STORE.load_file(safe_id)
            except Exception as exc:
                sys.stderr.write(f"[cad_kernel.load] Failed loading {safe_id} from CAD store: {exc}\n")
        if not restored:
            from src.microbit.showcase_pro_duo import resolve_bundled_showcase_stl

            restored = resolve_bundled_showcase_stl(safe_id)
            if restored and _CAD_FILE_STORE is not None:
                try:
                    _CAD_FILE_STORE.save_file(safe_id, f"{safe_id}.stl", restored)
                except Exception as exc:
                    sys.stderr.write(f"[cad_kernel.load] Failed backfilling {safe_id} to CAD store: {exc}\n")
        if restored:
            CAD_IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
            path.write_bytes(restored)
    if not path.exists():
        raise FileNotFoundError(f"Imported mesh '{safe_id}' not found.")
    mesh = trimesh.load(path, force="mesh")
    if scale != 1.0:
        mesh.apply_scale(scale)
    return _trimesh_to_manifold(mesh)


def build_pro_hardware_case_features(
    board_id: str,
    attachments: Sequence[Dict[str, Any]],
    material_id: str = "petg",
    shape_style: str = "box",
) -> List[Dict[str, Any]]:
    """Generate a real multi-step Fusion-style Feature Tree around the placed hardware.

    Creates:
    1. Rounded hollowed enclosure shell (sized to envelope + material wall; ``shape_style='puck'`` adds puck rounding)
    2. M2/M3 Brass Heat-Set Insert standoff bosses (placed clear of MCU & parts)
    3. Real boolean CUT port/sensor openings (USB-C, Ultrasonic twin eyes, AHT10 vent)
    4. Domain-aware cuts & bosses driven by part ``enclosure_hints`` (speaker acoustic grilles,
       FSR ribbon exit slot, UL 4200A captive M2 coin-cell screw boss, luggage-tag cable eyelet,
       power/volume button hole, and Velcro strap slots)
    5. Side cooling ventilation grille array
    """
    mat = get_material(material_id)
    wall = max(2.4, float(mat["min_wall_mm"]) + 1.0)
    is_xiao = board_id in XIAO_BOARD_IDS
    has_lanyard = any(
        "lanyard_eyelet" in (ACCESSORY_BY_ID.get(str(a.get("accessory_id") or "")) or {}).get("enclosure_hints", [])
        or (ACCESSORY_BY_ID.get(str(a.get("accessory_id") or "")) or {}).get("shape_hint") == "cable_loop"
        for a in attachments
    )
    has_coin_cell = any(
        "ul4200a_m2_screw" in (ACCESSORY_BY_ID.get(str(a.get("accessory_id") or "")) or {}).get("enclosure_hints", [])
        or (ACCESSORY_BY_ID.get(str(a.get("accessory_id") or "")) or {}).get("shape_hint") == "coin_cell_holder"
        for a in attachments
    )

    env = compute_layout_envelope(board_id, attachments, (), clearance_mm=5.5 if is_xiao else 4.0)
    w = round(env["size_mm"][0] + 2.0 * wall + (6.0 if is_xiao else 0.0), 1)
    l = round(env["size_mm"][1] + 2.0 * wall + (6.0 if is_xiao else 0.0), 1)
    min_shell_h = max(24.0, 15.0 + 2.0 * wall) if board_id in {"xiao_esp32s3", "xiao_esp32s3_sense"} else (24.0 if is_xiao else 26.0)
    h = round(max(min_shell_h, env["size_mm"][2] + wall + 2.0), 1)
    cx, cy = float(env["center_mm"][0]), float(env["center_mm"][1])
    corner_rad = round(min(w, l) * 0.42, 1) if shape_style == "puck" else 4.0

    features: List[Dict[str, Any]] = [
        {
            "id": f"ft_{uuid.uuid4().hex[:6]}",
            "name": "Puck Shell Enclosure" if shape_style == "puck" else "Base Shell Enclosure",
            "kind": "shell_enclosure",
            "operation": "join",
            "enabled": True,
            "size_mm": [w, l, h],
            "position_mm": [cx, cy, 0.0],
            "rotation_deg": [0.0, 0.0, 0.0],
            "wall_mm": wall,
            "corner_radius_mm": corner_rad,
        },
        {
            "id": f"ft_{uuid.uuid4().hex[:6]}",
            "name": "USB-C / Power Port Cutout",
            "kind": "rounded_box",
            "operation": "cut",
            "enabled": True,
            "size_mm": [11.0 if is_xiao else 14.0, wall + 4.0, 6.5 if is_xiao else 9.0],
            "position_mm": [0.0, cy + l * 0.5 - wall * 0.5, wall + (3.2 if is_xiao else 4.0)],
            "rotation_deg": [0.0, 0.0, 0.0],
            "corner_radius_mm": 1.5,
        },
        {
            "id": f"ft_{uuid.uuid4().hex[:6]}",
            "name": "Acoustic / Cooling Vent Grille",
            "kind": "vent_grille_array",
            "operation": "cut",
            "enabled": True,
            "size_mm": [min(32.0, l * 0.44), wall + 4.0, max(7.0, h * 0.38)],
            "position_mm": [cx + w * 0.5 - wall * 0.5, cy, wall + 5.0],
            "rotation_deg": [0.0, 0.0, 90.0],
            "slot_count": 6,
        },
    ]

    # Collect occupied XY footprints so corner bosses never collide with electronics
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    b_dims = board.get("dimensions_mm") or [51.6, 42.0, 11.7]
    occupied_rects: List[Tuple[float, float, float, float]] = [
        (-float(b_dims[0]) * 0.5 - 2.0, float(b_dims[0]) * 0.5 + 2.0, -float(b_dims[1]) * 0.5 - 2.0, float(b_dims[1]) * 0.5 + 2.0)
    ]
    for att in attachments:
        spec = ACCESSORY_BY_ID.get(str(att.get("accessory_id") or "")) or {}
        dims = spec.get("dimensions_mm") or [24.0, 18.0, 8.0]
        pos = att.get("position_mm") or [0.0, -34.0, 0.0]
        px, py = float(pos[0]), float(pos[1])
        aw, al = float(dims[0]), float(dims[1])
        occupied_rects.append((px - aw * 0.5 - 2.5, px + aw * 0.5 + 2.5, py - al * 0.5 - 2.5, py + al * 0.5 + 2.5))

    def _clear_of_parts(bx: float, by: float, r: float = 3.2) -> bool:
        for min_x, max_x, min_y, max_y in occupied_rects:
            if (bx + r) > min_x and (bx - r) < max_x and (by + r) > min_y and (by - r) < max_y:
                return False
        return True

    if is_xiao:
        inset_x = max(10.0, w * 0.5 - wall - 3.2)
        inset_y = max(10.0, l * 0.5 - wall - 3.2)
        candidate_holes = [
            [cx - inset_x, cy - inset_y],
            [cx + inset_x, cy - inset_y],
            [cx - inset_x, cy + inset_y],
            [cx + inset_x, cy + inset_y],
        ]
        boss_size = [5.4, 5.4, min(h - wall - 1.0, 5.5)]
        boss_insert = "M2"
    else:
        candidate_holes = (board.get("mounting_holes_mm") or [[-16.0, 16.5], [16.0, 16.5]])[:4]
        boss_size = [7.4, 7.4, 6.0]
        boss_insert = "M3"

    for idx, hole in enumerate(candidate_holes):
        hx, hy = round(float(hole[0]), 1), round(float(hole[1]), 1)
        if is_xiao and not _clear_of_parts(hx, hy, r=2.9):
            continue
        label = (
            "UL 4200A M2 Captive Coin-Cell Screw Boss"
            if (has_coin_cell and idx == 0)
            else f"{boss_insert} Heat-Set Boss #{idx + 1}"
        )
        features.append(
            {
                "id": f"ft_{uuid.uuid4().hex[:6]}",
                "name": label,
                "kind": "heat_set_boss",
                "operation": "join",
                "enabled": True,
                "size_mm": list(boss_size),
                "position_mm": [hx, hy, wall],
                "rotation_deg": [0.0, 0.0, 0.0],
                "insert_size": boss_insert,
            }
        )

    added_hints: set[str] = set()
    # Add real sensor & hardware cutouts for attached modules
    for att in attachments:
        acc_id = str(att.get("accessory_id") or "")
        spec = ACCESSORY_BY_ID.get(acc_id) or {}
        att_id = str(att.get("id")).strip() if att.get("id") else None
        pos = att.get("position_mm") or [0.0, -34.0, 0.0]
        px, py = float(pos[0]), float(pos[1])
        hints = set(spec.get("enclosure_hints") or [])
        shape_hint = str(spec.get("shape_hint") or "")
        dims = spec.get("dimensions_mm") or [24.0, 20.0, 10.0]

        if acc_id == "hiwonder_ultrasonic_v56":
            for side, dx in (("Left", -12.8), ("Right", 12.8)):
                features.append(
                    {
                        "id": f"ft_{uuid.uuid4().hex[:6]}",
                        "name": f"Ultrasonic {side} Eye Bore",
                        "kind": "cylinder",
                        "operation": "cut",
                        "enabled": True,
                        "size_mm": [16.6, 16.6, wall + 6.0],
                        "position_mm": [round(px + dx, 1), cy - l * 0.5 + wall * 0.5, wall + 9.0],
                        "rotation_deg": [90.0, 0.0, 0.0],
                        "linked_attachment_id": att_id,
                    }
                )
        elif acc_id == "hiwonder_temp_hum_v11":
            features.append(
                {
                    "id": f"ft_{uuid.uuid4().hex[:6]}",
                    "name": "AHT10 Airflow Vent Cutout",
                    "kind": "vent_grille_array",
                    "operation": "cut",
                    "enabled": True,
                    "size_mm": [20.0, wall + 4.0, 10.0],
                    "position_mm": [round(px, 1), cy - l * 0.5 + wall * 0.5, wall + 6.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "slot_count": 4,
                    "linked_attachment_id": att_id,
                }
            )

        if ("acoustic_grille" in hints or shape_hint == "speaker_round") and f"spk_{acc_id}" not in added_hints:
            added_hints.add(f"spk_{acc_id}")
            spk_d = min(36.0, float(dims[0]) * 0.72)
            wall_y = (cy - l * 0.5 + wall * 0.5) if py <= cy else (cy + l * 0.5 - wall * 0.5)
            features.append(
                {
                    "id": f"ft_{uuid.uuid4().hex[:6]}",
                    "name": f"Speaker Acoustic Grille ({int(float(dims[0]))}mm)",
                    "kind": "vent_grille_array",
                    "operation": "cut",
                    "enabled": True,
                    "size_mm": [round(spk_d, 1), wall + 4.0, max(6.0, min(12.0, h * 0.4))],
                    "position_mm": [round(max(cx - w * 0.3, min(cx + w * 0.3, px)), 1), round(wall_y, 1), round(wall + max(5.0, h * 0.3), 1)],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "slot_count": 5,
                    "linked_attachment_id": att_id,
                }
            )

        if ("ribbon_slot" in hints or shape_hint == "fsr_strip") and "ribbon_slot" not in added_hints:
            added_hints.add("ribbon_slot")
            features.append(
                {
                    "id": f"ft_{uuid.uuid4().hex[:6]}",
                    "name": "FSR Handle Flex-Ribbon Slot",
                    "kind": "rounded_box",
                    "operation": "cut",
                    "enabled": True,
                    "size_mm": [16.0, wall + 4.0, 2.8],
                    "position_mm": [round(max(cx - w * 0.3, min(cx + w * 0.3, px)), 1), cy - l * 0.5 + wall * 0.5, wall + 2.5],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "corner_radius_mm": 0.9,
                    "linked_attachment_id": att_id,
                }
            )

        if "button_hole" in hints and "button_hole" not in added_hints:
            added_hints.add("button_hole")
            features.append(
                {
                    "id": f"ft_{uuid.uuid4().hex[:6]}",
                    "name": "On/Off & Volume Button Port",
                    "kind": "cylinder",
                    "operation": "cut",
                    "enabled": True,
                    "size_mm": [7.2, 7.2, wall + 4.0],
                    "position_mm": [cx - w * 0.5 + wall * 0.5, round(max(cy - l * 0.3, min(cy + l * 0.3, py)), 1), wall + 5.5],
                    "rotation_deg": [0.0, 90.0, 0.0],
                    "linked_attachment_id": att_id,
                }
            )

        if "strap_slot" in hints and "strap_slot" not in added_hints:
            added_hints.add("strap_slot")
            for side_name, sx in (("Left", cx - w * 0.5 + wall * 0.5), ("Right", cx + w * 0.5 - wall * 0.5)):
                features.append(
                    {
                        "id": f"ft_{uuid.uuid4().hex[:6]}",
                        "name": f"Luggage Handle Strap Slot ({side_name})",
                        "kind": "rounded_box",
                        "operation": "cut",
                        "enabled": True,
                        "size_mm": [wall + 4.0, 20.0, 4.2],
                        "position_mm": [round(sx, 1), round(cy, 1), wall + 2.0],
                        "rotation_deg": [0.0, 0.0, 0.0],
                        "corner_radius_mm": 1.2,
                        "linked_attachment_id": att_id,
                    }
                )

    if has_lanyard:
        eye_x = round(cx - w * 0.5 + wall + 4.5, 1)
        eye_y = round(cy + l * 0.5 - wall - 4.5, 1)
        features.append(
            {
                "id": f"ft_{uuid.uuid4().hex[:6]}",
                "name": "Luggage Tag Cable Loop Boss",
                "kind": "cylinder",
                "operation": "join",
                "enabled": True,
                "size_mm": [9.0, 9.0, round(min(h, 10.0), 1)],
                "position_mm": [eye_x, eye_y, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            }
        )
        features.append(
            {
                "id": f"ft_{uuid.uuid4().hex[:6]}",
                "name": "Luggage Tag Cable Loop Eyelet",
                "kind": "cylinder",
                "operation": "cut",
                "enabled": True,
                "size_mm": [4.5, 4.5, round(min(h + 2.0, 12.0), 1)],
                "position_mm": [eye_x, eye_y, -0.5],
                "rotation_deg": [0.0, 0.0, 0.0],
            }
        )

    return features


def evaluate_cad_document(
    cad_doc: Dict[str, Any],
    *,
    board_id: str = "microbit_v2",
) -> Tuple[trimesh.Trimesh, Dict[str, Any], List[str]]:
    """Evaluate the chronological CSG Feature Tree into a watertight Trimesh + DFM report.

    Returns:
        Tuple of ``(evaluated_trimesh, dfm_report_dict, feature_errors_list)``.
    """
    doc = sanitize_cad_document(cad_doc)
    enabled = [f for f in doc["features"] if f.get("enabled", True)]
    feature_errors: List[str] = []

    current: Optional[m3d.Manifold] = None
    primary_wall = 2.4

    for feat in enabled:
        if feat["kind"] == "shell_enclosure":
            primary_wall = float(feat.get("wall_mm", 2.4))
        try:
            solid, bore_cut = _build_feature_manifold(feat)
            op = feat["operation"]
            if current is None:
                if op == "cut":
                    feature_errors.append(f"Feature '{feat['name']}' is a CUT with no base solid before it.")
                    continue
                current = solid
            elif op == "join":
                current = current + solid
            elif op == "cut":
                current = current - solid
            elif op == "intersect":
                current = current ^ solid

            if bore_cut is not None and current is not None:
                current = current - bore_cut
        except Exception as exc:
            sys.stderr.write(f"[cad_kernel] Feature '{feat.get('name')}' failed: {exc}\n")
            feature_errors.append(f"{feat.get('name')}: {exc}")

    if current is None or current.is_empty():
        mesh = trimesh.creation.box(extents=[10.0, 10.0, 2.0])
    else:
        mesh = _manifold_to_trimesh(current)

    dfm = analyze_mesh_dfm(
        mesh,
        material_id=doc["material_id"],
        printer_id=doc["printer_id"],
        board_id=board_id,
        wall_mm=primary_wall,
        nozzle_mm=float(doc["nozzle_mm"]),
        infill_pct=int(doc["infill_pct"]),
    )
    dfm["feature_count"] = len(enabled)
    dfm["feature_errors"] = feature_errors
    return mesh, dfm, feature_errors


def _build_snapmaker_u1_bodies(
    base_mesh: trimesh.Trimesh,
    *,
    board_id: str = "microbit_v2",
    wall_mm: float = 2.4,
    corner_radius_mm: float = 4.0,
    boss_positions_xy: Sequence[Tuple[float, float]] = (),
) -> Tuple[List[Dict[str, Any]], float]:
    """Construct 4 distinct watertight Snapmaker U1 multi-extruder CAD bodies (T0..T3).

    Guarantees ``>= 15.0 mm`` internal cavity height on T0 when ``board_id`` is
    ``xiao_esp32s3`` or ``xiao_esp32s3_sense`` (clearing 11.8 mm pre-soldered
    ``X004IJNBVP`` headers), and generates watertight companion bodies for:
    - T0 (extruder 1): Main structural chassis shell
    - T1 (extruder 2): 0.4 mm top accent / inlay trim plate
    - T2 (extruder 3): TPU 95A perimeter bumper / gasket ring
    - T3 (extruder 4): Support / M2 brass heat-set insert interface block

    Args:
        base_mesh: Evaluated main enclosure solid mesh.
        board_id: Target controller board identifier.
        wall_mm: Primary enclosure wall thickness in millimeters.
        corner_radius_mm: Outer corner fillet radius in millimeters.
        boss_positions_xy: Optional XY coordinates of M2/M3 heat-set bosses.

    Returns:
        Tuple of ``(bodies_list, internal_height_mm)``.
    """
    t0_mesh = base_mesh.copy()
    if not t0_mesh.is_watertight:
        t0_mesh = _manifold_to_trimesh(_trimesh_to_manifold(t0_mesh))

    wall = max(1.2, float(wall_mm))
    bounds = t0_mesh.bounds
    min_x, min_y, min_z = float(bounds[0][0]), float(bounds[0][1]), float(bounds[0][2])
    max_x, max_y, max_z = float(bounds[1][0]), float(bounds[1][1]), float(bounds[1][2])
    w = max(12.0, max_x - min_x)
    l = max(12.0, max_y - min_y)
    h = max(4.0, max_z - min_z)

    # Enforce >= 15.0 mm internal height for pre-soldered XIAO ESP32S3 (11.8 mm header stack)
    if board_id in {"xiao_esp32s3", "xiao_esp32s3_sense"}:
        min_outer_h = 15.0 + 2.0 * wall
        if h < min_outer_h:
            z_scale = min_outer_h / h
            t0_mesh.apply_translation([0.0, 0.0, -min_z])
            t0_mesh.apply_scale([1.0, 1.0, z_scale])
            t0_mesh.apply_translation([0.0, 0.0, min_z])
            bounds = t0_mesh.bounds
            min_z, max_z = float(bounds[0][2]), float(bounds[1][2])
            h = max_z - min_z

    internal_height_mm = round(max(0.0, h - 2.0 * wall), 2)
    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    rad = max(0.5, min(float(corner_radius_mm), min(w, l) * 0.4))

    # T1: 0.4 mm top accent / inlay trim plate resting on top face
    inlay_w = max(6.0, w - wall * 1.4)
    inlay_l = max(6.0, l - wall * 1.4)
    inlay_r = max(0.4, min(rad * 0.85, min(inlay_w, inlay_l) * 0.35))
    t1_mf = _rounded_box_manifold(inlay_w, inlay_l, 0.4, inlay_r)
    if inlay_w > 14.0 and inlay_l > 14.0:
        inner_cut = _rounded_box_manifold(inlay_w - 4.8, inlay_l - 4.8, 1.0, max(0.3, inlay_r - 1.2)).translate(
            [0.0, 0.0, -0.3]
        )
        t1_ring = t1_mf - inner_cut
        if not t1_ring.is_empty():
            t1_mf = t1_ring
    t1_mf = t1_mf.translate([cx, cy, max_z])
    t1_mesh = _manifold_to_trimesh(t1_mf)

    # T2: TPU 95A perimeter bumper / gasket ring around chassis exterior
    bumper_wall = 1.6
    bumper_h = round(min(max(3.2, h * 0.24), 6.0), 2)
    bumper_outer = _rounded_box_manifold(w + 2.0 * bumper_wall, l + 2.0 * bumper_wall, bumper_h, rad + bumper_wall)
    bumper_inner = _rounded_box_manifold(w + 0.2, l + 0.2, bumper_h + 1.0, rad).translate([0.0, 0.0, -0.5])
    t2_mf = (bumper_outer - bumper_inner).translate([cx, cy, min_z + 1.2])
    t2_mesh = _manifold_to_trimesh(t2_mf)

    # T3: Support / M2 brass heat-set insert interface block
    blk_w = round(max(10.0, min(24.0, w * 0.36)), 2)
    blk_l = round(max(8.0, min(16.0, l * 0.26)), 2)
    blk_h = 2.4
    t3_mf = _rounded_box_manifold(blk_w, blk_l, blk_h, 1.5)
    # Add M2 brass-insert alignment bores (3.2mm OD M2 insert pilot holes)
    hole_dx = max(2.8, blk_w * 0.28)
    m2_holes = [
        m3d.Manifold.cylinder(blk_h + 1.0, 1.6, 1.6, 20, center=False).translate([-hole_dx, 0.0, -0.5]),
        m3d.Manifold.cylinder(blk_h + 1.0, 1.6, 1.6, 20, center=False).translate([hole_dx, 0.0, -0.5]),
    ]
    t3_drilled = t3_mf - m3d.Manifold.batch_boolean(m2_holes, m3d.OpType.Add)
    if not t3_drilled.is_empty():
        t3_mf = t3_drilled
    # Anchor T3 neatly at the primary M2 boss / floor interface shelf
    if boss_positions_xy:
        bx, by = boss_positions_xy[0]
        # Keep inside chassis footprint while resting on floor interface
        t3_x = max(min_x + blk_w * 0.5 + 1.0, min(max_x - blk_w * 0.5 - 1.0, float(bx)))
        t3_y = max(min_y + blk_l * 0.5 + 1.0, min(max_y - blk_l * 0.5 - 1.0, float(by)))
    else:
        t3_x, t3_y = cx, cy
    t3_mf = t3_mf.translate([t3_x, t3_y, min_z + wall])
    t3_mesh = _manifold_to_trimesh(t3_mf)

    bodies = [
        {
            "object_id": 1,
            "toolhead": "T0",
            "extruder": 1,
            "role": "main_chassis_shell",
            "label": "Chassis Shell (T0)",
            "mesh": t0_mesh,
        },
        {
            "object_id": 2,
            "toolhead": "T1",
            "extruder": 2,
            "role": "top_accent_inlay_0_4mm",
            "label": "Top Accent Inlay 0.4mm (T1)",
            "mesh": t1_mesh,
        },
        {
            "object_id": 3,
            "toolhead": "T2",
            "extruder": 3,
            "role": "tpu_95a_perimeter_bumper",
            "label": "TPU 95A Perimeter Bumper Gasket (T2)",
            "mesh": t2_mesh,
        },
        {
            "object_id": 4,
            "toolhead": "T3",
            "extruder": 4,
            "role": "support_m2_interface_block",
            "label": "Support & M2 Brass Insert Interface Block (T3)",
            "mesh": t3_mesh,
        },
    ]
    return bodies, internal_height_mm


def _mesh_to_3mf_object_xml(object_id: int, name: str, mesh: trimesh.Trimesh) -> str:
    """Serialize one watertight Trimesh into a 3MF ``<object>`` XML block."""
    safe_name = xml_escape(name, {'"': "&quot;"})
    v_lines = [f'          <vertex x="{v[0]:.4f}" y="{v[1]:.4f}" z="{v[2]:.4f}" />' for v in mesh.vertices]
    t_lines = [f'          <triangle v1="{int(f[0])}" v2="{int(f[1])}" v3="{int(f[2])}" />' for f in mesh.faces]
    return (
        f'    <object id="{object_id}" name="{safe_name}" type="model">\n'
        "      <mesh>\n"
        "        <vertices>\n"
        + "\n".join(v_lines)
        + "\n        </vertices>\n"
        "        <triangles>\n"
        + "\n".join(t_lines)
        + "\n        </triangles>\n"
        "      </mesh>\n"
        "    </object>"
    )


def _export_3mf_bytes(
    mesh: trimesh.Trimesh,
    model_name: str = "Eigenia CAD Solid",
    *,
    printer_id: Optional[str] = None,
    toolhead_map: Optional[Dict[str, str]] = None,
    board_id: str = "microbit_v2",
    wall_mm: float = 2.4,
    corner_radius_mm: float = 4.0,
    boss_positions_xy: Sequence[Tuple[float, float]] = (),
) -> bytes:
    """Serialize watertight Trimesh geometry to a 3MF Core Spec v1.2.3 archive.

    When ``printer_id == "snapmaker_u1"`` or ``toolhead_map`` is supplied, emits
    4 distinct watertight ``<object id="1..4">`` bodies mapped to extruders
    ``1..4`` in ``Metadata/model_settings.config`` and ``Metadata/snapmaker_u1_manifest.json``.
    """
    is_snapmaker_u1 = printer_id == "snapmaker_u1" or bool(toolhead_map)
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />\n'
        '  <Default Extension="config" ContentType="application/xml" />\n'
        '  <Default Extension="json" ContentType="application/json" />\n'
        "</Types>\n"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />\n'
        "</Relationships>\n"
    )

    if is_snapmaker_u1:
        effective_tools = dict(
            toolhead_map
            or {
                "T0": "petg_chassis",
                "T1": "petg_cream_accent_stitch",
                "T2": "tpu_95a_gasket_bumper",
                "T3": "pva_soluble_support",
            }
        )
        bodies, internal_height_mm = _build_snapmaker_u1_bodies(
            mesh,
            board_id=board_id,
            wall_mm=wall_mm,
            corner_radius_mm=corner_radius_mm,
            boss_positions_xy=boss_positions_xy,
        )
        object_blocks = [
            _mesh_to_3mf_object_xml(b["object_id"], f"{model_name} — {b['label']}", b["mesh"])
            for b in bodies
        ]
        build_items = [f'    <item objectid="{b["object_id"]}" />' for b in bodies]
        model_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
            "  <resources>\n"
            + "\n".join(object_blocks)
            + "\n  </resources>\n"
            "  <build>\n"
            + "\n".join(build_items)
            + "\n  </build>\n"
            "</model>\n"
        )

        settings_blocks: List[str] = []
        manifest_bodies: List[Dict[str, Any]] = []
        for b in bodies:
            oid = b["object_id"]
            ext_idx = b["extruder"]
            th = b["toolhead"]
            safe_part = xml_escape(f"{model_name} {b['label']}", {'"': "&quot;"})
            b_mesh: trimesh.Trimesh = b["mesh"]
            extents = [round(float(b_mesh.bounds[1][i] - b_mesh.bounds[0][i]), 2) for i in range(3)]
            settings_blocks.append(
                f'  <object id="{oid}">\n'
                f'    <metadata key="name" value="{safe_part}"/>\n'
                f'    <metadata key="extruder" value="{ext_idx}"/>\n'
                f'    <part id="{oid}" subtype="normal_part">\n'
                f'      <metadata key="name" value="{safe_part}"/>\n'
                f'      <metadata key="extruder" value="{ext_idx}"/>\n'
                "    </part>\n"
                "  </object>"
            )
            manifest_bodies.append(
                {
                    "object_id": oid,
                    "toolhead": th,
                    "extruder": ext_idx,
                    "role": b["role"],
                    "material": str(effective_tools.get(th) or th),
                    "watertight": bool(b_mesh.is_watertight),
                    "triangles": int(len(b_mesh.faces)),
                    "extents_mm": extents,
                }
            )

        model_settings_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            "<config>\n"
            + "\n".join(settings_blocks)
            + "\n</config>\n"
        )
        manifest = {
            "printer_id": printer_id or "snapmaker_u1",
            "bed_mm": [270, 270, 270],
            "toolheads": 4,
            "board_id": board_id,
            "internal_height_mm": internal_height_mm,
            "xiao_header_clearance_ok": (
                internal_height_mm >= 15.0 if board_id in {"xiao_esp32s3", "xiao_esp32s3_sense"} else True
            ),
            "toolhead_map": effective_tools,
            "bodies": manifest_bodies,
        }
    else:
        model_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
            "  <resources>\n"
            + _mesh_to_3mf_object_xml(1, model_name, mesh)
            + "\n  </resources>\n"
            "  <build>\n"
            '    <item objectid="1" />\n'
            "  </build>\n"
            "</model>\n"
        )
        model_settings_xml = ""
        manifest = {}

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
        if is_snapmaker_u1:
            zf.writestr("Metadata/model_settings.config", model_settings_xml)
            zf.writestr("Metadata/snapmaker_u1_manifest.json", json.dumps(manifest, indent=2))
    return buf.getvalue()


def _extract_split_lid_context(doc: Dict[str, Any]) -> Tuple[float, float, float, List[Tuple[float, float]]]:
    """Extract wall thickness, corner radius, snap tolerance, and enabled M3 boss XY positions."""
    mat_spec = get_material(doc.get("material_id"))
    snap_tol = float(mat_spec.get("snap_tolerance_mm", 0.30))
    base_shell = next(
        (f for f in doc.get("features") or [] if f.get("kind") == "shell_enclosure" and f.get("enabled", True)),
        None,
    )
    wall_mm = float(base_shell.get("wall_mm", 2.4)) if base_shell else 2.4
    corner_rad = float(base_shell.get("corner_radius_mm", 4.0)) if base_shell else 4.0
    boss_positions_xy: List[Tuple[float, float]] = [
        (float(f["position_mm"][0]), float(f["position_mm"][1]))
        for f in doc.get("features") or []
        if f.get("kind") == "heat_set_boss" and f.get("enabled", True)
    ]
    return wall_mm, corner_rad, snap_tol, boss_positions_xy


def _split_manifold_parts(
    solid: m3d.Manifold,
    *,
    split_z_mm: float,
    wall_mm: float = 2.4,
    corner_radius_mm: float = 4.0,
    snap_tolerance_mm: float = 0.30,
    boss_positions_xy: Sequence[Tuple[float, float]] = (),
) -> Tuple[m3d.Manifold, m3d.Manifold]:
    """Split a solid at ``split_z_mm`` into ``(base, lid)`` with a stepped registration lip and M3 lid screw holes.

    Adds a 1.6 mm stepped tongue-and-groove mating lip inset by ``wall_mm * 0.45`` with
    material ``snap_tolerance_mm`` clearance, and drills aligned countersunk M3 through-holes
    (3.4 mm bore + 6.2 mm countersink on top) into the lid above each enabled heat-set boss.
    """
    bbox = solid.bounding_box()
    min_x, min_y, min_z, max_x, max_y, max_z = bbox
    w = max(10.0, max_x - min_x)
    l = max(10.0, max_y - min_y)
    h = max(4.0, max_z - min_z)
    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    sz = max(min_z + 2.0, min(max_z - 2.0, split_z_mm))

    big = max(w, l, h) + 40.0
    lower_clip = m3d.Manifold.cube([big, big, sz - min_z + 10.0], center=True).translate(
        [cx, cy, min_z + (sz - min_z + 10.0) * 0.5 - 10.0]
    )
    upper_clip = m3d.Manifold.cube([big, big, max_z - sz + 10.0], center=True).translate(
        [cx, cy, sz + (max_z - sz + 10.0) * 0.5]
    )

    base = solid ^ lower_clip
    lid = solid ^ upper_clip
    if lid.is_empty():
        return (base if not base.is_empty() else solid), lid

    # Stepped tongue-and-groove mating registration lip (1.6mm tall, inset wall*0.45, clearance=snap_tolerance_mm)
    wall = max(1.0, float(wall_mm))
    inset = wall * 0.45
    tol = max(0.1, min(float(snap_tolerance_mm), max(0.15, wall * 0.25)))
    lip_h = min(1.6, max(0.4, (max_z - sz) * 0.55))
    rad = max(0.0, float(corner_radius_mm))

    tongue_w = w - 2.0 * (inset + tol)
    tongue_l = l - 2.0 * (inset + tol)
    groove_w = w - 2.0 * inset
    groove_l = l - 2.0 * inset
    if tongue_w > 4.0 and tongue_l > 4.0 and lip_h >= 0.4:
        tongue_box = _rounded_box_manifold(
            tongue_w,
            tongue_l,
            lip_h + 0.1,
            max(0.0, rad - (inset + tol)),
        ).translate([cx, cy, sz - 0.1])
        groove_box = _rounded_box_manifold(
            groove_w,
            groove_l,
            lip_h + tol + 0.1,
            max(0.0, rad - inset),
        ).translate([cx, cy, sz - 0.1])

        tongue = lid ^ tongue_box
        if not tongue.is_empty():
            base = base + tongue
        lid_grooved = lid - groove_box
        if not lid_grooved.is_empty():
            lid = lid_grooved

    # Countersunk M3 through-holes (3.4mm bore + 6.2mm countersink on top) in lid above enabled bosses
    if boss_positions_xy and not lid.is_empty():
        lid_span = max(2.0, max_z - sz)
        csk_h = min(1.8, max(0.8, lid_span * 0.35))
        hole_cuts: List[m3d.Manifold] = []
        for bx, by in boss_positions_xy:
            bore = m3d.Manifold.cylinder(lid_span + 2.0, 1.7, 1.7, 28, center=False).translate(
                [float(bx), float(by), sz - 1.0]
            )
            csk_cone = m3d.Manifold.cylinder(csk_h, 1.7, 3.1, 28, center=False).translate(
                [float(bx), float(by), max_z - csk_h]
            )
            csk_top = m3d.Manifold.cylinder(1.0, 3.1, 3.1, 28, center=False).translate(
                [float(bx), float(by), max_z - 0.05]
            )
            hole_cuts.append(bore + csk_cone + csk_top)
        if hole_cuts:
            all_holes = m3d.Manifold.batch_boolean(hole_cuts, m3d.OpType.Add)
            lid_drilled = lid - all_holes
            if not lid_drilled.is_empty():
                lid = lid_drilled

    return base, lid


def _split_manifold_into_base_and_lid(
    solid: m3d.Manifold,
    *,
    split_z_mm: float,
    print_plate_mode: bool = False,
    lid_explode_mm: float = 0.0,
    wall_mm: float = 2.4,
    corner_radius_mm: float = 4.0,
    snap_tolerance_mm: float = 0.30,
    boss_positions_xy: Sequence[Tuple[float, float]] = (),
) -> m3d.Manifold:
    """Split a solid horizontally at ``split_z_mm`` into Base + Mating Lid (assembled or flat on Print Plate)."""
    bbox = solid.bounding_box()
    min_x, min_y, _, max_x, max_y, _ = bbox
    w = max(10.0, max_x - min_x)
    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5

    base, lid = _split_manifold_parts(
        solid,
        split_z_mm=split_z_mm,
        wall_mm=wall_mm,
        corner_radius_mm=corner_radius_mm,
        snap_tolerance_mm=snap_tolerance_mm,
        boss_positions_xy=boss_positions_xy,
    )
    if lid.is_empty():
        return base if not base.is_empty() else solid

    if print_plate_mode:
        # Flip lid upside-down so flat outer top rests on the 3D printer build plate (Z=0), shifted +X
        lid_box = lid.bounding_box()
        lid_h = lid_box[5] - lid_box[2]
        lid_cx = (lid_box[0] + lid_box[3]) * 0.5
        lid_cy = (lid_box[1] + lid_box[4]) * 0.5
        lid_flipped = (
            lid.translate([-lid_cx, -lid_cy, -lid_box[2]])
            .rotate([180.0, 0.0, 0.0])
            .translate([cx + w + 14.0, cy, lid_h])
        )
        return base + lid_flipped

    if lid_explode_mm > 0.1:
        lid = lid.translate([0.0, 0.0, lid_explode_mm])
    return base + lid


def export_split_lid_parts(
    cad_doc: Dict[str, Any],
    *,
    board_id: str = "microbit_v2",
) -> Dict[str, bytes]:
    """Export separate watertight ``base_stl`` and print-ready flat-flipped ``lid_stl`` binaries.

    Args:
        cad_doc: Project CAD Feature Tree document dict.
        board_id: Target hardware board profile identifier.

    Returns:
        Dictionary containing ``{"base_stl": bytes, "lid_stl": bytes}``.
    """
    doc = sanitize_cad_document(cad_doc)
    mesh, dfm, _ = evaluate_cad_document(doc, board_id=board_id)
    mf = _trimesh_to_manifold(mesh)
    wall_mm, corner_rad, snap_tol, boss_positions_xy = _extract_split_lid_context(doc)

    base_mf, lid_mf = _split_manifold_parts(
        mf,
        split_z_mm=float(doc.get("split_z_mm", 22.0)),
        wall_mm=wall_mm,
        corner_radius_mm=corner_rad,
        snap_tolerance_mm=snap_tol,
        boss_positions_xy=boss_positions_xy,
    )

    if not lid_mf.is_empty():
        lid_box = lid_mf.bounding_box()
        lid_h = lid_box[5] - lid_box[2]
        lid_cx = (lid_box[0] + lid_box[3]) * 0.5
        lid_cy = (lid_box[1] + lid_box[4]) * 0.5
        lid_flat = (
            lid_mf.translate([-lid_cx, -lid_cy, -lid_box[2]])
            .rotate([180.0, 0.0, 0.0])
            .translate([0.0, 0.0, lid_h])
        )
        lid_mesh = _manifold_to_trimesh(lid_flat)
    else:
        lid_mesh = trimesh.creation.box(extents=[10.0, 10.0, 2.0])

    base_mesh = _manifold_to_trimesh(base_mf) if not base_mf.is_empty() else mesh.copy()

    if doc.get("apply_shrinkage"):
        scale = float(dfm["shrinkage_scale"])
        base_mesh.apply_scale(scale)
        lid_mesh.apply_scale(scale)

    return {
        "base_stl": bytes(base_mesh.export(file_type="stl")),
        "lid_stl": bytes(lid_mesh.export(file_type="stl")),
    }


def export_cad_step_bytes(
    cad_doc: Dict[str, Any],
    *,
    board_id: str = "microbit_v2",
) -> bytes:
    """Construct a parametric BREP solid via ``build123d`` and export ISO 10303-21 ``.step`` bytes.

    Args:
        cad_doc: Project CAD Feature Tree document dict.
        board_id: Target hardware board profile identifier.

    Returns:
        Raw UTF-8 ISO-10303-21 STEP file bytes.

    Raises:
        RuntimeError: If ``build123d`` is not installed in the active Python environment.
    """
    _ = board_id
    try:
        from build123d import (
            Align,
            Axis,
            Box,
            Cone,
            Cylinder,
            Location,
            Pos,
            Rot,
            Sphere,
            Torus,
            export_step,
            fillet,
        )
    except ImportError as exc:
        raise RuntimeError(
            "build123d is not installed; install build123d to export parametric STEP files."
        ) from exc

    doc = sanitize_cad_document(cad_doc)
    enabled = [f for f in doc["features"] if f.get("enabled", True)]
    align_zmin = (Align.CENTER, Align.CENTER, Align.MIN)

    def _rounded_box_brep(w: float, l: float, h: float, r: float) -> Any:
        box = Box(w, l, h, align=align_zmin)
        rad = max(0.0, min(r, min(w, l) * 0.42))
        if rad >= 0.25:
            try:
                box = fillet(box.edges().filter_by(Axis.Z), radius=rad)
            except Exception:
                pass
        return box

    def _build_feature_brep(feat: Dict[str, Any]) -> Tuple[Any, Optional[Any]]:
        kind = feat["kind"]
        w, l, h = feat["size_mm"]
        px, py, pz = feat["position_mm"]
        rx, ry, rz = feat["rotation_deg"]
        wall = float(feat.get("wall_mm", 2.4))
        rad = float(feat.get("corner_radius_mm", 3.0))
        eps = 0.4 if feat["operation"] == "cut" else 0.0
        bore_cut: Optional[Any] = None

        if kind == "shell_enclosure":
            outer = _rounded_box_brep(w, l, h, rad)
            inner_w = max(2.0, w - 2.0 * wall)
            inner_l = max(2.0, l - 2.0 * wall)
            inner_h = max(2.0, h - wall + 0.5)
            inner = Pos(0.0, 0.0, wall) * _rounded_box_brep(
                inner_w, inner_l, inner_h, max(0.0, rad - wall * 0.6)
            )
            solid = outer - inner
        elif kind == "rounded_box":
            solid = _rounded_box_brep(w + eps, l + eps, h + eps, rad)
        elif kind == "cylinder":
            solid = Cylinder(radius=(w + eps) * 0.5, height=h + eps, align=align_zmin)
        elif kind == "cone":
            solid = Cone(
                bottom_radius=(w + eps) * 0.5,
                top_radius=max(0.2, (l + eps) * 0.15),
                height=h + eps,
                align=align_zmin,
            )
        elif kind == "sphere":
            solid = Pos(0.0, 0.0, (w + eps) * 0.5) * Sphere(radius=(w + eps) * 0.5)
        elif kind == "torus":
            major_r = max(2.0, w * 0.35)
            minor_r = max(1.0, h * 0.25)
            solid = Pos(0.0, 0.0, minor_r) * Torus(major_radius=major_r, minor_radius=minor_r)
        elif kind == "l_bracket":
            leg1 = Box(w, l, wall, align=align_zmin)
            leg2 = Pos(0.0, -l * 0.5 + wall * 0.5, 0.0) * Box(w, wall, h, align=align_zmin)
            solid = leg1 + leg2
        elif kind == "vent_grille_array":
            slots = int(feat.get("slot_count", 5))
            slot_w = max(1.6, (w / max(1, slots)) * 0.52)
            pitch = w / max(1, slots)
            solid = None
            for i in range(slots):
                sx = -w * 0.5 + pitch * (i + 0.5)
                slot_part = Pos(sx, 0.0, 0.0) * _rounded_box_brep(
                    slot_w, l + eps, h + eps, min(slot_w * 0.45, 1.0)
                )
                solid = slot_part if solid is None else (solid + slot_part)
        elif kind == "heat_set_boss":
            ins = HEAT_SET_INSERTS.get(str(feat.get("insert_size") or "M3"), HEAT_SET_INSERTS["M3"])
            boss_r = max(ins["boss_od_mm"] * 0.5, w * 0.5)
            hole_r = ins["hole_d_mm"] * 0.5
            solid = Cylinder(radius=boss_r, height=h, align=align_zmin)
            bore_h = min(h + 0.6, ins["depth_mm"] + 1.0)
            bore_cut = Pos(0.0, 0.0, max(0.0, h - bore_h + 0.3)) * Cylinder(
                radius=hole_r, height=bore_h, align=align_zmin
            )
        else:
            solid = Box(w + eps, l + eps, h + eps, align=align_zmin)

        xform = Pos(px, py, pz) * Rot(rx, ry, rz) if (rx or ry or rz) else Location((px, py, pz))
        solid = xform * solid
        if bore_cut is not None:
            bore_cut = xform * bore_cut
        return solid, bore_cut

    current: Optional[Any] = None
    for feat in enabled:
        try:
            solid, bore_cut = _build_feature_brep(feat)
            op = feat["operation"]
            if current is None:
                if op == "cut":
                    continue
                current = solid
            elif op == "join":
                current = current + solid
            elif op == "cut":
                current = current - solid
            elif op == "intersect":
                current = current & solid

            if bore_cut is not None and current is not None:
                current = current - bore_cut
        except Exception as exc:
            sys.stderr.write(f"[cad_kernel] STEP feature '{feat.get('name')}' failed: {exc}\n")

    if current is None:
        current = Box(10.0, 10.0, 2.0, align=align_zmin)

    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".step", delete=False) as tf:
            tmp_path = tf.name
        export_step(current, tmp_path)
        return Path(tmp_path).read_bytes()
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def export_cad_mesh(
    cad_doc: Dict[str, Any],
    *,
    board_id: str = "microbit_v2",
    fmt: str = "stl",
    for_viewport_glb: bool = False,
    print_plate_mode: bool = False,
    show_overhang_heatmap: bool = False,
    lid_explode_override: Optional[float] = None,
) -> Tuple[bytes, Dict[str, Any]]:
    """Export the evaluated CSG CAD solid to ``.stl``, ``.3mf``, or ``.glb``.

    Supports horizontal Split-Lid Base+Lid generation, flat 3D-printer Print Plate
    orientation, and vertex/face-colored Overhang Heatmap visualization.
    """
    doc = sanitize_cad_document(cad_doc)
    mesh, dfm, _ = evaluate_cad_document(doc, board_id=board_id)

    if doc.get("split_lid_enabled") and len(mesh.faces) > 0:
        try:
            mf = _trimesh_to_manifold(mesh)
            explode = float(lid_explode_override) if lid_explode_override is not None else float(doc.get("lid_explode_mm", 0.0))
            wall_mm, corner_rad, snap_tol, boss_positions_xy = _extract_split_lid_context(doc)
            split_mf = _split_manifold_into_base_and_lid(
                mf,
                split_z_mm=float(doc.get("split_z_mm", 22.0)),
                print_plate_mode=print_plate_mode,
                lid_explode_mm=explode,
                wall_mm=wall_mm,
                corner_radius_mm=corner_rad,
                snap_tolerance_mm=snap_tol,
                boss_positions_xy=boss_positions_xy,
            )
            if not split_mf.is_empty():
                mesh = _manifold_to_trimesh(split_mf)
        except Exception as exc:
            sys.stderr.write(f"[cad_kernel] Split-lid warning: {exc}\n")

    out_mesh = mesh.copy()
    if doc.get("apply_shrinkage") and not for_viewport_glb:
        out_mesh.apply_scale(float(dfm["shrinkage_scale"]))

    if for_viewport_glb:
        mat_spec = get_material(doc["material_id"])
        hex_c = str(mat_spec.get("color_hex") or "#38bdf8").lstrip("#")
        rgb = [int(hex_c[i : i + 2], 16) for i in (0, 2, 4)]

        # Optional Overhang Heatmap computed in CAD Z-up space BEFORE rotating to Y-up
        face_colors = np.tile(np.array([rgb[0], rgb[1], rgb[2], 235], dtype=np.uint8), (len(out_mesh.faces), 1))
        if show_overhang_heatmap and len(out_mesh.faces) > 0:
            try:
                max_ang_rad = math.radians(float(mat_spec["max_overhang_deg"]))
                thresh_nz = -math.cos(max_ang_rad)
                min_z = float(out_mesh.bounds[0][2])
                normals = out_mesh.face_normals
                centers_z = out_mesh.triangles_center[:, 2]
                overhang_mask = (normals[:, 2] < thresh_nz) & (centers_z > min_z + 0.4)
                face_colors[overhang_mask] = np.array([239, 68, 68, 255], dtype=np.uint8)
            except Exception:
                pass

        # CAD (X, Y, Z-up) in mm -> Three.js Studio (X, Y-up, -Z) in 10mm units
        mat_rot = trimesh.transformations.rotation_matrix(-math.pi * 0.5, [1, 0, 0])
        out_mesh.apply_transform(mat_rot)
        out_mesh.apply_scale(0.1)
        out_mesh.visual.face_colors = face_colors
        return bytes(out_mesh.export(file_type="glb")), dfm

    f = fmt.lower().lstrip(".")
    if f == "3mf":
        wall_mm, corner_rad, _, boss_positions_xy = _extract_split_lid_context(doc)
        return (
            _export_3mf_bytes(
                out_mesh,
                model_name=str(doc.get("name") or "Eigenia CAD Solid"),
                printer_id=str(doc.get("printer_id") or "") or None,
                toolhead_map=doc.get("toolhead_map") if isinstance(doc.get("toolhead_map"), dict) else None,
                board_id=board_id,
                wall_mm=wall_mm,
                corner_radius_mm=corner_rad,
                boss_positions_xy=boss_positions_xy,
            ),
            dfm,
        )
    if f not in {"stl", "glb"}:
        f = "stl"
    return bytes(out_mesh.export(file_type=f)), dfm


def _build_hardware_part_manifolds(
    project: Dict[str, Any],
    *,
    floor_z_mm: float = 2.6,
    clearance_mm: float = 0.0,
) -> List[Dict[str, Any]]:
    """Build 3D solid bounding boxes for the main MCU board and all attached modules."""
    board_id = str(project.get("board_id") or "microbit_v2")
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    b_dims = board.get("dimensions_mm") or [52.0, 42.0, 12.0]
    bw, bl, bh = float(b_dims[0]), float(b_dims[1]), float(b_dims[2])
    c2 = max(0.0, float(clearance_mm)) * 2.0

    parts: List[Dict[str, Any]] = [
        {
            "id": "__board__",
            "name": str(board.get("name") or board_id),
            "kind": "board",
            "position_mm": [0.0, 0.0, floor_z_mm],
            "rotation_deg": [0.0, 0.0, 0.0],
            "size_mm": [bw, bl, bh],
            "manifold": m3d.Manifold.cube([bw + c2, bl + c2, bh + c2], center=True).translate(
                [0.0, 0.0, floor_z_mm + bh * 0.5]
            ),
        }
    ]

    for att in project.get("attachments") or []:
        acc_id = str(att.get("accessory_id") or "")
        spec = ACCESSORY_BY_ID.get(acc_id) or {}
        dims = spec.get("dimensions_mm") or [28.0, 20.0, 10.0]
        w, l, h = float(dims[0]), float(dims[1]), float(dims[2])
        pos = att.get("position_mm") or [0.0, -34.0, 0.0]
        rot = att.get("rotation_deg") or [0.0, 0.0, 0.0]
        px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
        rx, ry, rz = float(rot[0]), float(rot[1]), float(rot[2])

        mf = m3d.Manifold.cube([w + c2, l + c2, h + c2], center=True)
        if rx or ry or rz:
            mf = mf.rotate([rx, ry, rz])
        mf = mf.translate([px, py, floor_z_mm + pz + h * 0.5])
        parts.append(
            {
                "id": str(att.get("id") or acc_id),
                "name": str(att.get("label") or spec.get("name") or acc_id),
                "kind": "attachment",
                "position_mm": [round(px, 2), round(py, 2), round(floor_z_mm + pz, 2)],
                "rotation_deg": [round(rx, 1), round(ry, 1), round(rz, 1)],
                "size_mm": [round(w, 2), round(l, 2), round(h, 2)],
                "manifold": mf,
            }
        )
    return parts


def check_cad_collisions(project: Dict[str, Any], clearance_mm: float = 0.0) -> Dict[str, Any]:
    """Run real 3D solid boolean interference (``hardware ^ enclosure``) via ``manifold3d``.

    Args:
        project: Full hardware project dict containing ``board_id``, ``attachments``, and ``cad_document``.
        clearance_mm: Extra air-gap tolerance in millimeters around each electronic part.

    Returns:
        Structured collision report with per-part ``collides``, ``overlap_volume_mm3``,
        and ``colliding_ids``.
    """
    board_id = str(project.get("board_id") or "microbit_v2")
    cad_doc = sanitize_cad_document(project.get("cad_document"))
    if not cad_doc.get("features"):
        return {
            "ok": True,
            "has_enclosure": False,
            "collision_count": 0,
            "clear_count": 0,
            "total_overlap_mm3": 0.0,
            "colliding_ids": [],
            "items": [],
        }

    mesh, _, _ = evaluate_cad_document(cad_doc, board_id=board_id)
    if len(mesh.faces) == 0:
        return {
            "ok": True,
            "has_enclosure": False,
            "collision_count": 0,
            "clear_count": 0,
            "total_overlap_mm3": 0.0,
            "colliding_ids": [],
            "items": [],
        }

    enclosure_mf = _trimesh_to_manifold(mesh)
    base_shell = next((f for f in cad_doc["features"] if f.get("kind") == "shell_enclosure" and f.get("enabled")), None)
    floor_z = float(base_shell.get("wall_mm", 2.4)) + 0.35 if base_shell else 2.6

    parts = _build_hardware_part_manifolds(project, floor_z_mm=floor_z, clearance_mm=clearance_mm)
    items: List[Dict[str, Any]] = []
    colliding_ids: List[str] = []
    total_vol = 0.0

    for p in parts:
        try:
            inter = enclosure_mf ^ p["manifold"]
            vol = float(inter.volume()) if not inter.is_empty() else 0.0
        except Exception as exc:
            sys.stderr.write(f"[cad_kernel] Collision check warning for {p['id']}: {exc}\n")
            vol = 0.0
        collides = vol > 1.5
        if collides:
            colliding_ids.append(p["id"])
            total_vol += vol
        items.append(
            {
                "id": p["id"],
                "name": p["name"],
                "kind": p["kind"],
                "collides": collides,
                "overlap_volume_mm3": round(vol, 2),
                "position_mm": p["position_mm"],
                "rotation_deg": p.get("rotation_deg") or [0.0, 0.0, 0.0],
                "size_mm": p["size_mm"],
                "suggested_action": "Run 1-Click Auto-Clear to cut a clearance pocket or move part inward." if collides else "Clear",
            }
        )

    return {
        "ok": len(colliding_ids) == 0,
        "has_enclosure": True,
        "collision_count": len(colliding_ids),
        "clear_count": len(items) - len(colliding_ids),
        "total_overlap_mm3": round(total_vol, 2),
        "colliding_ids": colliding_ids,
        "items": items,
    }


def auto_clear_cad_collisions(project: Dict[str, Any]) -> Dict[str, Any]:
    """Automatically add precision CSG ``cut`` clearance pockets for any colliding hardware part.

    Uses the selected 3D-print material's ``clearance_mm`` tolerance to carve exact pockets
    so every electronic component fits with zero interference.
    """
    cad_doc = sanitize_cad_document(project.get("cad_document"))
    mat_spec = get_material(cad_doc["material_id"])
    tol = max(0.4, float(mat_spec.get("clearance_mm", 0.35)) + 0.25)

    report_before = check_cad_collisions(project)
    added_cuts: List[str] = []

    if report_before["collision_count"] > 0:
        features = list(cad_doc.get("features") or [])
        for item in report_before["items"]:
            if not item["collides"]:
                continue
            px, py, pz = item["position_mm"]
            w, l, h = item["size_mm"]
            cut_id = f"ft_clr_{uuid.uuid4().hex[:5]}"
            features.append(
                {
                    "id": cut_id,
                    "name": f"Clearance: {item['name'][:26]}",
                    "kind": "box",
                    "operation": "cut",
                    "enabled": True,
                    "size_mm": [round(w + tol * 2.0, 2), round(l + tol * 2.0, 2), round(h + tol * 2.0, 2)],
                    "position_mm": [round(px, 2), round(py, 2), round(max(1.2, pz - tol), 2)],
                    "rotation_deg": item.get("rotation_deg") or [0.0, 0.0, 0.0],
                    "wall_mm": 2.4,
                    "corner_radius_mm": 1.0,
                    "slot_count": 5,
                    "insert_size": "M3",
                    "scale": 1.0,
                }
            )
            added_cuts.append(item["name"])
        cad_doc["features"] = features[:MAX_FEATURES]

    updated_proj = {**project, "cad_document": cad_doc}
    report_after = check_cad_collisions(updated_proj)
    return {
        "cad_document": cad_doc,
        "added_cuts": added_cuts,
        "before": report_before,
        "after": report_after,
    }

