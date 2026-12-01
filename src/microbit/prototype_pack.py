"""Engineering Concept-to-3D-Printed-Prototype Package Engine.

Generates a single-source-of-truth engineering build package directly from
the live 3D Hardware Lab project:
- Per-rail Electrical Power Budget & 125% PSU Headroom + Poka-Yoke overload guards
- Unified Electronics + Fastener / Brass Heat-Set Insert + Filament BOM
- 3D-Computed Wire Cut List (mm length + 25% slack, AWG gauge, color, connector)
- 4-Gate Poka-Yoke Engineering Readiness & Stale-Enclosure Change-Impact Alerts
- 1-Click Open-Source Hardware Release Package (.zip with .3MF, .STL, firmware,
  BOM CSV, Wire Cut List CSV, and Assembly & Cold/Hot Bring-Up Manual)
"""

from __future__ import annotations

import csv
import io
import math
import sys
import zipfile
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape as _xml_escape

from src.microbit import cad_kernel
from src.microbit.cad_kernel import _export_3mf_bytes, evaluate_cad_document, sanitize_cad_document
from src.microbit.catalog import ACCESSORY_BY_ID, BOARD_PROFILES, XIAO_BOARD_IDS
from src.microbit.print_materials import HEAT_SET_INSERTS, get_material

# Grounded electrical current & unit-cost reference profiles (explicit basis tag!)
_BOARD_POWER_AND_COST: Dict[str, Dict[str, Any]] = {
    "xiao_esp32s3": {
        "normal_ma": 45,
        "peak_ma": 190,
        "rail_3v3_max_ma": 700,
        "rail_5v_max_ma": 500,
        "unit_cost_usd": 7.50,
        "basis": "spec",
    },
    "xiao_esp32s3_sense": {
        "normal_ma": 65,
        "peak_ma": 240,
        "rail_3v3_max_ma": 700,
        "rail_5v_max_ma": 500,
        "unit_cost_usd": 13.99,
        "basis": "spec",
    },
    "xiao_mg24_sense": {
        "normal_ma": 22,
        "peak_ma": 65,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 500,
        "unit_cost_usd": 9.16,
        "basis": "spec",
    },
    "xiao_nrf52840": {
        "normal_ma": 12,
        "peak_ma": 45,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 500,
        "unit_cost_usd": 9.90,
        "basis": "spec",
    },
    "esp32_cam_ov2640": {
        "normal_ma": 110,
        "peak_ma": 310,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 1000,
        "unit_cost_usd": 7.99,
        "basis": "spec",
    },
    "microbit_v2": {
        "normal_ma": 35,
        "peak_ma": 90,
        "rail_3v3_max_ma": 190,
        "rail_5v_max_ma": 0,
        "unit_cost_usd": 19.95,
        "basis": "spec",
    },
    "rpi5_16gb": {
        "normal_ma": 1400,
        "peak_ma": 2800,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 1600,
        "unit_cost_usd": 120.0,
        "basis": "spec",
    },
    "rpi4_8gb": {
        "normal_ma": 950,
        "peak_ma": 1950,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 1200,
        "unit_cost_usd": 75.0,
        "basis": "spec",
    },
    "rpi_zero2w": {
        "normal_ma": 260,
        "peak_ma": 600,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 900,
        "unit_cost_usd": 15.0,
        "basis": "spec",
    },
    "universal_pi": {
        "normal_ma": 800,
        "peak_ma": 1800,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 1200,
        "unit_cost_usd": 45.0,
        "basis": "estimate",
    },
    "puppypi_pro": {
        "normal_ma": 1800,
        "peak_ma": 4200,
        "rail_3v3_max_ma": 500,
        "rail_5v_max_ma": 2000,
        "unit_cost_usd": 399.0,
        "basis": "spec",
    },
}

_ACCESSORY_POWER_AND_COST: Dict[str, Dict[str, Any]] = {
    "hiwonder_temp_hum_v11": {"rail": "3.3V", "normal_ma": 1, "peak_ma": 4, "unit_cost_usd": 7.50, "basis": "spec"},
    "hiwonder_touch_sensor": {"rail": "3.3V", "normal_ma": 2, "peak_ma": 6, "unit_cost_usd": 5.90, "basis": "spec"},
    "hiwonder_ultrasonic_v56": {"rail": "5.0V", "normal_ma": 22, "peak_ma": 65, "unit_cost_usd": 14.90, "basis": "spec"},
    "hiwonder_led_matrix_8x16": {"rail": "3.3V", "normal_ma": 45, "peak_ma": 130, "unit_cost_usd": 11.90, "basis": "spec"},
    "ld19_lidar": {"rail": "5.0V", "normal_ma": 180, "peak_ma": 350, "unit_cost_usd": 89.0, "basis": "spec"},
    "wonderecho_ai_box": {"rail": "5.0V", "normal_ma": 120, "peak_ma": 420, "unit_cost_usd": 29.90, "basis": "spec"},
    "sg90_servo": {"rail": "3.3V", "normal_ma": 60, "peak_ma": 320, "unit_cost_usd": 3.50, "basis": "spec"},
    "neopixel_8": {"rail": "3.3V", "normal_ma": 40, "peak_ma": 240, "unit_cost_usd": 4.95, "basis": "spec"},
    "external_speaker": {"rail": "3.3V", "normal_ma": 35, "peak_ma": 140, "unit_cost_usd": 6.50, "basis": "estimate"},
    "oled_ssd1306": {"rail": "3.3V", "normal_ma": 12, "peak_ma": 28, "unit_cost_usd": 5.50, "basis": "spec"},
    "i2c_level_shifter": {"rail": "3.3V", "normal_ma": 1, "peak_ma": 2, "unit_cost_usd": 2.50, "basis": "spec"},
    "lipo_2s_1000": {"rail": "5.0V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 12.95, "basis": "spec"},
    "battery_18650_holder": {"rail": "5.0V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 8.50, "basis": "spec"},
    "aaa_2x_pack": {"rail": "3.3V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 3.50, "basis": "spec"},
    "usbc_pd_5v_breakout": {"rail": "5.0V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 4.95, "basis": "spec"},
    "noyito_lsm6ds3_imu": {"rail": "3.3V", "normal_ma": 2, "peak_ma": 5, "unit_cost_usd": 5.50, "basis": "spec"},
    "lsm6ds3tr_c_qwiic_imu": {"rail": "3.3V", "normal_ma": 2, "peak_ma": 5, "unit_cost_usd": 6.95, "basis": "spec"},
    "nulllab_ns4168_i2s_amp_spk": {"rail": "5.0V", "normal_ma": 35, "peak_ma": 180, "unit_cost_usd": 6.49, "basis": "spec"},
    "dfplayer_pro_128mb": {"rail": "5.0V", "normal_ma": 30, "peak_ma": 150, "unit_cost_usd": 7.90, "basis": "spec"},
    "seeed_xiao_round_display": {"rail": "3.3V", "normal_ma": 28, "peak_ma": 65, "unit_cost_usd": 18.00, "basis": "spec"},
    "meccanixity_fsr408_strip": {"rail": "3.3V", "normal_ma": 1, "peak_ma": 2, "unit_cost_usd": 4.30, "basis": "spec"},
    "meccanixity_20mm_05w_spk": {"rail": "3.3V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 1.80, "basis": "spec"},
    "qteatak_2xcr2032_switch_holder": {"rail": "3.3V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 1.99, "basis": "spec"},
    "qwork_braided_steel_cable": {"rail": "3.3V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 0.95, "basis": "spec"},
    "resistor_10k_fsr_divider": {"rail": "3.3V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 0.08, "basis": "spec"},
    "eastbull_microsd_32gb": {"rail": "3.3V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 3.50, "basis": "spec"},
    "geeekpi_35_touch_rpi": {"rail": "5.0V", "normal_ma": 95, "peak_ma": 160, "unit_cost_usd": 21.99, "basis": "spec"},
    "miuzei_rpi4_case_psu": {"rail": "5.0V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 15.99, "basis": "spec"},
    "anker_usbc_7in1_hub": {"rail": "5.0V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": 24.99, "basis": "spec"},
}

_KNOWN_BATTERY_MAH: Dict[str, Tuple[str, int]] = {
    "lipo_2s_1000": ("2S LiPo Battery Pack (1000mAh)", 1000),
    "battery_18650_holder": ("18650 Li-Ion Battery Holder (2600mAh)", 2600),
    "aaa_2x_pack": ("2x AAA Battery Pack (1000mAh)", 1000),
}


def compute_power_budget(
    board_id: str,
    attachments: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute per-rail (3.3V / 5.0V) normal & peak current draw with 125% PSU headroom and battery runtime."""
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    b_pwr = _BOARD_POWER_AND_COST.get(board_id) or _BOARD_POWER_AND_COST["microbit_v2"]

    rows: List[Dict[str, Any]] = [
        {
            "component": board["name"],
            "rail": "5.0V" if board.get("has_5v_rail") else "3.3V",
            "normal_ma": int(b_pwr["normal_ma"]),
            "peak_ma": int(b_pwr["peak_ma"]),
            "basis": b_pwr["basis"],
        }
    ]
    ext_3v3_normal = 0
    ext_3v3_peak = 0
    ext_5v_normal = 0
    ext_5v_peak = 0
    battery_mah = 0
    battery_names: List[str] = []

    for att in attachments:
        acc_id = str(att.get("accessory_id") or "")
        spec = ACCESSORY_BY_ID.get(acc_id) or {}

        spec_mah = spec.get("battery_mah")
        if spec_mah is not None:
            try:
                mah_val = int(float(spec_mah))
            except (TypeError, ValueError):
                mah_val = 0
            if mah_val > 0:
                battery_mah += mah_val
                battery_names.append(str(att.get("label") or spec.get("name") or acc_id))
        elif acc_id in _KNOWN_BATTERY_MAH:
            fallback_name, mah_val = _KNOWN_BATTERY_MAH[acc_id]
            battery_mah += mah_val
            battery_names.append(str(att.get("label") or spec.get("name") or fallback_name))

        spec_ma = spec.get("current_ma")
        if spec.get("category") in {"power", "mechanical"} or acc_id in _KNOWN_BATTERY_MAH:
            default_draw = {"rail": "5.0V" if spec.get("requires_5v") else "3.3V", "normal_ma": 0, "peak_ma": 0, "unit_cost_usd": float(spec.get("unit_cost_usd") or 2.0), "basis": "spec"}
        elif spec_ma is not None:
            peak_v = max(1, int(round(float(spec_ma))))
            default_draw = {
                "rail": "5.0V" if spec.get("requires_5v") else "3.3V",
                "normal_ma": max(1, int(round(peak_v * 0.45))),
                "peak_ma": peak_v,
                "unit_cost_usd": float(spec.get("unit_cost_usd") or 5.0),
                "basis": "spec",
            }
        else:
            default_draw = {"rail": "3.3V", "normal_ma": 15, "peak_ma": 40, "unit_cost_usd": 5.0, "basis": "estimate"}
        meta = _ACCESSORY_POWER_AND_COST.get(acc_id, default_draw)
        rail = str(meta["rail"])
        n_ma = int(meta["normal_ma"])
        p_ma = int(meta["peak_ma"])
        if rail == "5.0V":
            ext_5v_normal += n_ma
            ext_5v_peak += p_ma
        else:
            ext_3v3_normal += n_ma
            ext_3v3_peak += p_ma
        rows.append(
            {
                "component": str(att.get("label") or acc_id),
                "rail": rail,
                "normal_ma": n_ma,
                "peak_ma": p_ma,
                "basis": meta["basis"],
            }
        )

    total_normal_ma = int(b_pwr["normal_ma"]) + ext_3v3_normal + ext_5v_normal
    total_peak_ma = int(b_pwr["peak_ma"]) + ext_3v3_peak + ext_5v_peak
    recommended_psu_ma = int(math.ceil(total_peak_ma * 1.25))

    battery_pack_name: Optional[str] = " + ".join(battery_names) if battery_names else None
    estimated_runtime_typical_hr: Optional[float] = (
        round(0.85 * battery_mah / (total_normal_ma or 1), 2) if battery_mah > 0 else None
    )
    estimated_runtime_peak_hr: Optional[float] = (
        round(0.85 * battery_mah / (total_peak_ma or 1), 2) if battery_mah > 0 else None
    )

    rail_3v3_limit = int(b_pwr["rail_3v3_max_ma"])
    rail_5v_limit = int(b_pwr["rail_5v_max_ma"])
    warnings: List[str] = []
    status = "pass"

    if ext_3v3_peak > rail_3v3_limit:
        status = "warn"
        warnings.append(
            f"3.3V peripheral peak ({ext_3v3_peak} mA) exceeds {board['name']} onboard 3.3V limit ({rail_3v3_limit} mA) — power servos/LEDs from an external 5V supply with shared GND."
        )
    if ext_5v_peak > 0 and rail_5v_limit == 0:
        status = "warn"
        warnings.append(
            f"5.0V peripherals draw {ext_5v_peak} mA peak, but {board['name']} has no 5V rail — add external 5V battery/buck supply + shared GND."
        )
    elif ext_5v_peak > rail_5v_limit and rail_5v_limit > 0:
        status = "warn"
        warnings.append(
            f"5.0V peripheral peak ({ext_5v_peak} mA) exceeds {board['name']} 5V header budget ({rail_5v_limit} mA)."
        )

    return {
        "status": status,
        "rows": rows,
        "ext_3v3_peak_ma": ext_3v3_peak,
        "rail_3v3_limit_ma": rail_3v3_limit,
        "ext_5v_peak_ma": ext_5v_peak,
        "rail_5v_limit_ma": rail_5v_limit,
        "total_normal_ma": total_normal_ma,
        "total_peak_ma": total_peak_ma,
        "recommended_psu_ma": recommended_psu_ma,
        "battery_pack_name": battery_pack_name,
        "battery_mah": battery_mah,
        "estimated_runtime_typical_hr": estimated_runtime_typical_hr,
        "estimated_runtime_peak_hr": estimated_runtime_peak_hr,
        "warnings": warnings,
    }


def compute_wire_cut_list(
    board_id: str,
    attachments: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Compute physical 3D wire cut lengths (mm + 25% slack), AWG gauge, color, and connector."""
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    b_dims = board.get("dimensions_mm") or [51.6, 42.0, 11.7]
    pin_x_by_id = {str(p["id"]).upper(): float(p.get("x_mm", 0.0)) for p in (board.get("pins") or [])}
    pin_edge_y = -float(b_dims[1]) * 0.45

    cuts: List[Dict[str, Any]] = []
    idx = 1
    for att in attachments:
        acc_id = str(att.get("accessory_id") or "")
        spec = ACCESSORY_BY_ID.get(acc_id)
        if not spec:
            continue
        pos = att.get("position_mm") or [0.0, -35.0, 0.0]
        ax, ay, az = float(pos[0]), float(pos[1]), float(pos[2])
        is_hiwonder = spec.get("vendor") == "Hiwonder"
        connector = "PH2.0 4-Pin / Dupont" if is_hiwonder else "Dupont 2.54mm"

        for w in spec.get("wires") or []:
            role = str(w.get("to_role") or "signal")
            pin_id = (
                str(att.get("pin") or spec["default_pin"]).upper()
                if role == "signal"
                else str(att.get("secondary_pin") or spec.get("secondary_pin") or "P20").upper()
                if role == "secondary"
                else role.upper()
            )
            px = pin_x_by_id.get(pin_id, 0.0)
            dist = math.sqrt((ax - px) ** 2 + (ay - pin_edge_y) ** 2 + (az + 8.0) ** 2)
            # Minimum practical jumper length 45 mm + 25% bend/strip slack
            cut_mm = int(max(45, round(dist * 1.25 / 5.0) * 5))
            is_pwr = role.upper() in {"3V", "3V3", "5V", "GND"}
            cuts.append(
                {
                    "wire_id": f"W{idx:02d}",
                    "from": f"{board['name']} ({pin_id})",
                    "to": f"{att.get('label') or spec['name']} ({w.get('from')})",
                    "color": str(w.get("color") or "#38bdf8"),
                    "awg": "22 AWG" if is_pwr else "26 AWG",
                    "length_mm": cut_mm,
                    "connector": connector,
                }
            )
            idx += 1
    return cuts


def compute_engineering_bom(
    board_id: str,
    attachments: Sequence[Dict[str, Any]],
    cad_doc: Dict[str, Any],
    dfm: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate a unified Electronics + Fasteners/Inserts + 3D-Print Filament BOM."""
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    b_meta = _BOARD_POWER_AND_COST.get(board_id) or _BOARD_POWER_AND_COST["microbit_v2"]

    items: List[Dict[str, Any]] = [
        {
            "item_id": "ELEC-00",
            "category": "Controller",
            "name": board["name"],
            "spec": board.get("mcu", "")[:48],
            "qty": 1,
            "mass_g": float(board.get("mass_g") or 20.0),
            "unit_cost_usd": float(b_meta["unit_cost_usd"]),
            "total_cost_usd": float(b_meta["unit_cost_usd"]),
            "basis": b_meta["basis"],
        }
    ]

    # Group identical electronics attachments cleanly
    acc_counts: Dict[str, int] = {}
    for att in attachments:
        aid = str(att.get("accessory_id") or "")
        acc_counts[aid] = acc_counts.get(aid, 0) + 1

    e_idx = 1
    for aid, qty in acc_counts.items():
        spec = ACCESSORY_BY_ID.get(aid)
        if not spec:
            continue
        spec_cost = spec.get("unit_cost_usd")
        fallback_cost = float(spec_cost) if spec_cost is not None else 5.0
        pmeta = _ACCESSORY_POWER_AND_COST.get(
            aid,
            {"unit_cost_usd": fallback_cost, "basis": "spec" if spec_cost is not None else "estimate"},
        )
        u_cost = float(pmeta["unit_cost_usd"])
        items.append(
            {
                "item_id": f"ELEC-{e_idx:02d}",
                "category": "Electronics",
                "name": spec["name"],
                "spec": f"{spec.get('ic') or ''} ({spec.get('protocol') or 'I/O'})".strip(),
                "qty": qty,
                "mass_g": round(float(spec.get("mass_g") or 8.0) * qty, 1),
                "unit_cost_usd": u_cost,
                "total_cost_usd": round(u_cost * qty, 2),
                "basis": pmeta["basis"],
            }
        )
        e_idx += 1

    # Count Heat-Set Insert Bosses in CSG Feature Tree -> Brass Inserts + Matching Screws!
    insert_counts: Dict[str, int] = {}
    for feat in (cad_doc.get("features") or []):
        if feat.get("enabled", True) and feat.get("kind") == "heat_set_boss":
            sz = str(feat.get("insert_size") or "M3")
            insert_counts[sz] = insert_counts.get(sz, 0) + 1

    f_idx = 1
    for ins_sz, qty in insert_counts.items():
        ins_spec = HEAT_SET_INSERTS.get(ins_sz, HEAT_SET_INSERTS["M3"])
        items.append(
            {
                "item_id": f"INSR-{f_idx:02d}",
                "category": "Heat-Set Insert",
                "name": f"Brass Heat-Set Threaded Insert ({ins_sz})",
                "spec": f"Hole Ø{ins_spec['hole_d_mm']}mm · Boss OD {ins_spec['boss_od_mm']}mm",
                "qty": qty,
                "mass_g": round(0.4 * qty, 1),
                "unit_cost_usd": 0.18,
                "total_cost_usd": round(0.18 * qty, 2),
                "basis": "spec",
            }
        )
        items.append(
            {
                "item_id": f"FAST-{f_idx:02d}",
                "category": "Fastener",
                "name": f"Socket Head Cap Screw ({ins_sz} × 8mm, SS A2-70)",
                "spec": f"Metric {ins_sz} × 8mm stainless",
                "qty": qty,
                "mass_g": round(0.7 * qty, 1),
                "unit_cost_usd": 0.12,
                "total_cost_usd": round(0.12 * qty, 2),
                "basis": "spec",
            }
        )
        f_idx += 1

    # 3D-Printed Enclosure Filament line item
    if dfm and (cad_doc.get("features") or []):
        mat = get_material(cad_doc.get("material_id"))
        mass_g = float(dfm.get("mass_g") or 0.0)
        f_cost = float(dfm.get("estimated_cost_usd") or 0.0)
        items.append(
            {
                "item_id": "CAD-01",
                "category": "3D Print",
                "name": f"3D-Printed Enclosure ({mat['name']})",
                "spec": f"{mass_g}g · {cad_doc.get('infill_pct', 25)}% infill · {cad_doc.get('nozzle_mm', 0.4)}mm nozzle",
                "qty": 1,
                "mass_g": mass_g,
                "unit_cost_usd": f_cost,
                "total_cost_usd": f_cost,
                "basis": "calc",
            }
        )

    total_cost = round(sum(float(i["total_cost_usd"]) for i in items), 2)
    total_mass = round(sum(float(i["mass_g"]) for i in items), 1)
    return {
        "items": items,
        "item_count": len(items),
        "total_cost_usd": total_cost,
        "total_mass_g": total_mass,
    }


def compute_prototype_readiness(
    project: Dict[str, Any],
    dfm: Optional[Dict[str, Any]],
    power_budget: Dict[str, Any],
) -> Dict[str, Any]:
    """Evaluate 4 Poka-Yoke Readiness Gates + Stale-Enclosure Change-Impact Alerts."""
    wiring = project.get("wiring") or {"ok": True, "conflicts": [], "warnings": []}
    cad_doc = sanitize_cad_document(project.get("cad_document"))
    has_cad = len([f for f in cad_doc["features"] if f.get("enabled", True)]) > 0
    has_code = bool(str(project.get("code") or "").strip())

    # Change-Impact Alert: check if any placed module extends outside the CAD solid bounding box
    impact_alerts: List[str] = []
    if has_cad and dfm and isinstance(dfm.get("bounding_box_mm"), list) and len(dfm["bounding_box_mm"]) == 3:
        cad_w, cad_l, _ = [float(v) for v in dfm["bounding_box_mm"]]
        env_sz = (project.get("envelope") or {}).get("size_mm") or [0, 0, 0]
        if float(env_sz[0]) > cad_w + 2.0 or float(env_sz[1]) > cad_l + 2.0:
            impact_alerts.append(
                f"Stale Enclosure Impact: Your placed hardware spans {env_sz[0]}×{env_sz[1]} mm, which exceeds the current CAD solid ({cad_w}×{cad_l} mm). Click 'Build Pro Hardware Case' to re-fit!"
            )

    gates = [
        {
            "id": "erc",
            "label": "1. Electrical ERC",
            "status": "pass" if wiring.get("ok") else "fail",
            "detail": "0 pin conflicts" if wiring.get("ok") else f"{len(wiring.get('conflicts') or [])} conflict(s)",
        },
        {
            "id": "power",
            "label": "2. Power Budget",
            "status": power_budget["status"],
            "detail": f"Peak {power_budget['total_peak_ma']} mA (PSU ≥ {power_budget['recommended_psu_ma']} mA)",
        },
        {
            "id": "cad_dfm",
            "label": "3. Mechanical & DFM",
            "status": "warn" if not has_cad else ("warn" if impact_alerts else dfm["status"] if dfm else "warn"),
            "detail": (
                "No CAD features yet"
                if not has_cad
                else ("Stale enclosure fit" if impact_alerts else f"{dfm['mass_g']}g · {dfm['status'].upper()}")
            ),
        },
        {
            "id": "firmware",
            "label": "4. Firmware & Pack",
            "status": "pass" if has_code else "warn",
            "detail": "Code ready to flash" if has_code else "Generate firmware code",
        },
    ]

    overall = (
        "fail"
        if any(g["status"] == "fail" for g in gates)
        else ("warn" if any(g["status"] == "warn" for g in gates) else "pass")
    )
    return {"overall": overall, "gates": gates, "impact_alerts": impact_alerts}


def build_bringup_checklist(
    board_id: str,
    cad_doc: Dict[str, Any],
    power_budget: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Generate a tailored Cold/Hot Mechanical + Electrical Bring-Up Checklist."""
    mat = get_material(cad_doc.get("material_id"))
    insert_temp = 200 if mat["id"] == "pla_plus" else (235 if mat["id"] in {"petg", "tpu_95a"} else 255)
    has_inserts = any(f.get("kind") == "heat_set_boss" and f.get("enabled", True) for f in cad_doc.get("features") or [])

    steps: List[Dict[str, str]] = [
        {
            "id": "mech_print",
            "phase": "Mechanical",
            "text": f"Print enclosure in {mat['name']} (Nozzle {mat['nozzle_temp_c'] or 'UV'}°C, Bed {mat['bed_temp_c']}°C, 4 perimeters, {cad_doc.get('infill_pct', 25)}% gyroid infill).",
        },
    ]
    if has_inserts:
        steps.append(
            {
                "id": "mech_inserts",
                "phase": "Mechanical",
                "text": f"Press brass heat-set inserts squarely using a soldering iron at {insert_temp}°C until flush with boss rim; verify M3 screws thread smoothly.",
            }
        )
    steps.extend(
        [
            {
                "id": "cold_short",
                "phase": "Cold Test",
                "text": "MULTIMETER CONTINUITY CHECK (POWER OFF): Probe 3.3V/5V to GND rails to verify ZERO dead shorts before connecting power.",
            },
            {
                "id": "cold_polarity",
                "phase": "Cold Test",
                "text": "Verify VCC (Red) and GND (Black) wire polarity on every PH2.0 / Dupont connector against the Wire Cut List.",
            },
            {
                "id": "hot_power",
                "phase": "Hot Bring-Up",
                "text": f"Connect regulated power (PSU ≥ {power_budget['recommended_psu_ma']} mA for 125% headroom) and confirm normal rail voltage with no hot components.",
            },
            {
                "id": "hot_firmware",
                "phase": "Hot Bring-Up",
                "text": f"Flash firmware to {board_id} and verify live I2C/GPIO sensor telemetry & actuator motion before closing lid.",
            },
        ]
    )
    return steps


def generate_assembly_and_bringup_md(
    project: Dict[str, Any],
    bom: Dict[str, Any],
    power_budget: Dict[str, Any],
    wire_cuts: Sequence[Dict[str, Any]],
    dfm: Optional[Dict[str, Any]],
    checklist: Sequence[Dict[str, str]],
) -> str:
    """Render a complete Markdown Assembly, Slicing, Wiring & Bring-Up Guide."""
    board_id = str(project.get("board_id") or "microbit_v2")
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    cad_doc = sanitize_cad_document(project.get("cad_document"))
    mat = get_material(cad_doc.get("material_id"))

    lines = [
        f"# {project.get('name', 'Hardware Prototype')} — Engineering Build & Bring-Up Package",
        "",
        f"**Controller:** {board['name']} ({board.get('mcu')})  ",
        f"**Target Material:** {mat['name']} ({mat['process']})  ",
        f"**Estimated Unit Cost:** `${bom['total_cost_usd']:.2f}` | **Assembled Mass:** `{bom['total_mass_g']} g`  ",
        f"**Peak Current:** `{power_budget['total_peak_ma']} mA` | **Recommended PSU (125%):** `>= {power_budget['recommended_psu_ma']} mA`",
    ]
    if int(power_budget.get("battery_mah") or 0) > 0:
        lines.append(
            f"**Battery Pack:** {power_budget.get('battery_pack_name')} (`{power_budget['battery_mah']} mAh`) | "
            f"**Est. Runtime:** `~{power_budget.get('estimated_runtime_typical_hr')} hr` typical / "
            f"`~{power_budget.get('estimated_runtime_peak_hr')} hr` peak"
        )
    lines.extend(
        [
            "",
            "---",
            "",
            "## 1. 3D Printing & Slicer Profile",
            f"- **Material:** {mat['name']} (Nozzle `{mat['nozzle_temp_c']}°C`, Bed `{mat['bed_temp_c']}°C`, Shrinkage `{mat['shrinkage_pct']}%`)",
            f"- **Settings:** `0.20 mm` layer height, **4 perimeter walls**, 5 top/bottom layers, `{cad_doc.get('infill_pct', 25)}%` Gyroid infill",
        ]
    )
    if dfm and cad_doc.get("features"):
        lines.append(
            f"- **Evaluated Solid:** `{dfm['bounding_box_mm'][0]}×{dfm['bounding_box_mm'][1]}×{dfm['bounding_box_mm'][2]} mm`, "
            f"`{dfm['mass_g']} g`, `~{dfm['estimated_print_min']} min`, Overhangs `{dfm['overhang_pct']}%` "
            f"({'Supports Recommended' if dfm['needs_supports'] else 'Support-Free'})"
        )
    else:
        lines.append("- **Note:** No CSG enclosure features were defined yet — open Tab 1 (Feature Tree) to build or import an enclosure.")

    lines.extend(["", "## 2. Bill of Materials (BOM)", "| ID | Category | Part | Spec | Qty | Mass (g) | Total ($) |", "| :--- | :--- | :--- | :--- | :---: | :---: | :---: |"])
    for it in bom["items"]:
        lines.append(
            f"| {it['item_id']} | {it['category']} | {it['name']} | {it['spec']} | {it['qty']} | {it['mass_g']} | ${it['total_cost_usd']:.2f} |"
        )

    lines.extend(["", "## 3. Wire Cut List (Exact 3D Length + 25% Slack)", "| Wire | From | To | Gauge | Length | Connector |", "| :--- | :--- | :--- | :---: | :---: | :--- |"])
    for w in wire_cuts:
        lines.append(f"| {w['wire_id']} | {w['from']} | {w['to']} | {w['awg']} | {w['length_mm']} mm | {w['connector']} |")

    lines.extend(["", "## 4. Bring-Up & Safety Checklist (Cold Test → Hot Test)"])
    for st in checklist:
        lines.append(f"- [ ] **[{st['phase']}]** {st['text']}")

    return "\n".join(lines) + "\n"


def build_prototype_summary(project: Dict[str, Any]) -> Dict[str, Any]:
    """Compute the full live Prototype Readiness, Power Budget, BOM, Wire Cut List, and Checklist."""
    board_id = str(project.get("board_id") or "microbit_v2")
    attachments = project.get("attachments") or []
    cad_doc = sanitize_cad_document(project.get("cad_document"))
    dfm: Optional[Dict[str, Any]] = None
    if any(f.get("enabled", True) for f in cad_doc["features"]):
        _, dfm, _ = evaluate_cad_document(cad_doc, board_id=board_id)

    power_budget = compute_power_budget(board_id, attachments)
    wire_cuts = compute_wire_cut_list(board_id, attachments)
    bom = compute_engineering_bom(board_id, attachments, cad_doc, dfm)
    readiness = compute_prototype_readiness(project, dfm, power_budget)
    checklist = build_bringup_checklist(board_id, cad_doc, power_budget)
    return {
        "readiness": readiness,
        "power_budget": power_budget,
        "bom": bom,
        "wire_cut_list": wire_cuts,
        "dfm": dfm,
        "bringup_checklist": checklist,
    }


def generate_mounting_template_svg(project: Dict[str, Any]) -> str:
    """Generate a true 1:1 millimeter-scale SVG drill & mounting fit-check template.

    Includes the controller board outline, mounting hole crosshairs, attached
    module outlines + mounting holes, and a 50 mm calibration scale bar.

    Args:
        project: Hardware project dictionary with ``board_id``, ``name``, and ``attachments``.

    Returns:
        UTF-8 SVG markup with physical millimeter ``width``, ``height``, and ``viewBox``.
    """
    board_id = str(project.get("board_id") or "microbit_v2")
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["microbit_v2"]
    b_dims = board.get("dimensions_mm") or [51.6, 42.0, 11.7]
    bw, bl = float(b_dims[0]), float(b_dims[1])
    attachments = project.get("attachments") or []

    min_x, max_x = -bw * 0.5, bw * 0.5
    min_y, max_y = -bl * 0.5, bl * 0.5

    mod_boxes: List[Dict[str, Any]] = []
    for att in attachments:
        acc_id = str(att.get("accessory_id") or "")
        spec = ACCESSORY_BY_ID.get(acc_id) or {}
        dims = spec.get("dimensions_mm") or [30.0, 20.0, 10.0]
        aw, al = float(dims[0]), float(dims[1])
        pos = att.get("position_mm") or [0.0, -(bl * 0.5 + 24.0), 0.0]
        ax, ay = float(pos[0]), float(pos[1])
        min_x = min(min_x, ax - aw * 0.5)
        max_x = max(max_x, ax + aw * 0.5)
        min_y = min(min_y, ay - al * 0.5)
        max_y = max(max_y, ay + al * 0.5)
        mod_boxes.append(
            {
                "label": str(att.get("label") or spec.get("name") or acc_id),
                "x": ax,
                "y": ay,
                "w": aw,
                "l": al,
                "holes": spec.get("mounting_holes_mm") or [],
            }
        )

    margin = 16.0
    header_h = 14.0
    footer_h = 22.0
    content_w = max_x - min_x
    content_h = max_y - min_y
    w_mm = round(max(content_w + margin * 2.0, 96.0), 1)
    h_mm = round(content_h + margin * 2.0 + header_h + footer_h, 1)

    extra_x = (w_mm - (content_w + margin * 2.0)) * 0.5
    origin_x = margin + extra_x - min_x
    origin_y = header_h + margin + max_y  # CAD +Y goes up -> SVG -Y

    def _sx(x: float) -> float:
        return origin_x + x

    def _sy(y: float) -> float:
        return origin_y - y

    def _crosshair_svg(cx: float, cy: float, diam_mm: float, stroke: str = "#dc2626") -> List[str]:
        r = max(0.8, diam_mm * 0.5)
        arm = r + 1.8
        return [
            f'    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="none" stroke="{stroke}" stroke-width="0.35" />',
            f'    <line x1="{cx - arm:.2f}" y1="{cy:.2f}" x2="{cx + arm:.2f}" y2="{cy:.2f}" stroke="{stroke}" stroke-width="0.25" />',
            f'    <line x1="{cx:.2f}" y1="{cy - arm:.2f}" x2="{cx:.2f}" y2="{cy + arm:.2f}" stroke="{stroke}" stroke-width="0.25" />',
        ]

    proj_title = _xml_escape(str(project.get("name") or "Hardware Prototype"))
    board_title = _xml_escape(str(board.get("name") or board_id))

    svg_lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_mm:.1f}mm" height="{h_mm:.1f}mm" viewBox="0 0 {w_mm:.1f} {h_mm:.1f}">',
        f"  <title>{proj_title} — 1:1 mm Mounting Template</title>",
        f'  <rect x="0" y="0" width="{w_mm:.1f}" height="{h_mm:.1f}" fill="#ffffff" />',
        f'  <rect x="2" y="2" width="{w_mm - 4.0:.1f}" height="{h_mm - 4.0:.1f}" fill="none" stroke="#cbd5e1" stroke-width="0.3" stroke-dasharray="2,2" />',
        f'  <text x="8" y="9" font-family="Helvetica, Arial, sans-serif" font-size="3.8" font-weight="bold" fill="#0f172a">{proj_title} — 1:1 Mounting Template ({board_title})</text>',
        f'  <text x="8" y="13.2" font-family="Helvetica, Arial, sans-serif" font-size="2.6" fill="#475569">Print at 100% / Actual Size (disable Fit-to-Page). Verify 50 mm scale bar with a ruler before drilling.</text>',
        '  <g id="board-outline">',
        f'    <rect x="{_sx(-bw * 0.5):.2f}" y="{_sy(bl * 0.5):.2f}" width="{bw:.2f}" height="{bl:.2f}" rx="1.5" fill="#f8fafc" stroke="#0f172a" stroke-width="0.45" />',
        f'    <text x="{_sx(0.0):.2f}" y="{_sy(0.0):.2f}" text-anchor="middle" dominant-baseline="middle" font-family="Helvetica, Arial, sans-serif" font-size="3.2" font-weight="bold" fill="#0f172a">{board_title}</text>',
        f'    <text x="{_sx(0.0):.2f}" y="{_sy(0.0) + 4.2:.2f}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="2.4" fill="#64748b">{bw:.1f} × {bl:.1f} mm</text>',
    ]

    for hole in board.get("mounting_holes_mm") or []:
        if len(hole) >= 3:
            svg_lines.extend(_crosshair_svg(_sx(float(hole[0])), _sy(float(hole[1])), float(hole[2])))
    svg_lines.append("  </g>")

    svg_lines.append('  <g id="attached-modules">')
    for mod in mod_boxes:
        mx = _sx(mod["x"] - mod["w"] * 0.5)
        my = _sy(mod["y"] + mod["l"] * 0.5)
        lbl = _xml_escape(mod["label"])
        svg_lines.append(
            f'    <rect x="{mx:.2f}" y="{my:.2f}" width="{mod["w"]:.2f}" height="{mod["l"]:.2f}" rx="1.0" fill="#f0f9ff" fill-opacity="0.5" stroke="#0284c7" stroke-width="0.4" stroke-dasharray="2.5,1.2" />'
        )
        svg_lines.append(
            f'    <text x="{_sx(mod["x"]):.2f}" y="{_sy(mod["y"]):.2f}" text-anchor="middle" dominant-baseline="middle" font-family="Helvetica, Arial, sans-serif" font-size="2.6" fill="#0369a1">{lbl}</text>'
        )
        for hole in mod["holes"]:
            if len(hole) >= 3:
                svg_lines.extend(
                    _crosshair_svg(
                        _sx(mod["x"] + float(hole[0])),
                        _sy(mod["y"] + float(hole[1])),
                        float(hole[2]),
                        stroke="#0284c7",
                    )
                )
    svg_lines.append("  </g>")

    # 50 mm Calibration Scale Bar
    bar_x = 10.0
    bar_y = h_mm - 13.0
    svg_lines.extend(
        [
            '  <g id="calibration-scale-bar">',
            f'    <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="50.0" height="3.5" fill="none" stroke="#0f172a" stroke-width="0.35" />',
            f'    <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="10.0" height="3.5" fill="#0f172a" />',
            f'    <rect x="{bar_x + 20.0:.1f}" y="{bar_y:.1f}" width="10.0" height="3.5" fill="#0f172a" />',
            f'    <rect x="{bar_x + 40.0:.1f}" y="{bar_y:.1f}" width="10.0" height="3.5" fill="#0f172a" />',
            f'    <text x="{bar_x:.1f}" y="{bar_y + 7.0:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="2.5" fill="#0f172a">0 mm</text>',
            f'    <text x="{bar_x + 25.0:.1f}" y="{bar_y + 7.0:.1f}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="2.5" fill="#0f172a">25 mm</text>',
            f'    <text x="{bar_x + 50.0:.1f}" y="{bar_y + 7.0:.1f}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="2.5" font-weight="bold" fill="#0f172a">50 mm</text>',
            f'    <text x="{bar_x + 54.0:.1f}" y="{bar_y + 2.8:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="2.6" fill="#334155">50 mm Calibration Bar (1:1)</text>',
            "  </g>",
            "</svg>",
        ]
    )
    return "\n".join(svg_lines) + "\n"


def build_prototype_release_zip(project: Dict[str, Any]) -> Tuple[bytes, str]:
    """Build a complete Open-Source Hardware Maker Release Package ``.zip`` in a single pass."""
    board_id = str(project.get("board_id") or "microbit_v2")
    attachments = project.get("attachments") or []
    cad_doc = sanitize_cad_document(project.get("cad_document"))
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(project.get("name") or "prototype"))[:40]

    # Single-pass CSG evaluation (Fix S2)
    mesh = None
    dfm: Optional[Dict[str, Any]] = None
    if any(f.get("enabled", True) for f in cad_doc["features"]):
        mesh, dfm, _ = evaluate_cad_document(cad_doc, board_id=board_id)
        if cad_doc.get("apply_shrinkage") and dfm:
            mesh = mesh.copy()
            mesh.apply_scale(float(dfm["shrinkage_scale"]))

    power_budget = compute_power_budget(board_id, attachments)
    wire_cuts = compute_wire_cut_list(board_id, attachments)
    bom = compute_engineering_bom(board_id, attachments, cad_doc, dfm)
    checklist = build_bringup_checklist(board_id, cad_doc, power_budget)
    guide_md = generate_assembly_and_bringup_md(project, bom, power_budget, wire_cuts, dfm, checklist)
    template_svg = generate_mounting_template_svg(project)

    # BOM CSV
    bom_buf = io.StringIO()
    bw = csv.DictWriter(
        bom_buf,
        fieldnames=["item_id", "category", "name", "spec", "qty", "mass_g", "unit_cost_usd", "total_cost_usd", "basis"],
    )
    bw.writeheader()
    bw.writerows(bom["items"])

    # Wire Cut List CSV
    wire_buf = io.StringIO()
    ww = csv.DictWriter(wire_buf, fieldnames=["wire_id", "from", "to", "color", "awg", "length_mm", "connector"])
    ww.writeheader()
    ww.writerows(wire_cuts)

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("BOM/bom.csv", bom_buf.getvalue())
        zf.writestr("Electronics/wire_cut_list.csv", wire_buf.getvalue())
        fw_ext = "ino" if board_id in XIAO_BOARD_IDS else "py"
        zf.writestr(f"Electronics/firmware.{fw_ext}", str(project.get("code") or "// Firmware\n"))
        zf.writestr("Documentation/ASSEMBLY_AND_BRINGUP.md", guide_md)
        zf.writestr("Documentation/mounting_template_1to1.svg", template_svg)
        if mesh is not None:
            mat_id = cad_doc["material_id"]
            zf.writestr(f"3D_Printing/{safe_name}_{mat_id}.3mf", _export_3mf_bytes(mesh, safe_name))
            zf.writestr(f"3D_Printing/{safe_name}_{mat_id}.stl", bytes(mesh.export(file_type="stl")))

            if cad_doc.get("split_lid_enabled") and hasattr(cad_kernel, "export_split_lid_parts"):
                try:
                    parts = cad_kernel.export_split_lid_parts(cad_doc, board_id=board_id)
                    if isinstance(parts, dict):
                        if parts.get("base_stl"):
                            zf.writestr("3D_Printing/enclosure_base.stl", bytes(parts["base_stl"]))
                        if parts.get("lid_stl"):
                            zf.writestr("3D_Printing/enclosure_lid.stl", bytes(parts["lid_stl"]))
                except Exception as exc:
                    sys.stderr.write(f"[prototype_pack] Split-lid STL export warning: {exc}\n")

            if hasattr(cad_kernel, "export_cad_step_bytes"):
                try:
                    step_bytes = cad_kernel.export_cad_step_bytes(cad_doc, board_id=board_id)
                    if step_bytes:
                        zf.writestr("3D_Printing/enclosure.step", bytes(step_bytes))
                except Exception as exc:
                    sys.stderr.write(f"[prototype_pack] STEP export skipped: {exc}\n")

        try:
            from src.microbit.pcb_exporter import export_gerbers_zip, export_kicad_pcb

            gerber_bytes, _ = export_gerbers_zip(project)
            kicad_txt, _ = export_kicad_pcb(project)
            zf.writestr("PCB_Fabrication/gerbers_jlcpcb.zip", gerber_bytes)
            zf.writestr("PCB_Fabrication/carrier_board.kicad_pcb", kicad_txt)
        except Exception as exc:
            sys.stderr.write(f"[prototype_pack] PCB fabrication export skipped: {exc}\n")

    return zbuf.getvalue(), f"{safe_name}_prototype_pack.zip"
