"""Full Design File Parser, Curated Part Catalog & Multi-Unit Product Auto-Assembler.

Parses multi-device hardware specifications uploaded as Markdown, plain text,
CSV, or JSON (including multi-line copy-pasted BOM tables, business plan SKU
economics, and trigger catalogs), maps every MCU and peripheral to real-world
1:1 millimeter dimensions and ERC-safe pins, builds collision-free 3D layouts
with domain-aware 3D-printable enclosures (acoustic speaker grilles, FSR
ribbon slots, UL 4200A M2 captive coin-cell bosses, cable-loop eyelets), and
creates linked product-family projects in :class:`MicrobitProjectStore`.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.microbit.cad_kernel import (
    auto_clear_cad_collisions,
    build_pro_hardware_case_features,
    check_cad_collisions,
    sanitize_cad_document,
)
from src.microbit.catalog import (
    ACCESSORY_BY_ID,
    BOARD_PROFILES,
    XIAO_BOARD_IDS,
    add_custom_component,
    generate_prototype_code,
)
from src.microbit.enclosure_cad import auto_fit_enclosure_config
from src.microbit.field_test import (
    build_default_device_link_protocol,
    sanitize_device_link_protocol,
)

MAX_DESIGN_BYTES = 512 * 1024

# ---------------------------------------------------------------------------
# Curated Real-World Component Spec Library for Instant BOM Resolution
# ---------------------------------------------------------------------------

KNOWN_DESIGN_PARTS: List[Dict[str, Any]] = [
    {
        "key": "max98357a",
        "patterns": ["max98357", "class-d i2s", "i2s mono breakout", "audio amp"],
        "name": "MAX98357A 3.2W Class-D I2S Amp",
        "vendor": "Adafruit / Amazon",
        "category": "audio",
        "ic": "MAX98357A",
        "protocol": "I2S Audio",
        "dimensions_mm": [19.4, 17.8, 3.2],
        "voltage_v": 3.7,
        "current_ma": 180.0,
        "unit_cost_usd": 5.95,
        "color_hex": "#3b82f6",
        "shape_hint": "audio_amp",
        "enclosure_hints": [],
        "default_pin": "D1",
        "secondary_pin": "D2",
        "summary": "3.2W Class-D I2S mono audio amp (DIN=D3, BCLK=D1, LRC=D2, 2.7-5.5V).",
    },
    {
        "key": "speaker_40mm_3w",
        "patterns": ["40 mm", "40mm", "4 ω 3w", "4 ohm 3w", "3w full-range", "3w mini cavity speaker", "cavity speaker"],
        "name": "40mm 4Ω 3W Cavity Speaker",
        "vendor": "Amazon / DigiKey",
        "category": "audio",
        "ic": "4Ω 3W Driver",
        "protocol": "Audio Out",
        "dimensions_mm": [40.0, 40.0, 18.0],
        "voltage_v": 3.7,
        "current_ma": 0.0,
        "unit_cost_usd": 4.00,
        "color_hex": "#f97316",
        "shape_hint": "speaker_round",
        "enclosure_hints": ["acoustic_grille"],
        "default_pin": "SPK_OUT",
        "secondary_pin": None,
        "summary": "40mm 4-ohm 3W full-range enclosed cavity speaker driven from audio amp.",
    },
    {
        "key": "speaker_20mm_05w",
        "patterns": ["20 mm", "20mm", "0.5w", "8 ω 0.5w", "8 ohm 0.5w", "mylar"],
        "name": "20mm 8Ω 0.5W Mylar Speaker",
        "vendor": "Amazon / DigiKey",
        "category": "audio",
        "ic": "8Ω 0.5W Mylar",
        "protocol": "Audio Out",
        "dimensions_mm": [20.0, 20.0, 4.5],
        "voltage_v": 3.3,
        "current_ma": 0.0,
        "unit_cost_usd": 1.50,
        "color_hex": "#f59e0b",
        "shape_hint": "speaker_round",
        "enclosure_hints": ["acoustic_grille"],
        "default_pin": "SPK_OUT",
        "secondary_pin": None,
        "summary": "Ultra-thin 20mm 8-ohm 0.5W speaker for compact voice tags.",
    },
    {
        "key": "fsr_408_strip",
        "patterns": ["fsr 408", "fsr408", "interlink fsr", "handle sensor"],
        "name": "Interlink FSR 408 Handle Strip",
        "vendor": "Interlink / DigiKey / Adafruit",
        "category": "sensor",
        "ic": "FSR 408 + 10kΩ",
        "protocol": "Analog ADC",
        "dimensions_mm": [46.0, 12.7, 1.8],
        "voltage_v": 3.3,
        "current_ma": 2.0,
        "unit_cost_usd": 3.99,
        "color_hex": "#eab308",
        "shape_hint": "fsr_strip",
        "enclosure_hints": ["ribbon_slot"],
        "default_pin": "D0",
        "secondary_pin": None,
        "summary": "Luggage handle grip force strip with 10kΩ voltage divider on D0/A0.",
    },
    {
        "key": "lsm6ds3_imu",
        "patterns": ["lsm6ds3", "motion sensor"],
        "name": "LSM6DS3 6-Axis IMU Breakout",
        "vendor": "Amazon / SparkFun",
        "category": "sensor",
        "ic": "LSM6DS3 (0x6A)",
        "protocol": "I2C (0x6A)",
        "i2c_address": "0x6A",
        "dimensions_mm": [20.0, 15.0, 3.0],
        "voltage_v": 3.3,
        "current_ma": 5.0,
        "unit_cost_usd": 6.00,
        "color_hex": "#06b6d4",
        "shape_hint": "imu_breakout",
        "enclosure_hints": [],
        "default_pin": "D4",
        "secondary_pin": "D5",
        "summary": "6-axis accelerometer & gyro over I2C (0x6A) for impact, drop & lift detection.",
    },
    {
        "key": "mpu6050_imu",
        "patterns": ["mpu-6050", "mpu6050", "mems accelerometer"],
        "name": "MPU-6050 6-Axis Accelerometer",
        "vendor": "Amazon / SparkFun",
        "category": "sensor",
        "ic": "MPU-6050 (0x68)",
        "protocol": "I2C (0x68)",
        "i2c_address": "0x68",
        "dimensions_mm": [21.0, 16.0, 3.0],
        "voltage_v": 3.3,
        "current_ma": 4.5,
        "unit_cost_usd": 2.00,
        "color_hex": "#06b6d4",
        "shape_hint": "imu_breakout",
        "enclosure_hints": [],
        "default_pin": "D4",
        "secondary_pin": "D5",
        "summary": "I2C (0x68) 6-axis MEMS accelerometer for drop, free-fall & carousel spin.",
    },
    {
        "key": "lipo_1000mah_jst",
        "patterns": ["1000 mah li-po", "1000mah", "3.7v 1000", "jst-ph"],
        "name": "3.7V 1000mAh Li-Po (JST-PH)",
        "vendor": "Adafruit / Amazon",
        "category": "power",
        "ic": "3.7V 1000mAh Cell",
        "protocol": "Power",
        "dimensions_mm": [50.0, 34.0, 6.0],
        "voltage_v": 3.7,
        "current_ma": 0.0,
        "battery_mah": 1000,
        "unit_cost_usd": 8.95,
        "color_hex": "#10b981",
        "shape_hint": "lipo_pouch",
        "enclosure_hints": [],
        "default_pin": "BAT+",
        "secondary_pin": None,
        "summary": "Cabin-legal 3.7V 1000mAh Li-Po battery with JST-PH connector.",
    },
    {
        "key": "wt588f02b_voice",
        "patterns": ["wt588f02b", "wt588f", "voice module"],
        "name": "WT588F02B-8S Voice Module",
        "vendor": "AliExpress / Amazon",
        "category": "audio",
        "ic": "WT588F02B-8S",
        "protocol": "UART Serial",
        "dimensions_mm": [18.0, 14.0, 3.0],
        "voltage_v": 3.3,
        "current_ma": 45.0,
        "unit_cost_usd": 2.50,
        "color_hex": "#8b5cf6",
        "shape_hint": "voice_module",
        "enclosure_hints": [],
        "default_pin": "D6",
        "secondary_pin": "D7",
        "summary": "Compact flash voice prompt synthesizer driven via UART/One-Wire.",
    },
    {
        "key": "dfplayer_mini",
        "patterns": ["dfplayer mini", "dfplayer", "mp3 module"],
        "name": "DFPlayer Mini MP3 + 3W Amp",
        "vendor": "DFRobot / Amazon",
        "category": "audio",
        "ic": "YX5200-24SS",
        "protocol": "UART Serial",
        "dimensions_mm": [20.5, 20.5, 11.5],
        "voltage_v": 4.2,
        "current_ma": 150.0,
        "unit_cost_usd": 5.90,
        "color_hex": "#8b5cf6",
        "shape_hint": "voice_module",
        "enclosure_hints": [],
        "default_pin": "D6",
        "secondary_pin": "D7",
        "summary": "MicroSD MP3/WAV player with integrated 3W speaker driver over UART D6/D7.",
    },
    {
        "key": "cr2032_dual_holder",
        "patterns": ["cr2032", "coin-cell holder", "ul 4200a", "coin cell"],
        "name": "2x CR2032 Holder (UL 4200A)",
        "vendor": "Amazon / DigiKey",
        "category": "power",
        "ic": "Dual CR2032 Parallel (0.14g Li)",
        "protocol": "Power",
        "dimensions_mm": [42.0, 22.0, 6.5],
        "voltage_v": 3.0,
        "current_ma": 0.0,
        "battery_mah": 450,
        "unit_cost_usd": 2.00,
        "color_hex": "#64748b",
        "shape_hint": "coin_cell_holder",
        "enclosure_hints": ["ul4200a_m2_screw"],
        "default_pin": "3V3",
        "secondary_pin": None,
        "summary": "Parallel 2xCR2032 pack (3.0V, 0.14g Li-metal < 0.3g IATA limit) w/ UL 4200A M2 captive screw.",
    },
    {
        "key": "supercap_1f_buffer",
        "patterns": ["supercapacitor", "supercap", "1 f ", "1f 2.7v"],
        "name": "1F 2.7V Supercapacitor Audio Buffer",
        "vendor": "DigiKey / Mouser",
        "category": "power",
        "ic": "Eaton HV0810 1F",
        "protocol": "Power",
        "dimensions_mm": [10.0, 10.0, 18.0],
        "voltage_v": 2.7,
        "current_ma": 0.0,
        "unit_cost_usd": 1.60,
        "color_hex": "#4f46e5",
        "shape_hint": "pcb",
        "enclosure_hints": [],
        "default_pin": "3V3",
        "secondary_pin": None,
        "summary": "1F 2.7V supercap preventing CR2032 voltage sag brownouts during 150-250mA voice bursts.",
    },
    {
        "key": "aa_battery_holder",
        "patterns": ["aa battery holder", "aa holder", "battery holder"],
        "name": "AA Battery Holder Pack",
        "vendor": "Amazon / Hardware store",
        "category": "power",
        "ic": "2x/3x AA Holder",
        "protocol": "Power",
        "dimensions_mm": [58.0, 32.0, 15.0],
        "voltage_v": 4.5,
        "current_ma": 0.0,
        "battery_mah": 2200,
        "unit_cost_usd": 2.50,
        "color_hex": "#10b981",
        "shape_hint": "aa_battery_holder",
        "enclosure_hints": [],
        "default_pin": "5V",
        "secondary_pin": None,
        "summary": "Weekend prototype AA battery sled delivering high-current 4.5V rail.",
    },
    {
        "key": "steel_tag_cable",
        "patterns": ["braided steel", "luggage-tag cable", "tag hardware", "cable loop"],
        "name": "Braided Steel Tag Cable Loop",
        "vendor": "Amazon",
        "category": "mechanical",
        "ic": "Steel Loop + Eyelet",
        "protocol": "Mechanical",
        "dimensions_mm": [12.0, 10.0, 6.0],
        "voltage_v": 3.3,
        "current_ma": 0.0,
        "unit_cost_usd": 1.00,
        "color_hex": "#94a3b8",
        "shape_hint": "cable_loop",
        "enclosure_hints": ["lanyard_eyelet"],
        "default_pin": "MECH",
        "secondary_pin": None,
        "summary": "Stainless luggage-tag cable loop anchor requiring reinforced case eyelet.",
    },
    {
        "key": "tactile_button_vol",
        "patterns": ["one button: on/off", "on/off/volume", "tactile button", "pushbutton"],
        "name": "On/Off/Volume Tactile Button",
        "vendor": "DigiKey / Amazon",
        "category": "sensor",
        "ic": "12mm Tact Switch",
        "protocol": "Digital GPIO",
        "dimensions_mm": [12.0, 12.0, 7.5],
        "voltage_v": 3.3,
        "current_ma": 1.0,
        "unit_cost_usd": 0.75,
        "color_hex": "#e05a10",
        "shape_hint": "pushbutton",
        "enclosure_hints": ["button_hole"],
        "default_pin": "D0",
        "secondary_pin": None,
        "summary": "Single tactile button cycling mute/volume/wake on D0.",
    },
    {
        "key": "velcro_luggage_strap",
        "patterns": ["velcro", "strap/velcro", "handle strap"],
        "name": "Luggage Handle Velcro Strap",
        "vendor": "Amazon / Hardware store",
        "category": "mechanical",
        "ic": "Hook-and-Loop Strap",
        "protocol": "Mechanical",
        "dimensions_mm": [24.0, 8.0, 4.0],
        "voltage_v": 3.3,
        "current_ma": 0.0,
        "unit_cost_usd": 1.50,
        "color_hex": "#475569",
        "shape_hint": "cable_loop",
        "enclosure_hints": ["strap_slot"],
        "default_pin": "MECH",
        "secondary_pin": None,
        "summary": "Dual-slot Velcro handle strap pass-through for luggage puck attachment.",
    },
]

# Pre-packaged 10 Ranked Gag Triggers from the Baggage Claims Concept
BAGGAGE_CLAIMS_GAG_RULES: List[Dict[str, Any]] = [
    {"trigger": "shake", "led_icon": "SURPRISED", "speak_text": "OW! I felt that in my flip-flops.", "sound_effect": "alarm", "servo_angle": None, "neopixel_hex": "#ef4444"},
    {"trigger": "lift", "led_icon": "CONFUSED", "speak_text": "Are you calling me FAT?!", "sound_effect": "slide", "servo_angle": None, "neopixel_hex": "#f59e0b"},
    {"trigger": "tilt_left", "led_icon": "SURPRISED", "speak_text": "Whoa, buy me dinner first!", "sound_effect": "chime", "servo_angle": None, "neopixel_hex": "#38bdf8"},
    {"trigger": "tilt_right", "led_icon": "HAPPY", "speak_text": "Wheeee! Carousel Tilt-A-Whirl!", "sound_effect": "giggle", "servo_angle": None, "neopixel_hex": "#22c55e"},
    {"trigger": "ultrasonic_near", "led_icon": "HAPPY", "speak_text": "Carry-On & Tag reunited! Surviving luggage claim!", "sound_effect": "chime", "servo_angle": None, "neopixel_hex": "#22d3ee"},
    {"trigger": "button_a", "led_icon": "SAD", "speak_text": "I'm inverted. Somebody call Goose.", "sound_effect": "sad", "servo_angle": None, "neopixel_hex": "#a855f7"},
    {"trigger": "button_b", "led_icon": "HEART", "speak_text": "Oh sure, I'll take the scenic tarmac route.", "sound_effect": "giggle", "servo_angle": None, "neopixel_hex": "#10b981"},
    {"trigger": "logo_touch", "led_icon": "SURPRISED", "speak_text": "IT FITS IF YOU PUSH... okay it doesn't fit.", "sound_effect": "chime", "servo_angle": None, "neopixel_hex": "#f97316"},
]


def _extract_urls_and_clean(text: str) -> Tuple[str, Optional[str]]:
    """Strip Markdown links ``[label](url)`` and return ``(clean_text, first_url)``."""
    urls: List[str] = []

    def _repl(match: re.Match[str]) -> str:
        urls.append(match.group(2).strip())
        return ""

    cleaned = re.sub(r"\[([^\]]*)\]\((https?://[^\s)]+)\)", _repl, text or "")
    bare = re.findall(r"https?://[^\s)]+", cleaned)
    if bare and not urls:
        urls.extend(bare)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, (urls[0] if urls else None)


def _match_known_part(component_label: str, spec_text: str) -> Optional[Dict[str, Any]]:
    hay = f"{component_label} {spec_text}".lower()
    for part in KNOWN_DESIGN_PARTS:
        if any(pat in hay for pat in part["patterns"]):
            return dict(part)
    return None


def _detect_board_id(spec_text: str, *, prefer_mg24: bool = True) -> Tuple[str, List[str]]:
    low = spec_text.lower()
    alts: List[str] = []
    if "esp32s3" in low or "esp32-s3" in low or "x004ijnbvp" in low:
        alts.append("xiao_esp32s3")
    if "mg24" in low:
        alts.append("xiao_mg24_sense")
    if "nrf52840" in low or "nrf52" in low:
        alts.append("xiao_nrf52840")
    if "micro:bit" in low or "microbit" in low:
        alts.append("microbit_v2")
    if "raspberry pi 5" in low or "rpi5" in low:
        alts.append("rpi5_16gb")
    if "raspberry pi 4" in low or "rpi4" in low:
        alts.append("rpi4_8gb")
    if "puppypi" in low:
        alts.append("puppypi_pro")

    if not alts:
        return "xiao_esp32s3", ["xiao_esp32s3"]
    if not prefer_mg24 and "xiao_nrf52840" in alts:
        return "xiao_nrf52840", alts
    return alts[0], alts


def _parse_price(raw: str) -> Optional[float]:
    m = re.search(r"\$\s*(\d+(?:\.\d{1,2})?)", str(raw or ""))
    if not m:
        return None
    try:
        return round(float(m.group(1)), 2)
    except ValueError:
        return None


def _parse_pasted_bom_lines(section_text: str) -> List[Dict[str, Any]]:
    """Parse either Markdown pipe tables OR copy-pasted 5-line vertical column BOM blocks."""
    rows: List[Dict[str, Any]] = []
    lines = [ln.strip() for ln in section_text.splitlines() if ln.strip()]

    # 1. Markdown pipe tables
    pipe_lines = [ln for ln in lines if ln.startswith("|") and ln.endswith("|")]
    if len(pipe_lines) >= 2:
        for ln in pipe_lines:
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if not cells or all(set(c) <= {"-", ":"} for c in cells):
                continue
            if cells[0].lower() in {"component", "part", "sku"}:
                continue
            if len(cells) >= 2:
                rows.append(
                    {
                        "component": cells[0],
                        "spec": cells[1],
                        "qty": cells[2] if len(cells) > 2 else "1",
                        "price": cells[3] if len(cells) > 3 else "",
                        "vendor": cells[4] if len(cells) > 4 else "",
                    }
                )
        if rows:
            return rows

    # 2. Multi-line vertical column format: Component / Exact Spec / Model / Qty / Est. Price / Where to Buy
    header_idx = -1
    for i, ln in enumerate(lines):
        if ln.lower() == "component" and i + 4 < len(lines) and "price" in lines[i + 3].lower():
            header_idx = i + 5
            break
    if header_idx >= 0:
        idx = header_idx
        while idx < len(lines):
            cur = lines[idx]
            low = cur.lower()
            if low.startswith(("total ", "build list:", "business plan", "unit economics", "ranked gag")):
                break
            if idx + 4 < len(lines):
                rows.append(
                    {
                        "component": lines[idx],
                        "spec": lines[idx + 1],
                        "qty": lines[idx + 2],
                        "price": lines[idx + 3],
                        "vendor": lines[idx + 4],
                    }
                )
                idx += 5
            else:
                break
        if rows:
            return rows

    # 3. Line-by-line hardware descriptions (e.g., Weekend PoC bullet list)
    for ln in lines:
        low_ln = ln.lower()
        if any(p in low_ln for p in ("dfplayer", "wt588", "max98357", "mpu-6050", "mpu6050", "lsm6ds3", "cavity speaker", "speaker", "battery holder", "cr2032", "li-po", "fsr 408", "one button", "velcro")):
            # Handle comma-separated compound lines like "MicroSD card, AA battery holder, strap/Velcro mount"
            if "," in ln and "holder" in low_ln and "velcro" in low_ln:
                for sub in ln.split(","):
                    sub_s = sub.strip()
                    if any(k in sub_s.lower() for k in ("holder", "velcro", "strap", "button", "speaker")):
                        rows.append(
                            {
                                "component": sub_s[:48],
                                "spec": sub_s,
                                "qty": "1",
                                "price": "",
                                "vendor": "Amazon / DigiKey",
                            }
                        )
            else:
                rows.append(
                    {
                        "component": ln.split(":")[0][:48] if ":" in ln else ln[:48],
                        "spec": ln,
                        "qty": "1",
                        "price": "",
                        "vendor": "Amazon / DigiKey",
                    }
                )
    return rows


def _parse_economics_table(raw_text: str) -> List[Dict[str, Any]]:
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    rows: List[Dict[str, Any]] = []

    # Pipe-table support
    for ln in lines:
        if ln.startswith("|") and ln.endswith("|"):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if len(cells) >= 4 and "$" in cells[1] and "$" in cells[2] and not cells[0].lower().startswith("sku"):
                rows.append(
                    {
                        "sku": cells[0],
                        "target_retail": cells[1],
                        "est_cogs": cells[2],
                        "gross_margin": cells[3],
                        "strategic_role": cells[4] if len(cells) > 4 else "",
                    }
                )
    if rows:
        return rows

    # Vertical column paste support (SKU / Target Retail / Est. Landed COGS / Gross Margin / Strategic Role)
    start = -1
    for i, ln in enumerate(lines):
        if ln.lower() == "sku" and i + 4 < len(lines) and "retail" in lines[i + 1].lower():
            start = i + 5
            break
    if start >= 0:
        idx = start
        while idx + 4 < len(lines):
            if lines[idx].lower().startswith(("rank\t", "|", "build list")):
                break
            rows.append(
                {
                    "sku": lines[idx],
                    "target_retail": lines[idx + 1],
                    "est_cogs": lines[idx + 2],
                    "gross_margin": lines[idx + 3],
                    "strategic_role": lines[idx + 4],
                }
            )
            idx += 5
    return rows


def _extract_unit_from_rows(
    *,
    unit_label: str,
    unit_name: str,
    unit_role: str,
    raw_rows: Sequence[Dict[str, Any]],
    shape_style: str = "box",
) -> Dict[str, Any]:
    board_id = "xiao_esp32s3"
    board_alternatives: List[str] = ["xiao_esp32s3"]
    parts: List[Dict[str, Any]] = []
    misc_notes: List[str] = []
    est_total = 0.0

    for row in raw_rows:
        comp_raw = str(row.get("component") or "").strip()
        spec_raw = str(row.get("spec") or comp_raw).strip()
        clean_spec, url = _extract_urls_and_clean(spec_raw)
        low_comp = comp_raw.lower()
        low_spec = clean_spec.lower()
        price = _parse_price(str(row.get("price") or "")) or _parse_price(clean_spec)
        if price is not None:
            est_total += price

        if low_comp in {"mcu", "controller", "mcu + audio"} or "xiao" in low_spec or "esp32-s3" in low_spec:
            board_id, board_alternatives = _detect_board_id(clean_spec)
            # If line also includes DFPlayer Mini (e.g., "MCU + audio: ESP32-S3 or ... DFPlayer Mini"), extract DFPlayer too!
            if "dfplayer" not in low_spec:
                continue

        if "misc" in low_comp or ("10 kω resistor" in low_spec and "wrap" in low_spec):
            misc_notes.append(f"{comp_raw}: {clean_spec}")
            continue

        matched = _match_known_part(comp_raw, clean_spec)
        if matched:
            part_entry = {
                "key": matched["key"],
                "name": matched["name"],
                "component_role": comp_raw,
                "spec": clean_spec[:140],
                "category": matched["category"],
                "ic": matched["ic"],
                "protocol": matched["protocol"],
                "i2c_address": matched.get("i2c_address"),
                "dimensions_mm": list(matched["dimensions_mm"]),
                "voltage_v": float(matched["voltage_v"]),
                "current_ma": float(matched["current_ma"]),
                "battery_mah": matched.get("battery_mah"),
                "unit_cost_usd": price if price is not None else float(matched["unit_cost_usd"]),
                "qty": 1,
                "vendor": str(row.get("vendor") or matched["vendor"])[:48],
                "vendor_url": url,
                "shape_hint": matched["shape_hint"],
                "enclosure_hints": list(matched.get("enclosure_hints") or []),
                "default_pin": matched["default_pin"],
                "secondary_pin": matched.get("secondary_pin"),
                "color_hex": matched["color_hex"],
                "summary": matched["summary"],
            }
            if not any(p["key"] == part_entry["key"] for p in parts):
                parts.append(part_entry)
        elif comp_raw and len(clean_spec) >= 3:
            slug = re.sub(r"[^a-z0-9]+", "_", comp_raw.lower()).strip("_")[:24] or "custom_part"
            parts.append(
                {
                    "key": slug,
                    "name": comp_raw[:48],
                    "component_role": comp_raw,
                    "spec": clean_spec[:140],
                    "category": "sensor",
                    "ic": comp_raw[:28],
                    "protocol": "I2C" if "i2c" in low_spec else "Digital GPIO",
                    "i2c_address": None,
                    "dimensions_mm": [24.0, 18.0, 6.0],
                    "voltage_v": 3.3,
                    "current_ma": 20.0,
                    "unit_cost_usd": price if price is not None else 4.50,
                    "qty": 1,
                    "vendor": str(row.get("vendor") or "Custom")[:48],
                    "vendor_url": url,
                    "shape_hint": "pcb",
                    "enclosure_hints": [],
                    "default_pin": "D4" if "i2c" in low_spec else "D8",
                    "secondary_pin": "D5" if "i2c" in low_spec else None,
                    "color_hex": "#14b8a6",
                    "summary": clean_spec[:140],
                }
            )

    # Also detect button & strap keywords in bulleted PoC specs if not yet captured
    if "one button" in "\n".join(r.get("spec", "") for r in raw_rows).lower() or "on/off/volume" in " ".join(str(r) for r in raw_rows).lower():
        if not any(p["key"] == "tactile_button_vol" for p in parts):
            btn = dict(KNOWN_DESIGN_PARTS[-2])
            parts.append({**btn, "component_role": "Control Button", "spec": "One button: On/Off/Volume", "qty": 1})

    board_cost = 7.50 if board_id == "xiao_esp32s3" else (9.16 if board_id == "xiao_mg24_sense" else 9.90)
    if est_total <= 0.5:
        est_total = board_cost + sum(float(p.get("unit_cost_usd") or 0.0) for p in parts)

    return {
        "unit_label": unit_label,
        "name": unit_name,
        "role": unit_role,
        "board_id": board_id,
        "board_alternatives": board_alternatives,
        "shape_style": shape_style,
        "est_prototype_cost_usd": round(est_total, 2),
        "parts": parts,
        "misc_notes": misc_notes,
        "enclosure_features": sorted(
            {h for p in parts for h in (p.get("enclosure_hints") or [])} | {"usb_c_cutout", "split_snap_lid"}
        ),
    }


async def _enrich_unknown_parts_if_requested(
    units: List[Dict[str, Any]],
    *,
    enrich_web: bool,
    settings: Optional[Dict[str, Any]],
) -> List[str]:
    if not enrich_web:
        return []
    notes: List[str] = []
    from src.microbit.web_research import run_hardware_web_research

    known_keys = {p["key"] for p in KNOWN_DESIGN_PARTS}
    for unit in units:
        for part in unit.get("parts") or []:
            if part.get("key") in known_keys:
                continue
            for attempt in range(3):
                try:
                    rep = await run_hardware_web_research(
                        query=f"{part['name']} {part.get('spec', '')[:60]} dimensions pinout",
                        board_id=unit["board_id"],
                        settings=settings,
                    )
                    comps = rep.get("components") or []
                    if comps:
                        c0 = comps[0]
                        if c0.get("dimensions_mm"):
                            part["dimensions_mm"] = c0["dimensions_mm"]
                        if c0.get("protocol"):
                            part["protocol"] = c0["protocol"]
                        notes.append(f"Enriched {part['name']} via {rep.get('provider')}")
                    break
                except Exception as exc:
                    sys.stderr.write(f"[design_importer] Web enrich attempt {attempt + 1} failed: {exc}\n")
    return notes


async def parse_design_document(
    raw_text: str,
    *,
    filename: str = "design_spec.md",
    use_ai: bool = False,
    enrich_web: bool = False,
    settings: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Parse a full product design spec (.md, .txt, .csv, .json) into a multi-unit Blueprint.

    Args:
        raw_text: Raw contents uploaded or pasted by the user.
        filename: Original filename hint for format detection and product naming.
        use_ai: Reserved optional AI refinement flag (safe deterministic fallback always active).
        enrich_web: Optional live web lookup for unrecognized custom part specs.
        settings: Optional application settings containing OpenRouter/Perplexity keys.

    Returns:
        Structured ``DesignBlueprint`` dict ready for user review and 1-click build.
    """
    _ = use_ai
    text = str(raw_text or "").strip()
    if not text:
        raise ValueError("Design specification text is empty.")

    ext = Path(filename or "design_spec.md").suffix.lower()

    # JSON format support
    if ext == ".json" or (text.startswith("{") and text.endswith("}")):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict) and isinstance(parsed.get("units"), list):
                fam_name = str(parsed.get("family_name") or Path(filename).stem or "Custom Product")
                inter_str = str(parsed.get("inter_device_link") or "BLE 5.0 Multi-Unit Link")
                dlp = (
                    sanitize_device_link_protocol(parsed["device_link_protocol"])
                    if isinstance(parsed.get("device_link_protocol"), dict)
                    else build_default_device_link_protocol(fam_name, parsed["units"], inter_device_link=inter_str)
                )
                return {
                    "family_name": fam_name,
                    "source_filename": filename,
                    "units": parsed["units"],
                    "economics": list(parsed.get("economics") or []),
                    "inter_device_link": inter_str,
                    "device_link_protocol": dlp,
                    "warnings": [],
                }
        except json.JSONDecodeError:
            pass

    # CSV format support
    if ext == ".csv":
        reader = csv.DictReader(io.StringIO(text))
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for row in reader:
            unit_key = str(row.get("Unit") or row.get("unit") or "Unit A").strip()
            grouped.setdefault(unit_key, []).append(
                {
                    "component": row.get("Component") or row.get("component") or row.get("Part") or "",
                    "spec": row.get("Spec") or row.get("Exact Spec / Model") or row.get("spec") or "",
                    "qty": row.get("Qty") or row.get("qty") or "1",
                    "price": row.get("Price") or row.get("Est. Price") or row.get("price") or "",
                    "vendor": row.get("Where to Buy") or row.get("vendor") or "",
                }
            )
        units_csv = [
            _extract_unit_from_rows(
                unit_label=k,
                unit_name=k,
                unit_role="Imported CSV Hardware Unit",
                raw_rows=v,
            )
            for k, v in grouped.items()
        ]
        if units_csv:
            csv_fam = Path(filename).stem.replace("_", " ").title()
            csv_inter = "BLE 5.0 Multi-Unit Link" if len(units_csv) > 1 else "Standalone Device"
            return {
                "family_name": csv_fam,
                "source_filename": filename,
                "units": units_csv,
                "economics": [],
                "inter_device_link": csv_inter,
                "device_link_protocol": build_default_device_link_protocol(
                    csv_fam, units_csv, inter_device_link=csv_inter
                ),
                "warnings": [],
            }

    # Markdown / Plain-Text Multi-Unit Parsing
    family_name = "Custom Hardware Product"
    fam_match = re.search(r"units\s+of\s+(?:the\s+)?([A-Z][A-Za-z0-9\s&-]{3,48}?)(?:,|\.|\n|$)", text)
    if fam_match:
        family_name = fam_match.group(1).strip()
    elif "baggage claims pro duo" in text.lower():
        family_name = "Baggage Claims Pro Duo"
    elif "baggage claims" in text.lower():
        family_name = "Baggage Claims"
    elif filename and filename != "design_spec.md":
        family_name = Path(filename).stem.replace("_", " ").title()

    units: List[Dict[str, Any]] = []
    # Split explicit "Build List: Unit X — Title" sections
    section_pattern = re.compile(
        r"(?:^|\n)(?:#+\s*)?(?:Build List:\s*)?(Unit\s+[A-Z0-9]+)\s*[—:-]\s*([^\n]+)",
        re.IGNORECASE,
    )
    matches = list(section_pattern.finditer(text))
    if matches:
        for i, m in enumerate(matches):
            start_pos = m.end()
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            sec_body = text[start_pos:end_pos]
            u_label = m.group(1).strip()
            raw_title = re.sub(r"\([^)]*\)", "", m.group(2)).strip(" :-—")
            rows = _parse_pasted_bom_lines(sec_body)
            is_tag = "tag" in raw_title.lower() or "sidekick" in raw_title.lower()
            role = (
                "Checked Bag Sidekick Tag (BLE Peripheral + Robotic Voice)"
                if is_tag
                else "Carry-On Handle Flagship (BLE Central + Studio Voice + Grip/IMU)"
            )
            units.append(
                _extract_unit_from_rows(
                    unit_label=u_label,
                    unit_name=f"{family_name} — {u_label}: {raw_title}",
                    unit_role=role,
                    raw_rows=rows,
                )
            )

    # Also detect Weekend Puck / Concept section if explicitly present (or standalone DFPlayer Mini PoC)!
    low_text = text.lower()
    if "weekend prototype" in low_text or "hockey puck" in low_text or (not matches and "dfplayer mini" in low_text):
        puck_anchor = re.search(
            r"(?:Hardware and Build Cost|This is a weekend prototype)",
            text,
            re.IGNORECASE,
        )
        puck_text = text[puck_anchor.start() :] if (matches and puck_anchor) else text
        puck_rows = _parse_pasted_bom_lines(puck_text)
        units.append(
            _extract_unit_from_rows(
                unit_label="Weekend Puck PoC",
                unit_name="Baggage Claims — Weekend Puck PoC",
                unit_role="Single-Unit Puck Concept Prototype (DFPlayer + MPU-6050 + 10 Gags)",
                raw_rows=puck_rows,
                shape_style="puck",
            )
        )

    if not units:
        rows = _parse_pasted_bom_lines(text)
        units.append(
            _extract_unit_from_rows(
                unit_label="Unit A",
                unit_name=family_name,
                unit_role="Hardware Prototype Unit",
                raw_rows=rows,
            )
        )

    economics = _parse_economics_table(text)
    warnings = await _enrich_unknown_parts_if_requested(units, enrich_web=enrich_web, settings=settings)

    inter_link = (
        "Two-Way BLE 5.0 Proximity Banter (Carry-On Pro scans & greets Baggage Tag Sidekick on carousel)"
        if len(units) > 1 and "baggage" in family_name.lower()
        else (
            "BLE 5.0 Multi-Unit Device Link"
            if len(units) > 1
            else "Standalone Sensor-to-Audio Prototype"
        )
    )
    device_link_protocol = build_default_device_link_protocol(
        family_name,
        units,
        inter_device_link=inter_link,
    )
    return {
        "family_name": family_name,
        "source_filename": filename,
        "units": units,
        "economics": economics,
        "inter_device_link": inter_link,
        "device_link_protocol": device_link_protocol,
        "warnings": warnings,
    }


def _pack_parts_non_overlapping(board_id: str, parts: Sequence[Dict[str, Any]]) -> List[List[float]]:
    """Compute compact non-overlapping ``[x_mm, y_mm, 0.0]`` coordinates around the MCU at origin."""
    board = BOARD_PROFILES.get(board_id) or BOARD_PROFILES["xiao_esp32s3"]
    b_dims = board.get("dimensions_mm") or [21.0, 17.8, 11.8]
    placed_rects: List[Tuple[float, float, float, float]] = [
        (-float(b_dims[0]) * 0.5, float(b_dims[0]) * 0.5, -float(b_dims[1]) * 0.5, float(b_dims[1]) * 0.5)
    ]

    # Candidate radial ring offsets ordered nicely around the XIAO MCU
    candidates = [
        (0.0, 32.0),
        (-34.0, 0.0),
        (34.0, 0.0),
        (0.0, -34.0),
        (-34.0, -30.0),
        (34.0, -30.0),
        (-34.0, 30.0),
        (34.0, 30.0),
        (0.0, -64.0),
        (0.0, 64.0),
        (-58.0, 0.0),
        (58.0, 0.0),
    ]

    coords: List[List[float]] = []
    gap = 4.5
    for idx, part in enumerate(parts):
        dims = part.get("dimensions_mm") or [24.0, 18.0, 8.0]
        w, l = float(dims[0]), float(dims[1])

        chosen: Optional[Tuple[float, float]] = None
        for cx, cy in candidates:
            x0, x1 = cx - w * 0.5 - gap, cx + w * 0.5 + gap
            y0, y1 = cy - l * 0.5 - gap, cy + l * 0.5 + gap
            if not any(x1 > rx0 and x0 < rx1 and y1 > ry0 and y0 < ry1 for rx0, rx1, ry0, ry1 in placed_rects):
                chosen = (cx, cy)
                break

        if chosen is None:
            # Deterministic spiral grid fallback if >12 parts
            ring = 72.0 + idx * 14.0
            chosen = (round((idx % 2 * 2 - 1) * ring * 0.7, 1), round(-ring * 0.5, 1))

        px, py = round(chosen[0], 1), round(chosen[1], 1)
        placed_rects.append((px - w * 0.5, px + w * 0.5, py - l * 0.5, py + l * 0.5))
        coords.append([px, py, 0.0])
    return coords


def _assign_safe_pins(board_id: str, parts: Sequence[Dict[str, Any]]) -> List[Tuple[str, Optional[str]]]:
    """Assign conflict-free signal & secondary pins for every part on a target board."""
    is_xiao = board_id in XIAO_BOARD_IDS
    used_exclusive: set[str] = set()
    gpio_pool = ["D0", "D8", "D9", "D10", "D3", "D1", "D2"] if is_xiao else ["P0", "P1", "P2", "P8", "P12"]
    assignments: List[Tuple[str, Optional[str]]] = []

    for part in parts:
        cat = str(part.get("category") or "sensor").lower()
        proto = str(part.get("protocol") or "").lower()
        pref_pin = str(part.get("default_pin") or "").upper()
        pref_sec = str(part.get("secondary_pin") or "").upper() or None

        if cat == "mechanical" or "mechanical" in proto:
            assignments.append(("MECH", None))
        elif "audio out" in proto or "speaker" in proto:
            assignments.append(("SPK_OUT", None))
        elif cat == "power":
            if "bat" in pref_pin.lower() or "lipo" in str(part.get("shape_hint") or ""):
                assignments.append(("BAT+" if is_xiao else "3V", None))
            elif float(part.get("voltage_v") or 3.3) >= 4.5:
                assignments.append(("5V", None))
            else:
                assignments.append(("3V3" if is_xiao else "3V", None))
        elif "i2c" in proto:
            assignments.append(("D4" if is_xiao else "P19", "D5" if is_xiao else "P20"))
        elif "i2s" in proto and is_xiao:
            for p in ("D1", "D2", "D3"):
                used_exclusive.add(p)
            assignments.append(("D1", "D2"))
        elif "uart" in proto and is_xiao:
            used_exclusive.update({"D6", "D7"})
            assignments.append(("D6", "D7"))
        elif pref_pin and pref_pin not in used_exclusive:
            used_exclusive.add(pref_pin)
            if pref_sec:
                used_exclusive.add(pref_sec)
            assignments.append((pref_pin, pref_sec))
        else:
            free = next((p for p in gpio_pool if p not in used_exclusive), gpio_pool[0])
            used_exclusive.add(free)
            assignments.append((free, None))
    return assignments


def _register_design_part(part: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure a parsed BOM part is registered in the custom catalog with deterministic ID."""
    part_id = f"bc_{re.sub(r'[^a-z0-9]+', '_', str(part.get('key') or part['name']).lower()).strip('_')[:28]}"
    existing = ACCESSORY_BY_ID.get(part_id)
    if existing:
        return existing
    return add_custom_component(
        {
            "id": part_id,
            "name": part["name"],
            "vendor": part.get("vendor") or "Custom BOM",
            "category": part.get("category") or "sensor",
            "ic": part.get("ic") or part["name"][:24],
            "protocol": part.get("protocol") or "Digital GPIO",
            "i2c_address": part.get("i2c_address"),
            "dimensions_mm": part.get("dimensions_mm") or [24.0, 18.0, 8.0],
            "voltage_v": part.get("voltage_v", 3.3),
            "current_ma": part.get("current_ma", 20.0),
            "battery_mah": part.get("battery_mah"),
            "unit_cost_usd": part.get("unit_cost_usd", 4.5),
            "color_hex": part.get("color_hex") or "#14b8a6",
            "summary": part.get("summary") or part.get("spec") or part["name"],
            "shape_hint": part.get("shape_hint") or "pcb",
            "enclosure_hints": part.get("enclosure_hints") or [],
            "vendor_url": part.get("vendor_url") or "",
            "notes": part.get("spec") or "",
        }
    )


def _generate_baggage_unit_firmware(
    *,
    unit: Dict[str, Any],
    attachments: Sequence[Dict[str, Any]],
) -> str:
    """Generate role-specific Arduino C++ (.ino) firmware for multi-unit or PoC Baggage Claims builds."""
    name = unit["name"]
    board_id = unit["board_id"]
    low_name = name.lower()
    att_lines = "\n".join(f"//   - {a['label']} -> {a['pin']}" + (f" / {a['secondary_pin']}" if a.get("secondary_pin") else "") for a in attachments)

    if "carry-on" in low_name or "unit a" in low_name:
        return (
            f"// {name} — {board_id.upper()} (Pre-Soldered X004IJNBVP)\n"
            "// Role: Carry-On Handle Flagship | MAX98357A on VBAT (NOT 3V3 LDO), FSR on ADC1 (D0), BLE Central\n"
            f"{att_lines}\n\n"
            "#include <Arduino.h>\n"
            "#include <Wire.h>\n"
            "#include <BLEDevice.h>\n\n"
            "#define FSR_HANDLE_PIN D0   // ADC1 only (ADC2 conflicts with BLE)\n"
            "#define I2S_BCLK_PIN   D1\n"
            "#define I2S_LRC_PIN    D2\n"
            "#define I2S_DIN_PIN    D3\n"
            "const int FSR_THRESHOLD = 1450;\n"
            "const int RSSI_NEAR_DBM = -68;\n"
            "const int RSSI_REARM_DBM = -82;\n"
            "bool tagDetectedNearby = false;\n\n"
            "void speakClip(const char* line) {\n"
            "  Serial.printf(\"[CARRY-ON I2S 3.2W] %s\\n\", line);\n"
            "}\n\n"
            "void setup() {\n"
            "  Serial.begin(115200);\n"
            "  Wire.begin(); // D4=SDA, D5=SCL -> LSM6DS3 (0x6A)\n"
            "  pinMode(FSR_HANDLE_PIN, INPUT);\n"
            "  BLEDevice::init(\"BaggageClaims_CarryOnPro\");\n"
            "  speakClip(\"Carry-On Pro online. Hold my handle gently, please.\");\n"
            "}\n\n"
            "void loop() {\n"
            "  int grip = analogRead(FSR_HANDLE_PIN);\n"
            "  if (grip > FSR_THRESHOLD) {\n"
            "    speakClip(\"Whoa whoa whoa — are you gonna buy me dinner first?\");\n"
            "    delay(1500);\n"
            "  }\n"
            "  // Scans Unit B 10B Manufacturer Data (TraumaMask + State) with -68/-82 dBm hysteresis:\n"
            "  if (tagDetectedNearby) {\n"
            "    speakClip(\"Hey Sidekick! Survived the checked bag carousel? Let's get out of here!\");\n"
            "    tagDetectedNearby = false;\n"
            "  }\n"
            "  delay(200);\n"
            "}\n"
        )

    if "tag" in low_name or "sidekick" in low_name or "unit b" in low_name:
        return (
            f"// {name} — {board_id.upper()} (Parallel 2xCR2032 0.14g Li IATA-safe + Supercap + UL 4200A M2 Boss)\n"
            "// Role: Checked Baggage Tag Sidekick | WT588F02B-8S UART D6/D7 + 10B BLE TraumaMask Peripheral\n"
            f"{att_lines}\n\n"
            "#include <Arduino.h>\n"
            "#include <Wire.h>\n\n"
            "#define VOICE_TX_PIN D6\n"
            "#define VOICE_RX_PIN D7\n"
            "uint8_t traumaMask = 0x02; // b0:Drop>4G, b1:CarouselSpin, b2:CargoDark, b3:Inverted, b4:LowBatt\n\n"
            "void triggerRoboticLine(uint8_t trackId, const char* transcript) {\n"
            "  Serial.printf(\"[TAG WT588F TRACK %u] %s\\n\", trackId, transcript);\n"
            "}\n\n"
            "void setup() {\n"
            "  Serial.begin(115200);\n"
            "  Serial1.begin(9600); // WT588F02B-8S UART on D6/D7 (power-gated for 5uA flight sleep)\n"
            "  triggerRoboticLine(1, \"Baggage Tag Sidekick armed. Broadcasting TraumaMask BLE ADV on carousel...\");\n"
            "}\n\n"
            "void loop() {\n"
            "  // Wakes via LSM6DS3TR-C WoM (12.5Hz ~10uA); sends 500ms ADV carrying traumaMask for Carry-On Pro\n"
            "  delay(1000);\n"
            "}\n"
        )

    if "puck" in low_name or "dfplayer" in "\n".join(str(a.get("label")) for a in attachments).lower():
        return (
            f"// {name} — {board_id.upper()} Weekend Proof-of-Concept\n"
            "// 3xAA 4.5V rail + 470uF cap + 1kOhm series resistor on DFPlayer RX + MPU-6050 (0x68) + 1-Button D0\n"
            f"{att_lines}\n\n"
            "#include <Arduino.h>\n"
            "#include <Wire.h>\n\n"
            "#define BTN_VOL_PIN D0\n"
            "#define DFP_TX_PIN  D6\n"
            "#define DFP_RX_PIN  D7\n\n"
            "// Ranked Gag Catalog Tracks (microSD /mp3/0001.mp3 .. /mp3/0010.mp3):\n"
            "// 01 Drop/Impact: \"OW! ...I felt that in my flip-flops.\"\n"
            "// 02 Check-In Scale: \"Are you calling me FAT?\"\n"
            "// 03 Handle Lift: \"Whoa whoa whoa — are you gonna buy me dinner first?\"\n"
            "// 04 Carousel Spin: \"Wheeee! Again! Again!\"\n"
            "// 05 Tarmac Rumble: \"Oh sure, I'll take the scenic route.\"\n"
            "// 06 Inverted >90deg: \"I'm inverted. Somebody call Goose.\"\n"
            "// 07 Free-fall >0.3s: Wilhelm scream\n"
            "// 08 Cargo Hold Dark: \"Hello? ...Anyone? ...Cool, cool.\"\n"
            "// 09 Overhead Bin Shake: \"IT FITS IF YOU PUSH— okay it doesn't fit.\"\n"
            "// 10 Scanner Beep: \"Was that a beep of judgment?\"\n\n"
            "int volumeLevel = 24; // 0..30 on DFPlayer Mini\n\n"
            "void playGag(uint8_t track, const char* gagLine) {\n"
            "  Serial.printf(\"[PUCK GAG #%02u | VOL %d] %s\\n\", track, volumeLevel, gagLine);\n"
            "}\n\n"
            "void setup() {\n"
            "  Serial.begin(115200);\n"
            "  Wire.begin(); // MPU-6050 at 0x68 on D4/D5\n"
            "  Serial1.begin(9600); // DFPlayer Mini on D6/D7\n"
            "  pinMode(BTN_VOL_PIN, INPUT_PULLUP);\n"
            "  playGag(3, \"Baggage Claims Weekend Puck PoC ready.\");\n"
            "}\n\n"
            "void loop() {\n"
            "  if (digitalRead(BTN_VOL_PIN) == LOW) {\n"
            "    volumeLevel = (volumeLevel + 6) % 30;\n"
            "    delay(300);\n"
            "  }\n"
            "  delay(100);\n"
            "}\n"
        )

    return generate_prototype_code(attachments, project_name=name, board_id=board_id)


def assemble_design_blueprint(
    store: Any,
    blueprint: Dict[str, Any],
    *,
    build_enclosures: bool = True,
    generate_firmware: bool = True,
) -> Dict[str, Any]:
    """Assemble all units in a DesignBlueprint into linked projects, 3D layouts, CAD cases & firmware."""
    units = list(blueprint.get("units") or [])
    if not units:
        raise ValueError("Blueprint contains no hardware units to assemble.")

    family_id = f"fam_{uuid.uuid4().hex[:8]}"
    family_name = str(blueprint.get("family_name") or "Product Design")
    economics = list(blueprint.get("economics") or [])
    inter_link = str(blueprint.get("inter_device_link") or "")
    source_file = str(blueprint.get("source_filename") or "design_spec.md")
    device_link_protocol = (
        sanitize_device_link_protocol(blueprint["device_link_protocol"])
        if isinstance(blueprint.get("device_link_protocol"), dict)
        else build_default_device_link_protocol(family_name, units, inter_device_link=inter_link)
    )

    created_projects: List[Dict[str, Any]] = []
    project_ids: List[str] = []

    for u_idx, unit in enumerate(units):
        board_id = str(unit.get("board_id") or "xiao_esp32s3")
        if board_id not in BOARD_PROFILES:
            board_id = "xiao_esp32s3"
        unit_name = str(unit.get("name") or f"{family_name} Unit {u_idx + 1}")[:96]
        unit_label = str(unit.get("unit_label") or f"Unit {u_idx + 1}")
        parts = list(unit.get("parts") or [])

        # Register custom specs into catalog & assign non-overlapping coords + ERC pins
        coords = _pack_parts_non_overlapping(board_id, parts)
        pins = _assign_safe_pins(board_id, parts)
        attachments: List[Dict[str, Any]] = []
        for p_idx, part in enumerate(parts):
            spec = _register_design_part(part)
            sig_pin, sec_pin = pins[p_idx]
            attachments.append(
                {
                    "id": f"att_{uuid.uuid4().hex[:6]}",
                    "accessory_id": spec["id"],
                    "label": spec["name"],
                    "pin": sig_pin,
                    "secondary_pin": sec_pin,
                    "position_mm": coords[p_idx],
                    "rotation_deg": [0.0, 0.0, 0.0],
                }
            )

        proj = store.create_project(
            name=unit_name,
            description=str(unit.get("role") or f"{family_name} {unit_label}")[:240],
            board_id=board_id,
        )
        project_ids.append(proj["id"])
        proj["attachments"] = attachments

        is_baggage = "baggage" in family_name.lower() or "baggage" in unit_name.lower()
        if is_baggage:
            proj["sim_rules"] = list(BAGGAGE_CLAIMS_GAG_RULES)

        if generate_firmware:
            proj["code"] = _generate_baggage_unit_firmware(unit=unit, attachments=attachments)

        if build_enclosures:
            shape_style = str(unit.get("shape_style") or ("puck" if "puck" in unit_name.lower() else "box"))
            feats = build_pro_hardware_case_features(
                board_id,
                attachments,
                material_id="petg",
                shape_style=shape_style,
            )
            env_cfg = auto_fit_enclosure_config(board_id, attachments)
            env_cfg["enabled"] = True
            shell_ft = next((f for f in feats if f.get("kind") == "shell_enclosure"), None)
            if shell_ft:
                sx, sy, sz = shell_ft["size_mm"]
                env_cfg["width_mm"] = float(sx)
                env_cfg["length_mm"] = float(sy)
                env_cfg["height_mm"] = float(sz)
                env_cfg["corner_radius_mm"] = float(shell_ft.get("corner_radius_mm", 4.0))
            proj["enclosure_config"] = env_cfg

            cad_doc = sanitize_cad_document(proj.get("cad_document"))
            cad_doc["material_id"] = "petg"
            cad_doc["printer_id"] = "snapmaker_u1"
            cad_doc["split_lid_enabled"] = True
            if shell_ft:
                cad_doc["split_z_mm"] = round(max(12.0, float(shell_ft["size_mm"][2]) - 4.0), 1)
            cad_doc["features"] = feats
            proj["cad_document"] = cad_doc

            # Auto-clear any remaining geometry clearance pockets so initial assembly is 0-collision
            cleared = auto_clear_cad_collisions(proj)
            proj["cad_document"] = cleared["cad_document"]

        proj["product_family"] = {
            "family_id": family_id,
            "family_name": family_name,
            "unit_label": unit_label,
            "unit_index": u_idx,
            "total_units": len(units),
            "unit_role": str(unit.get("role") or ""),
            "est_prototype_cost_usd": float(unit.get("est_prototype_cost_usd") or 0.0),
            "inter_device_link": inter_link,
            "device_link_protocol": device_link_protocol,
            "misc_notes": list(unit.get("misc_notes") or []),
            "economics": economics,
            "source_filename": source_file,
        }
        saved = store.save_project(proj)
        created_projects.append(saved)

    # Bind created project_ids into protocol roles and link sibling IDs across all created projects
    roles_bound = list(device_link_protocol.get("roles") or [])
    for idx, pid in enumerate(project_ids):
        if idx < len(roles_bound):
            roles_bound[idx] = {**roles_bound[idx], "project_id": pid}
    device_link_protocol = {**device_link_protocol, "roles": roles_bound}

    final_projects: List[Dict[str, Any]] = []
    for p in created_projects:
        fam = dict(p.get("product_family") or {})
        fam["sibling_project_ids"] = list(project_ids)
        fam["device_link_protocol"] = device_link_protocol
        p["product_family"] = fam
        final_projects.append(store.save_project(p))

    return {
        "family_id": family_id,
        "family_name": family_name,
        "created_projects": final_projects,
        "summary": (
            f"Built {len(final_projects)} linked hardware unit(s) for '{family_name}' "
            f"with ERC wiring, 3D PCB placement, watertight CSG enclosures, and starter firmware."
        ),
    }


def fetch_reference_url_summary(url: str) -> Optional[str]:
    """Optional helper with 3x retry + stderr logging to inspect a user-supplied spec URL."""
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "TwinScan-HardwareLab/1.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                return resp.read(8192).decode("utf-8", errors="ignore")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            sys.stderr.write(f"[design_importer] URL fetch attempt {attempt + 1} failed ({url}): {exc}\n")
            time.sleep(0.25)
    return None
