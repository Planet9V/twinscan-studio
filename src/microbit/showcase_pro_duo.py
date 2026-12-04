"""Canonical Baggage Claims Pro Duo (Unit A + Unit B) showcase definition & workspace provisioner."""

from __future__ import annotations

import copy
import hashlib
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.microbit import cad_kernel
from src.microbit.catalog import ACCESSORY_BY_ID, add_custom_component
from src.microbit.enclosure_cad import sanitize_enclosure_config

SHOWCASE_ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "showcase"
UNIT_A_MESH_ID = "cad_pro_duo_unit_a_v2"
UNIT_B_MESH_ID = "cad_pro_duo_unit_b_v2"
UNIT_A_MESH_FILENAME = "carryon_pro_pod.stl"
UNIT_B_MESH_FILENAME = "revd_heritage_tag.stl"

_BUNDLED_STLS: Dict[str, tuple[str, str]] = {
    UNIT_A_MESH_ID: (UNIT_A_MESH_FILENAME, UNIT_A_MESH_FILENAME),
    UNIT_B_MESH_ID: (UNIT_B_MESH_FILENAME, UNIT_B_MESH_FILENAME),
    # Historical local golden IDs mapped to the exact same watertight showcase STLs for backward compatibility
    "cad_e782621426": (UNIT_A_MESH_FILENAME, UNIT_A_MESH_FILENAME),
    "cad_2b0213e313": (UNIT_B_MESH_FILENAME, UNIT_B_MESH_FILENAME),
}

SHOWCASE_CUSTOM_COMPONENTS: List[Dict[str, Any]] = [
    {
        "id": "bc_fsr_408_strip",
        "name": "Interlink FSR 408 Handle Strip",
        "vendor": "Amazon / DigiKey",
        "category": "sensor",
        "color_hex": "#eab308",
        "ic": "FSR 408 + 10kΩ",
        "protocol": "Analog ADC",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 2.0,
        "unit_cost_usd": 3.99,
        "allowed_signal_pins": ["P0", "P1", "P2", "P8", "P12", "D0", "D1", "D2", "D3", "D8", "D9", "D10", "GPIO17", "GPIO18", "GPIO27", "IO_1", "IO_2"],
        "default_pin": "P0",
        "secondary_pin": None,
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "D0", "secondary_pin": None}, "xiao_mg24_sense": {"pin": "D0", "secondary_pin": None}, "xiao_nrf52840": {"pin": "D0", "secondary_pin": None}, "microbit_v2": {"pin": "P0", "secondary_pin": None}},
        "needs_power": True,
        "power_note": "3.3V / ~2 mA component.",
        "how_it_works": "Force-sensing resistor handle grip strip with 10kΩ divider on D0/A0.",
        "wires": [{"from": "SIG", "to_role": "signal", "color": "#eab308"}, {"from": "VCC (3.3V)", "to_role": "3V", "color": "#ef4444"}, {"from": "GND", "to_role": "GND", "color": "#334155"}],
        "summary": "Luggage handle grip force strip with 10kΩ voltage divider on D0/A0.",
        "dimensions_mm": [46.0, 12.7, 1.8],
        "mass_g": 1.3,
        "mounting_holes_mm": [[-18.4, -5.1, 2.5], [18.4, -5.1, 2.5], [-18.4, 5.1, 2.5], [18.4, 5.1, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 36.8, "h_mm": 10.2},
        "svg_icon_kind": "fsr_strip",
        "shape_hint": "fsr_strip",
        "enclosure_hints": ["ribbon_slot"],
        "notes": "Luggage handle grip FSR strip on D0",
    },
    {
        "id": "bc_max98357a",
        "name": "MAX98357A 3.2W Class-D I2S Amp",
        "vendor": "Adafruit / Amazon",
        "category": "audio",
        "color_hex": "#3b82f6",
        "ic": "MAX98357A",
        "protocol": "I2S Audio",
        "i2c_address": None,
        "voltage_min_v": 3.7,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 180.0,
        "unit_cost_usd": 5.95,
        "allowed_signal_pins": ["D1", "D2", "D3", "GPIO18", "P0"],
        "default_pin": "P0",
        "secondary_pin": "P1",
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "D1", "secondary_pin": "D2"}, "xiao_mg24_sense": {"pin": "D1", "secondary_pin": "D2"}, "xiao_nrf52840": {"pin": "D1", "secondary_pin": "D2"}, "microbit_v2": {"pin": "P0", "secondary_pin": "P1"}},
        "needs_power": True,
        "power_note": "3.7V / ~180 mA component.",
        "how_it_works": "MAX98357A / NS4168 3.2W Class-D I2S mono breakout",
        "wires": [{"from": "BCLK", "to_role": "signal", "color": "#38bdf8"}, {"from": "LRC / WS", "to_role": "secondary", "color": "#a855f7"}, {"from": "VIN (3.7V)", "to_role": "3V", "color": "#ef4444"}, {"from": "GND", "to_role": "GND", "color": "#334155"}],
        "summary": "3.2W Class-D I2S mono audio amp (DIN=D3, BCLK=D1, LRC=D2, 2.7-5.5V).",
        "dimensions_mm": [19.4, 17.8, 3.2],
        "mass_g": 1.3,
        "mounting_holes_mm": [[-7.8, -7.1, 2.5], [7.8, -7.1, 2.5], [-7.8, 7.1, 2.5], [7.8, 7.1, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 15.5, "h_mm": 14.2},
        "svg_icon_kind": "audio_amp",
        "shape_hint": "audio_amp",
        "enclosure_hints": [],
        "notes": "MAX98357A / NULLLAB NS4168 3.2W Class-D I2S mono breakout",
    },
    {
        "id": "bc_speaker_40mm_3w",
        "name": "40mm 4Ω 3W Cavity Speaker",
        "vendor": "Amazon / DigiKey",
        "category": "audio",
        "color_hex": "#f97316",
        "ic": "4Ω 3W Driver",
        "protocol": "Audio Out",
        "i2c_address": None,
        "voltage_min_v": 3.7,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 0.0,
        "unit_cost_usd": 4.0,
        "allowed_signal_pins": ["SPK_OUT", "D3", "P0", "GPIO18"],
        "default_pin": "P0",
        "secondary_pin": None,
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "SPK_OUT", "secondary_pin": None}, "xiao_mg24_sense": {"pin": "SPK_OUT", "secondary_pin": None}, "xiao_nrf52840": {"pin": "SPK_OUT", "secondary_pin": None}, "microbit_v2": {"pin": "P0", "secondary_pin": None}},
        "needs_power": True,
        "power_note": "3.7V / ~0 mA component.",
        "how_it_works": "40 mm 4 Ohm 3W full-range mini speaker (enclosed/cavity style)",
        "wires": [{"from": "SPK+", "to_role": "signal", "color": "#f97316"}, {"from": "SPK-", "to_role": "GND", "color": "#334155"}],
        "summary": "40mm 4-ohm 3W full-range enclosed cavity speaker driven from audio amp.",
        "dimensions_mm": [40.0, 40.0, 18.0],
        "mass_g": 34.6,
        "mounting_holes_mm": [[-16.0, -16.0, 2.5], [16.0, -16.0, 2.5], [-16.0, 16.0, 2.5], [16.0, 16.0, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 32.0, "h_mm": 32.0},
        "svg_icon_kind": "speaker_round",
        "shape_hint": "speaker_round",
        "enclosure_hints": ["acoustic_grille"],
        "notes": "40 mm 4 Ohm 3W full-range mini speaker (enclosed/cavity style)",
    },
    {
        "id": "bc_lsm6ds3_imu",
        "name": "LSM6DS3 6-Axis IMU Breakout",
        "vendor": "Amazon / SparkFun",
        "category": "sensor",
        "color_hex": "#06b6d4",
        "ic": "LSM6DS3 (0x6A)",
        "protocol": "I2C (0x6A)",
        "i2c_address": "0x6A",
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 5.0,
        "unit_cost_usd": 6.0,
        "allowed_signal_pins": ["P19", "D4", "GPIO3", "I2C_1", "I2C_2"],
        "default_pin": "P19",
        "secondary_pin": "P20",
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "D4", "secondary_pin": "D5"}, "xiao_mg24_sense": {"pin": "D4", "secondary_pin": "D5"}, "xiao_nrf52840": {"pin": "D4", "secondary_pin": "D5"}, "microbit_v2": {"pin": "P19", "secondary_pin": "P20"}},
        "needs_power": True,
        "power_note": "3.3V / ~5 mA component.",
        "how_it_works": "NOYITO LSM6DS3 6-axis IMU I2C breakout",
        "wires": [{"from": "SCL", "to_role": "signal", "color": "#facc15"}, {"from": "SDA", "to_role": "secondary", "color": "#22d3ee"}, {"from": "VCC (3.3V)", "to_role": "3V", "color": "#ef4444"}, {"from": "GND", "to_role": "GND", "color": "#334155"}],
        "summary": "6-axis accelerometer & gyro over I2C (0x6A) for impact, drop & lift detection.",
        "dimensions_mm": [20.0, 15.0, 3.0],
        "mass_g": 1.1,
        "mounting_holes_mm": [[-8.0, -6.0, 2.5], [8.0, -6.0, 2.5], [-8.0, 6.0, 2.5], [8.0, 6.0, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 16.0, "h_mm": 12.0},
        "svg_icon_kind": "imu_breakout",
        "shape_hint": "imu_breakout",
        "enclosure_hints": [],
        "notes": "NOYITO LSM6DS3 6-axis IMU I2C breakout",
    },
    {
        "id": "bc_lipo_1000mah_jst",
        "name": "3.7V 1000mAh Li-Po (JST-PH)",
        "vendor": "Adafruit / Amazon",
        "category": "power",
        "color_hex": "#10b981",
        "ic": "3.7V 1000mAh Cell",
        "protocol": "Power",
        "i2c_address": None,
        "voltage_min_v": 3.7,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 0.0,
        "unit_cost_usd": 8.95,
        "allowed_signal_pins": ["3V3", "5V", "3V", "BAT+"],
        "default_pin": "3V",
        "secondary_pin": None,
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "3V3", "secondary_pin": None}, "xiao_mg24_sense": {"pin": "3V3", "secondary_pin": None}, "xiao_nrf52840": {"pin": "3V3", "secondary_pin": None}, "microbit_v2": {"pin": "3V", "secondary_pin": None}},
        "needs_power": True,
        "power_note": "3.7V / ~0 mA component.",
        "how_it_works": "3.7V 1000 mAh Li-Po with JST-PH connector (cabin-legal)",
        "wires": [{"from": "+3.7V", "to_role": "3V", "color": "#ef4444"}, {"from": "GND", "to_role": "GND", "color": "#334155"}],
        "summary": "Cabin-legal 3.7V 1000mAh Li-Po battery with JST-PH connector.",
        "dimensions_mm": [50.0, 34.0, 6.0],
        "mass_g": 12.2,
        "mounting_holes_mm": [[-20.0, -13.6, 2.5], [20.0, -13.6, 2.5], [-20.0, 13.6, 2.5], [20.0, 13.6, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 40.0, "h_mm": 27.2},
        "svg_icon_kind": "lipo_pouch",
        "shape_hint": "lipo_pouch",
        "enclosure_hints": [],
        "notes": "3.7V 1000 mAh Li-Po with JST-PH connector (cabin-legal)",
        "battery_mah": 1000,
    },
    {
        "id": "bc_resistor_10k_fsr_divider",
        "name": "10 kOhm FSR Divider Resistor + Handle Wrap Kit",
        "vendor": "Amazon / Hardware store",
        "category": "power",
        "color_hex": "#94a3b8",
        "ic": "10kOhm 1% + Wrap",
        "protocol": "Mechanical",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 0.5,
        "unit_cost_usd": 6.0,
        "allowed_signal_pins": ["3V3", "5V", "3V", "BAT+", "MECH"],
        "default_pin": "3V",
        "secondary_pin": None,
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "3V3", "secondary_pin": None}, "xiao_mg24_sense": {"pin": "3V3", "secondary_pin": None}, "xiao_nrf52840": {"pin": "3V3", "secondary_pin": None}, "microbit_v2": {"pin": "3V", "secondary_pin": None}},
        "needs_power": False,
        "power_note": "3.3V / ~0 mA component.",
        "how_it_works": "10 kOhm divider resistor, neoprene luggage handle wrap, 26 AWG wire",
        "wires": [{"from": "+3.3V", "to_role": "3V", "color": "#ef4444"}, {"from": "GND", "to_role": "GND", "color": "#334155"}],
        "summary": "10 kOhm pull-down divider for FSR 408 on D0 + neoprene handle wrap & 26 AWG wire.",
        "dimensions_mm": [10.0, 4.0, 4.0],
        "mass_g": 1.0,
        "mounting_holes_mm": [[-4.0, -1.6, 2.5], [4.0, -1.6, 2.5], [-4.0, 1.6, 2.5], [4.0, 1.6, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 8.0, "h_mm": 3.2},
        "svg_icon_kind": "generic",
        "shape_hint": "pcb",
        "enclosure_hints": [],
        "notes": "10 kOhm divider resistor, neoprene luggage handle wrap, 26 AWG wire",
    },
    {
        "id": "bc_wt588f02b_voice",
        "name": "WT588F02B-8S Voice Module",
        "vendor": "DFRobot / Amazon",
        "category": "audio",
        "color_hex": "#8b5cf6",
        "ic": "WT588F02B-8S",
        "protocol": "UART Serial",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 45.0,
        "unit_cost_usd": 2.5,
        "allowed_signal_pins": ["D6", "D7", "P8", "P12", "GPIO17", "IO_1"],
        "default_pin": "P8",
        "secondary_pin": "P12",
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "D6", "secondary_pin": "D7"}, "xiao_mg24_sense": {"pin": "D6", "secondary_pin": "D7"}, "xiao_nrf52840": {"pin": "D6", "secondary_pin": "D7"}, "microbit_v2": {"pin": "P8", "secondary_pin": "P12"}},
        "needs_power": True,
        "power_note": "3.3V / ~45 mA component.",
        "how_it_works": "WT588F02B-8S / DFPlayer Pro 128MB Voice Module",
        "wires": [{"from": "TX", "to_role": "signal", "color": "#38bdf8"}, {"from": "RX", "to_role": "secondary", "color": "#facc15"}, {"from": "VCC (3.3V)", "to_role": "3V", "color": "#ef4444"}, {"from": "GND", "to_role": "GND", "color": "#334155"}],
        "summary": "Compact flash voice prompt synthesizer driven via UART/One-Wire.",
        "dimensions_mm": [18.0, 14.0, 3.0],
        "mass_g": 1.0,
        "mounting_holes_mm": [[-7.2, -5.6, 2.5], [7.2, -5.6, 2.5], [-7.2, 5.6, 2.5], [7.2, 5.6, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 14.4, "h_mm": 11.2},
        "svg_icon_kind": "voice_module",
        "shape_hint": "voice_module",
        "enclosure_hints": [],
        "notes": "WT588F02B-8S / DFPlayer Pro 128MB Voice Module",
    },
    {
        "id": "bc_speaker_20mm_05w",
        "name": "20mm 8Ω 0.5W Mylar Speaker",
        "vendor": "Amazon / DigiKey",
        "category": "audio",
        "color_hex": "#f59e0b",
        "ic": "8Ω 0.5W Mylar",
        "protocol": "Audio Out",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 0.0,
        "unit_cost_usd": 1.5,
        "allowed_signal_pins": ["SPK_OUT", "D3", "P0", "GPIO18"],
        "default_pin": "P0",
        "secondary_pin": None,
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "SPK_OUT", "secondary_pin": None}, "xiao_mg24_sense": {"pin": "SPK_OUT", "secondary_pin": None}, "xiao_nrf52840": {"pin": "SPK_OUT", "secondary_pin": None}, "microbit_v2": {"pin": "P0", "secondary_pin": None}},
        "needs_power": True,
        "power_note": "3.3V / ~0 mA component.",
        "how_it_works": "20 mm 8 Ohm 0.5W ultra-thin mylar speaker",
        "wires": [{"from": "SPK+", "to_role": "signal", "color": "#f97316"}, {"from": "SPK-", "to_role": "GND", "color": "#334155"}],
        "summary": "Ultra-thin 20mm 8-ohm 0.5W speaker for compact voice tags.",
        "dimensions_mm": [20.0, 20.0, 4.5],
        "mass_g": 2.2,
        "mounting_holes_mm": [[-8.0, -8.0, 2.5], [8.0, -8.0, 2.5], [-8.0, 8.0, 2.5], [8.0, 8.0, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 16.0, "h_mm": 16.0},
        "svg_icon_kind": "speaker_round",
        "shape_hint": "speaker_round",
        "enclosure_hints": ["acoustic_grille"],
        "notes": "20 mm 8 Ohm 0.5W ultra-thin mylar speaker",
    },
    {
        "id": "bc_cr2032_dual_holder",
        "name": "2x CR2032 Holder (UL 4200A)",
        "vendor": "Amazon / DigiKey",
        "category": "power",
        "color_hex": "#64748b",
        "ic": "Dual CR2032 Parallel (0.14g Li)",
        "protocol": "Power",
        "i2c_address": None,
        "voltage_min_v": 3.0,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 0.0,
        "unit_cost_usd": 2.0,
        "allowed_signal_pins": ["3V3", "5V", "3V", "BAT+"],
        "default_pin": "3V",
        "secondary_pin": None,
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "3V3", "secondary_pin": None}, "xiao_mg24_sense": {"pin": "3V3", "secondary_pin": None}, "xiao_nrf52840": {"pin": "3V3", "secondary_pin": None}, "microbit_v2": {"pin": "3V", "secondary_pin": None}},
        "needs_power": True,
        "power_note": "3.0V / ~0 mA component.",
        "how_it_works": "2x CR2032 coin-cell holder + 2x CR2032 cells (UL 4200A M2 screw)",
        "wires": [{"from": "+3.0V", "to_role": "3V", "color": "#ef4444"}, {"from": "GND", "to_role": "GND", "color": "#334155"}],
        "summary": "Parallel 2xCR2032 pack (3.0V, 0.14g Li-metal < 0.3g IATA limit) w/ UL 4200A M2 captive screw.",
        "dimensions_mm": [42.0, 22.0, 6.5],
        "mass_g": 7.2,
        "mounting_holes_mm": [[-16.8, -8.8, 2.5], [16.8, -8.8, 2.5], [-16.8, 8.8, 2.5], [16.8, 8.8, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 33.6, "h_mm": 17.6},
        "svg_icon_kind": "coin_cell_holder",
        "shape_hint": "coin_cell_holder",
        "enclosure_hints": ["ul4200a_m2_screw"],
        "notes": "2x CR2032 coin-cell holder + 2x CR2032 cells (UL 4200A M2 screw)",
        "battery_mah": 450,
    },
    {
        "id": "bc_steel_tag_cable",
        "name": "Braided Steel Tag Cable Loop",
        "vendor": "Amazon",
        "category": "mechanical",
        "color_hex": "#94a3b8",
        "ic": "Steel Loop + Eyelet",
        "protocol": "Mechanical",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "current_ma": 0.0,
        "unit_cost_usd": 1.0,
        "allowed_signal_pins": ["MECH", "GND"],
        "default_pin": "MECH",
        "secondary_pin": None,
        "default_pins_by_board": {"xiao_esp32s3": {"pin": "MECH", "secondary_pin": None}, "xiao_mg24_sense": {"pin": "MECH", "secondary_pin": None}, "xiao_nrf52840": {"pin": "MECH", "secondary_pin": None}, "microbit_v2": {"pin": "MECH", "secondary_pin": None}},
        "needs_power": False,
        "power_note": "3.3V / ~0 mA component.",
        "how_it_works": "Braided steel luggage-tag cable loop",
        "wires": [{"from": "Mount", "to_role": "GND", "color": "#94a3b8"}],
        "summary": "Stainless luggage-tag cable loop anchor requiring reinforced case eyelet.",
        "dimensions_mm": [12.0, 10.0, 6.0],
        "mass_g": 1.0,
        "mounting_holes_mm": [[-4.8, -4.0, 2.5], [4.8, -4.0, 2.5], [-4.8, 4.0, 2.5], [4.8, 4.0, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 9.6, "h_mm": 8.0},
        "svg_icon_kind": "cable_loop",
        "shape_hint": "cable_loop",
        "enclosure_hints": ["lanyard_eyelet"],
        "notes": "Braided steel luggage-tag cable loop",
    },
]


def ensure_showcase_custom_components() -> int:
    """Register Pro Duo ``bc_*`` custom catalog components when missing from ``ACCESSORY_BY_ID``."""
    added = 0
    for spec in SHOWCASE_CUSTOM_COMPONENTS:
        if spec["id"] not in ACCESSORY_BY_ID:
            add_custom_component(dict(spec))
            added += 1
    return added


def resolve_bundled_showcase_stl(file_id: str) -> Optional[bytes]:
    """Return bundled showcase ``.stl`` bytes when ``file_id`` names a known Pro Duo mesh."""
    entry = _BUNDLED_STLS.get(str(file_id or "").strip())
    if entry is None:
        return None
    asset_path = SHOWCASE_ASSETS_DIR / entry[0]
    if not asset_path.exists():
        return None
    return asset_path.read_bytes()


def hydrate_showcase_cad_assets(cad_store: Any = None) -> None:
    """Ensure Unit A & Unit B bundled showcase STLs exist on disk cache and in ``cad_store``."""
    active_store = cad_store if cad_store is not None else cad_kernel.get_cad_file_store()
    cad_kernel.CAD_IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
    for file_id in (UNIT_A_MESH_ID, UNIT_B_MESH_ID):
        raw = resolve_bundled_showcase_stl(file_id)
        if not raw:
            continue
        target = cad_kernel.CAD_IMPORTS_DIR / f"{file_id}.stl"
        if not target.exists():
            target.write_bytes(raw)
        if active_store is not None:
            try:
                if not active_store.exists(file_id):
                    active_store.save_file(file_id, _BUNDLED_STLS[file_id][1], raw)
            except Exception as exc:
                sys.stderr.write(f"[showcase_pro_duo.hydrate] Failed saving {file_id} to cad_store: {exc}\n")


def _workspace_ids(workspace_id: Optional[str]) -> tuple[str, str, str, str]:
    ws = str(workspace_id or "default").strip() or "default"
    if ws in {"default", "local"}:
        return ws, "fam_pro_duo_default", "mb_pro_duo_a", "mb_pro_duo_b"
    digest = hashlib.sha256(ws.encode("utf-8")).hexdigest()[:8]
    return ws, f"fam_duo_{digest}", f"mb_duo_a_{digest}", f"mb_duo_b_{digest}"


_SHARED_SIM_RULES: List[Dict[str, Any]] = [
    {
        "trigger": "shake",
        "led_icon": "SURPRISED",
        "speak_text": "OW! I felt that in my flip-flops.",
        "sound_effect": "alarm",
        "servo_angle": None,
        "neopixel_hex": "#ef4444",
    },
    {
        "trigger": "lift",
        "led_icon": "CONFUSED",
        "speak_text": "Are you calling me FAT?!",
        "sound_effect": "slide",
        "servo_angle": None,
        "neopixel_hex": "#f59e0b",
    },
    {
        "trigger": "tilt_left",
        "led_icon": "SURPRISED",
        "speak_text": "Whoa, buy me dinner first!",
        "sound_effect": "chime",
        "servo_angle": None,
        "neopixel_hex": "#38bdf8",
    },
    {
        "trigger": "tilt_right",
        "led_icon": "HAPPY",
        "speak_text": "Wheeee! Carousel Tilt-A-Whirl!",
        "sound_effect": "giggle",
        "servo_angle": None,
        "neopixel_hex": "#22c55e",
    },
    {
        "trigger": "ultrasonic_near",
        "led_icon": "HAPPY",
        "speak_text": "Carry-On & Tag reunited! Surviving luggage claim!",
        "sound_effect": "chime",
        "servo_angle": None,
        "neopixel_hex": "#22d3ee",
    },
    {
        "trigger": "button_a",
        "led_icon": "SAD",
        "speak_text": "I'm inverted. Somebody call Goose.",
        "sound_effect": "sad",
        "servo_angle": None,
        "neopixel_hex": "#a855f7",
    },
    {
        "trigger": "button_b",
        "led_icon": "HEART",
        "speak_text": "Oh sure, I'll take the scenic tarmac route.",
        "sound_effect": "giggle",
        "servo_angle": None,
        "neopixel_hex": "#10b981",
    },
    {
        "trigger": "logo_touch",
        "led_icon": "SURPRISED",
        "speak_text": "IT FITS IF YOU PUSH... okay it doesn't fit.",
        "sound_effect": "chime",
        "servo_angle": None,
        "neopixel_hex": "#f97316",
    },
]

_UNIT_A_CODE = """// Baggage Claims Pro Duo — Unit A: Carry-On Pro — XIAO_ESP32S3 (Pre-Soldered X004IJNBVP)
// Role: Carry-On Handle Flagship | MAX98357A on VBAT (NOT 3V3 LDO), FSR on ADC1 (D0), BLE Central
//   - MAX98357A 3.2W Class-D I2S Amp -> D1 / D2
//   - 40mm 4Ω 3W Cavity Speaker -> SPK_OUT
//   - Interlink FSR 408 Handle Strip -> D0
//   - LSM6DS3 6-Axis IMU Breakout -> D4 / D5
//   - 3.7V 1000mAh Li-Po (JST-PH) -> BAT+
//   - 10 kOhm FSR Divider Resistor + Handle Wrap Kit -> MECH

#include <Arduino.h>
#include <Wire.h>
#include <BLEDevice.h>

#define FSR_HANDLE_PIN D0   // ADC1 only (ADC2 conflicts with BLE)
#define I2S_BCLK_PIN   D1
#define I2S_LRC_PIN    D2
#define I2S_DIN_PIN    D3
const int FSR_THRESHOLD = 1450;
const int RSSI_NEAR_DBM = -68;
const int RSSI_REARM_DBM = -82;
bool tagDetectedNearby = false;

void speakClip(const char* line) {
  Serial.printf("[CARRY-ON I2S 3.2W] %s\\n", line);
}

void setup() {
  Serial.begin(115200);
  Wire.begin(); // D4=SDA, D5=SCL -> LSM6DS3 (0x6A)
  pinMode(FSR_HANDLE_PIN, INPUT);
  BLEDevice::init("BaggageClaims_CarryOnPro");
  speakClip("Carry-On Pro online. Hold my handle gently, please.");
}

void loop() {
  int grip = analogRead(FSR_HANDLE_PIN);
  if (grip > FSR_THRESHOLD) {
    speakClip("Whoa whoa whoa — are you gonna buy me dinner first?");
    delay(1500);
  }
  // Scans Unit B 10B Manufacturer Data (TraumaMask + State) with -68/-82 dBm hysteresis:
  if (tagDetectedNearby) {
    speakClip("Hey Sidekick! Survived the checked bag carousel? Let's get out of here!");
    tagDetectedNearby = false;
  }
  delay(200);
}
"""

_UNIT_B_CODE = """// Baggage Claims Pro Duo — Unit B: Baggage Tag Sidekick — XIAO_NRF52840 (Parallel 2xCR2032 0.14g Li IATA-safe + Supercap + UL 4200A M2 Boss)
// Role: Checked Baggage Tag Sidekick | WT588F02B-8S UART D6/D7 + 10B BLE TraumaMask Peripheral
//   - WT588F02B-8S Voice Module -> D6 / D7
//   - 20mm 8Ω 0.5W Mylar Speaker -> SPK_OUT
//   - 2x CR2032 Holder (UL 4200A) -> 3V3
//   - Braided Steel Tag Cable Loop -> MECH

#include <Arduino.h>
#include <Wire.h>

#define VOICE_TX_PIN D6
#define VOICE_RX_PIN D7
uint8_t traumaMask = 0x02; // b0:Drop>4G, b1:CarouselSpin, b2:CargoDark, b3:Inverted, b4:LowBatt

void triggerRoboticLine(uint8_t trackId, const char* transcript) {
  Serial.printf("[TAG WT588F TRACK %u] %s\\n", trackId, transcript);
}

void setup() {
  Serial.begin(115200);
  Serial1.begin(9600); // WT588F02B-8S UART on D6/D7 (power-gated for 5uA flight sleep)
  triggerRoboticLine(1, "Baggage Tag Sidekick armed. Broadcasting TraumaMask BLE ADV on carousel...");
}

void loop() {
  // Wakes via LSM6DS3TR-C WoM (12.5Hz ~10uA); sends 500ms ADV carrying traumaMask for Carry-On Pro
  delay(1000);
}
"""


def _build_device_link_protocol(unit_a_id: str, unit_b_id: str) -> Dict[str, Any]:
    return {
        "schema_version": "device_link_protocol/v1",
        "protocol_name": "Baggage Claims Pro Duo Link Protocol",
        "transport": "ble_adv_gatt",
        "roles": [
            {
                "unit_id": "unit_a",
                "label": "Baggage Claims Pro Duo — Unit A: Carry-On Pro",
                "role": "central",
                "board_id": "xiao_esp32s3",
                "advertises": False,
                "scans": True,
                "service_uuid": "",
                "project_id": unit_a_id,
            },
            {
                "unit_id": "unit_b",
                "label": "Baggage Claims Pro Duo — Unit B: Baggage Tag Sidekick",
                "role": "peripheral",
                "board_id": "xiao_nrf52840",
                "advertises": True,
                "scans": False,
                "service_uuid": "",
                "project_id": unit_b_id,
            },
        ],
        "trigger_rules": {
            "trigger_rssi_dbm": -68,
            "rearm_rssi_dbm": -82,
            "cooldown_s": 30.0,
            "event_bits": [
                {"bit": 0, "name": "drop_gt_4g", "description": "Impact/drop > 4.0G detected by IMU", "severity": "warn"},
                {"bit": 1, "name": "carousel_spin", "description": "Sustained baggage carousel gyro rotation", "severity": "info"},
                {"bit": 2, "name": "cargo_dark", "description": "Prolonged low-light / cargo hold stillness", "severity": "info"},
                {"bit": 3, "name": "inverted_90deg", "description": "Luggage inverted > 90 degrees", "severity": "warn"},
                {"bit": 4, "name": "low_battery", "description": "Coin-cell / Li-Po voltage below safe floor", "severity": "critical"},
            ],
            "sensor_thresholds": {"fsr_adc_min": 1450.0, "drop_g": 4.0, "min_battery_v": 3.3},
        },
        "payload_schema": {
            "manufacturer_id": "0xFFFF",
            "ad_type": "0xFF",
            "byte_length": 10,
            "crc_mode": "crc8",
            "fields": [
                {"name": "manufacturer_id", "offset": 0, "size": 2, "dtype": "uint16_le", "description": "Company / protocol ID"},
                {"name": "protocol_ver", "offset": 2, "size": 1, "dtype": "uint8", "description": "Frame format version"},
                {"name": "unit_flags", "offset": 3, "size": 1, "dtype": "uint8", "description": "Role and state flags"},
                {"name": "event_mask", "offset": 4, "size": 2, "dtype": "uint16_le", "description": "Active event_bits bitmask"},
                {"name": "battery_mv", "offset": 6, "size": 2, "dtype": "uint16_le", "description": "Battery millivolts"},
                {"name": "seq_num", "offset": 8, "size": 1, "dtype": "uint8", "description": "Rolling sequence counter"},
                {"name": "crc8", "offset": 9, "size": 1, "dtype": "uint8", "description": "CRC-8 frame integrity byte"},
            ],
        },
        "interaction_scripts": [
            {
                "id": "carousel_reunion",
                "name": "Carousel Proximity Reunion Banter",
                "trigger_event": "proximity_match",
                "turns": [
                    {
                        "turn_index": 0,
                        "actor_unit_id": "unit_a",
                        "action": "play_audio_cue",
                        "cue_id": "cue_reunion_greet_a",
                        "delay_ms": 0,
                        "transcript": "Hey Sidekick! Survived the checked bag carousel?",
                    },
                    {
                        "turn_index": 1,
                        "actor_unit_id": "unit_b",
                        "action": "play_audio_cue",
                        "cue_id": "cue_reunion_reply_b",
                        "delay_ms": 2200,
                        "transcript": "Barely. My trauma mask has seen things.",
                    },
                ],
            }
        ],
        "notes": "Two-Way BLE 5.0 Proximity Banter (Carry-On Pro scans & greets Baggage Tag Sidekick on carousel)",
    }


def _build_showcase_pair(workspace_id: str) -> tuple[Dict[str, Any], Dict[str, Any], str]:
    # Seed timestamp slightly in the past so newly created user/test prototypes sort first by updated_at
    now = time.time() - 60.0
    ws, family_id, unit_a_id, unit_b_id = _workspace_ids(workspace_id)
    protocol = _build_device_link_protocol(unit_a_id, unit_b_id)
    economics = [
        {
            "sku": "Baggage Tag (Robotic Solo)",
            "target_retail": "$24.99",
            "est_cogs": "$6.50",
            "gross_margin": "~74%",
            "strategic_role": "Impulse gift / stocking stuffer",
        },
        {
            "sku": "Carry-On Pro (Studio Voice)",
            "target_retail": "$49.99",
            "est_cogs": "$14.50",
            "gross_margin": "~71%",
            "strategic_role": "Core traveler product",
        },
        {
            "sku": "The Pro Duo (Carry-On + Tag)",
            "target_retail": "$64.99",
            "est_cogs": "$21.00",
            "gross_margin": "~68%",
            "strategic_role": "Hero SKU (2-way BLE banter)",
        },
    ]
    base_family = {
        "family_id": family_id,
        "family_name": "Baggage Claims Pro Duo",
        "total_units": 2,
        "inter_device_link": "Two-Way BLE 5.0 Proximity Banter (Carry-On Pro scans & greets Baggage Tag Sidekick on carousel)",
        "device_link_protocol": protocol,
        "misc_notes": ["Misc / Wrap: 10 kOhm resistor (FSR divider), neoprene luggage handle wrap, 26 AWG wire"],
        "economics": economics,
        "source_filename": "baggage_claims_pro_duo.md",
        "sibling_project_ids": [unit_a_id, unit_b_id],
    }

    unit_a = {
        "id": unit_a_id,
        "workspace_id": ws,
        "is_showcase": True,
        "name": "Baggage Claims Pro Duo — Unit A: Carry-On Pro",
        "board_id": "xiao_esp32s3",
        "description": "Carry-On Handle Flagship (BLE Central + Studio Voice + Grip/IMU)",
        "attachments": [
            {
                "id": "att_8fdf37",
                "accessory_id": "bc_max98357a",
                "label": "MAX98357A 3.2W Class-D I2S Amp",
                "pin": "D1",
                "secondary_pin": "D2",
                "position_mm": [21.5, 11.0, 2.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_bb0412",
                "accessory_id": "bc_speaker_40mm_3w",
                "label": "40mm 4Ω 3W Cavity Speaker",
                "pin": "SPK_OUT",
                "secondary_pin": None,
                "position_mm": [-24.9, 0.0, 4.5],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_a10a83",
                "accessory_id": "bc_fsr_408_strip",
                "label": "Interlink FSR 408 Handle Strip",
                "pin": "D0",
                "secondary_pin": None,
                "position_mm": [21.0, 0.0, 12.2],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_3bf4b7",
                "accessory_id": "bc_lsm6ds3_imu",
                "label": "LSM6DS3 6-Axis IMU Breakout",
                "pin": "D4",
                "secondary_pin": "D5",
                "position_mm": [22.0, -11.0, 2.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_2a0a9b",
                "accessory_id": "bc_lipo_1000mah_jst",
                "label": "3.7V 1000mAh Li-Po (JST-PH)",
                "pin": "BAT+",
                "secondary_pin": None,
                "position_mm": [20.1, 0.0, 16.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_fb5e50",
                "accessory_id": "bc_resistor_10k_fsr_divider",
                "label": "10 kOhm FSR Divider Resistor + Handle Wrap Kit",
                "pin": "MECH",
                "secondary_pin": None,
                "position_mm": [38.0, 0.0, 2.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
        ],
        "sim_rules": copy.deepcopy(_SHARED_SIM_RULES),
        "enclosure_config": sanitize_enclosure_config(
            {
                "enabled": True,
                "style": "box_with_lid",
                "width_mm": 96.0,
                "length_mm": 50.0,
                "height_mm": 30.0,
                "wall_mm": 2.4,
                "clearance_mm": 0.3,
                "corner_radius_mm": 4.0,
                "floor_mm": 2.4,
                "standoff_height_mm": 5.0,
                "include_lid": True,
                "lid_explode_mm": 0.0,
                "include_standoffs": True,
                "include_vent_slots": True,
                "include_cutouts": True,
                "color_hex": "#8b5e3c",
                "center_mm": [0.0, 0.0, 0.0],
            }
        ),
        "custom_shapes": [],
        "cad_document": {
            "material_id": "petg",
            "printer_id": "snapmaker_u1",
            "nozzle_mm": 0.4,
            "infill_pct": 25,
            "apply_shrinkage": False,
            "split_lid_enabled": False,
            "split_z_mm": 22.0,
            "lid_explode_mm": 0.0,
            "features": [
                {
                    "id": "ft_a2be56",
                    "name": "Heritage Saddle Carry-On Handle Pod (96x50x30mm)",
                    "kind": "imported_mesh",
                    "operation": "join",
                    "enabled": True,
                    "size_mm": [96.0, 50.0, 30.0],
                    "position_mm": [0.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "wall_mm": 2.4,
                    "corner_radius_mm": 3.0,
                    "insert_size": "M3",
                    "slot_count": 5,
                    "mesh_file_id": UNIT_A_MESH_ID,
                    "mesh_filename": UNIT_A_MESH_FILENAME,
                    "scale": 1.0,
                    "heightmap_b64": None,
                    "linked_attachment_id": None,
                }
            ],
        },
        "chat_history": [],
        "code": _UNIT_A_CODE,
        "product_family": {
            **copy.deepcopy(base_family),
            "unit_label": "Unit A",
            "unit_index": 0,
            "unit_role": "Carry-On Handle Flagship (BLE Central + Studio Voice + Grip/IMU)",
            "est_prototype_cost_usd": 42.39,
        },
        "created_at": now,
        "updated_at": now,
    }

    unit_b = {
        "id": unit_b_id,
        "workspace_id": ws,
        "is_showcase": True,
        "name": "Baggage Claims Pro Duo — Unit B: Baggage Tag Sidekick",
        "board_id": "xiao_nrf52840",
        "description": "Checked Bag Sidekick Tag (BLE Peripheral + Robotic Voice)",
        "attachments": [
            {
                "id": "att_b60f03",
                "accessory_id": "bc_wt588f02b_voice",
                "label": "WT588F02B-8S Voice Module",
                "pin": "D6",
                "secondary_pin": "D7",
                "position_mm": [-14.0, 17.0, 2.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_8d7326",
                "accessory_id": "bc_speaker_20mm_05w",
                "label": "20mm 8Ω 0.5W Mylar Speaker",
                "pin": "SPK_OUT",
                "secondary_pin": None,
                "position_mm": [14.0, 20.0, 2.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_daa019",
                "accessory_id": "bc_cr2032_dual_holder",
                "label": "2x CR2032 Holder (UL 4200A)",
                "pin": "3V3",
                "secondary_pin": None,
                "position_mm": [0.0, -21.0, 2.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
            {
                "id": "att_be4a50",
                "accessory_id": "bc_steel_tag_cable",
                "label": "Braided Steel Tag Cable Loop",
                "pin": "MECH",
                "secondary_pin": None,
                "position_mm": [0.0, 38.0, 2.0],
                "rotation_deg": [0.0, 0.0, 0.0],
            },
        ],
        "sim_rules": copy.deepcopy(_SHARED_SIM_RULES),
        "enclosure_config": sanitize_enclosure_config(
            {
                "enabled": True,
                "style": "box_with_lid",
                "width_mm": 62.0,
                "length_mm": 92.0,
                "height_mm": 12.8,
                "wall_mm": 2.4,
                "clearance_mm": 0.3,
                "corner_radius_mm": 4.0,
                "floor_mm": 2.4,
                "standoff_height_mm": 5.0,
                "include_lid": True,
                "lid_explode_mm": 0.0,
                "include_standoffs": True,
                "include_vent_slots": True,
                "include_cutouts": True,
                "color_hex": "#8b5e3c",
                "center_mm": [0.0, 0.0, 0.0],
            }
        ),
        "custom_shapes": [],
        "cad_document": {
            "material_id": "petg",
            "printer_id": "snapmaker_u1",
            "nozzle_mm": 0.4,
            "infill_pct": 25,
            "apply_shrinkage": False,
            "split_lid_enabled": False,
            "split_z_mm": 22.0,
            "lid_explode_mm": 0.0,
            "features": [
                {
                    "id": "ft_df3fc4",
                    "name": "Rev D Heritage Saddle Slim Tag (62x92x12.8mm)",
                    "kind": "imported_mesh",
                    "operation": "join",
                    "enabled": True,
                    "size_mm": [62.0, 92.0, 12.8],
                    "position_mm": [0.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "wall_mm": 2.4,
                    "corner_radius_mm": 3.0,
                    "insert_size": "M3",
                    "slot_count": 5,
                    "mesh_file_id": UNIT_B_MESH_ID,
                    "mesh_filename": UNIT_B_MESH_FILENAME,
                    "scale": 1.0,
                    "heightmap_b64": None,
                    "linked_attachment_id": None,
                }
            ],
        },
        "chat_history": [],
        "code": _UNIT_B_CODE,
        "product_family": {
            **copy.deepcopy(base_family),
            "unit_label": "Unit B",
            "unit_index": 1,
            "unit_role": "Checked Bag Sidekick Tag (BLE Peripheral + Robotic Voice)",
            "est_prototype_cost_usd": 16.16,
        },
        "created_at": now - 0.1,
        "updated_at": now - 0.1,
    }
    return unit_a, unit_b, family_id


def _belongs_to_ws(proj: Dict[str, Any], ws: str) -> bool:
    pws = str(proj.get("workspace_id") or "").strip()
    if ws in {"default", "local"}:
        return pws in {"", "default", "local"}
    return pws == ws


def ensure_pro_duo_showcase_for_workspace(
    store: Any,
    workspace_id: Optional[str],
    *,
    cad_store: Any = None,
) -> Dict[str, Any]:
    """Idempotently provision Unit A + Unit B Pro Duo showcase projects for ``workspace_id``.

    Args:
        store: ``MicrobitProjectStore`` persistence instance.
        workspace_id: Verified Shipwright tenant workspace ID (defaults to ``"default"``).
        cad_store: Optional CAD file store for persisting bundled ``.stl`` assets.

    Returns:
        Dictionary containing ``ok``, ``created``, ``workspace_id``, ``family_id``,
        ``unit_a_project_id``, and ``unit_b_project_id``.
    """
    ensure_showcase_custom_components()
    hydrate_showcase_cad_assets(cad_store)
    ws, family_id, unit_a_id, unit_b_id = _workspace_ids(workspace_id)

    all_projects = store.list_projects()
    ws_projects = [p for p in all_projects if _belongs_to_ws(p, ws)]

    # Check if this workspace already has a complete Pro Duo family (either seeded via script or deterministic ID)
    by_id = {p["id"]: p for p in ws_projects}
    existing_a = by_id.get(unit_a_id)
    existing_b = by_id.get(unit_b_id)
    if existing_a is None:
        existing_a = next(
            (
                p
                for p in ws_projects
                if "carry-on pro" in str(p.get("name") or "").lower()
                and len(p.get("attachments") or []) >= 5
                and len(((p.get("product_family") or {}).get("sibling_project_ids") or [])) >= 2
            ),
            None,
        )
    if existing_a is not None:
        sib_ids = [
            sid
            for sid in ((existing_a.get("product_family") or {}).get("sibling_project_ids") or [])
            if sid != existing_a["id"] and sid in by_id
        ]
        if existing_b is None and sib_ids:
            existing_b = by_id[sib_ids[0]]
        if existing_b is None:
            existing_b = next(
                (
                    p
                    for p in ws_projects
                    if p["id"] != existing_a["id"]
                    and "baggage tag sidekick" in str(p.get("name") or "").lower()
                    and len(p.get("attachments") or []) >= 3
                ),
                None,
            )

    if existing_a is not None and existing_b is not None:
        efam = str((existing_a.get("product_family") or {}).get("family_id") or family_id)
        return {
            "ok": True,
            "created": False,
            "workspace_id": ws,
            "family_id": efam,
            "unit_a_project_id": existing_a["id"],
            "unit_b_project_id": existing_b["id"],
        }

    unit_a, unit_b, family_id = _build_showcase_pair(ws)
    store.save_project(unit_b)
    store.save_project(unit_a)
    return {
        "ok": True,
        "created": True,
        "workspace_id": ws,
        "family_id": family_id,
        "unit_a_project_id": unit_a["id"],
        "unit_b_project_id": unit_b["id"],
    }
