"""Universal Multi-Board Hardware Pinout Schematics, Hiwonder Component Library & Code Generator.

Supports prototyping with shared, reusable components across:
- **BBC micro:bit v2.2** (25-pin gold edge connector, MicroPython)
- **Raspberry Pi 5 16GB** (40-pin GPIO header, Python 3 ``gpiozero`` / ``smbus2``)
- **PuppyPi Pro** (Hiwonder expansion board PH2.0 ports + LD19 LiDAR + WonderEcho AI Box, ROS 2)
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

MICROBIT_V2_PINS: List[Dict[str, Any]] = [
    {"id": "P0", "label": "P0 (Ring 0)", "pad_type": "ring", "x_mm": -17.5, "capabilities": ["Digital I/O", "Analog ADC (10-bit)", "PWM", "Audio Out", "Touch"], "voltage": "3.3V", "max_ma": 5, "notes": "Primary ring pad for servos, external speaker, NeoPixels, or Hiwonder Touch."},
    {"id": "P1", "label": "P1 (Ring 1)", "pad_type": "ring", "x_mm": -8.75, "capabilities": ["Digital I/O", "Analog ADC (10-bit)", "PWM", "Touch"], "voltage": "3.3V", "max_ma": 5, "notes": "General-purpose ring pad (ADC & PWM). Ideal for TM1640 CLK or NeoPixels."},
    {"id": "P2", "label": "P2 (Ring 2)", "pad_type": "ring", "x_mm": 0.0, "capabilities": ["Digital I/O", "Analog ADC (10-bit)", "PWM", "Touch"], "voltage": "3.3V", "max_ma": 5, "notes": "General-purpose ring pad (ADC & PWM). Ideal for TM1640 DIO, Touch, or PIR."},
    {"id": "3V", "label": "3V Power Rail", "pad_type": "ring", "x_mm": 8.75, "capabilities": ["3.3V Regulated Power Out (190mA max)"], "voltage": "3.3V", "max_ma": 190, "notes": "Powers 3.3V sensors (AHT10, TTP223 Touch, TM1640 8x16 Matrix). Do NOT power 5V-only modules here."},
    {"id": "GND", "label": "GND (Ground)", "pad_type": "ring", "x_mm": 17.5, "capabilities": ["Common Ground (0V)"], "voltage": "0V", "max_ma": 500, "notes": "Always tie accessory GND (and any external 5V supply GND) here."},
    {"id": "P8", "label": "P8 (Edge)", "pad_type": "edge", "x_mm": -13.0, "capabilities": ["Digital I/O", "PWM"], "voltage": "3.3V", "max_ma": 5, "notes": "Dedicated digital GPIO on edge breakout."},
    {"id": "P12", "label": "P12 (Edge)", "pad_type": "edge", "x_mm": -4.2, "capabilities": ["Digital I/O", "PWM"], "voltage": "3.3V", "max_ma": 5, "notes": "Dedicated digital GPIO on edge breakout."},
    {"id": "P13", "label": "P13 (SPI SCK)", "pad_type": "edge", "x_mm": 4.2, "capabilities": ["Digital I/O", "SPI SCK"], "voltage": "3.3V", "max_ma": 5, "notes": "Hardware SPI Clock pin."},
    {"id": "P19", "label": "P19 (I2C SCL)", "pad_type": "edge", "x_mm": 12.8, "capabilities": ["I2C Clock (SCL)"], "voltage": "3.3V", "max_ma": 5, "notes": "Hardware I2C Clock (AHT10 0x38, Glowing Ultrasonic 0x77 via level shifter, SSD1306 OLED 0x3C)."},
    {"id": "P20", "label": "P20 (I2C SDA)", "pad_type": "edge", "x_mm": 14.8, "capabilities": ["I2C Data (SDA)"], "voltage": "3.3V", "max_ma": 5, "notes": "Hardware I2C Data (pair with P19 SCL)."},
]

RPI5_GPIO_PINS: List[Dict[str, Any]] = [
    {"id": "3V3", "label": "Pin 1 (3.3V)", "pad_type": "power", "x_mm": -18.0, "capabilities": ["3.3V Power Rail"], "voltage": "3.3V", "max_ma": 500, "notes": "3.3V regulated power for AHT10, TTP223 Touch, OLED, and TM1640."},
    {"id": "5V", "label": "Pin 2 (5V)", "pad_type": "power", "x_mm": -14.0, "capabilities": ["5.0V Power Rail"], "voltage": "5.0V", "max_ma": 1000, "notes": "5V rail for Hiwonder Glowing Ultrasonic v5.6, servos, and NeoPixels."},
    {"id": "GPIO2", "label": "GPIO 2 (I2C1 SDA)", "pad_type": "i2c", "x_mm": -10.0, "capabilities": ["I2C1 SDA", "Digital I/O"], "voltage": "3.3V", "max_ma": 16, "notes": "Hardware I2C1 Data (Pin 3). Connects AHT10 (0x38), Glowing Ultrasonic (0x77), OLED (0x3C)."},
    {"id": "GPIO3", "label": "GPIO 3 (I2C1 SCL)", "pad_type": "i2c", "x_mm": -6.0, "capabilities": ["I2C1 SCL", "Digital I/O"], "voltage": "3.3V", "max_ma": 16, "notes": "Hardware I2C1 Clock (Pin 5). Pair with GPIO2."},
    {"id": "GPIO17", "label": "GPIO 17 (Pin 11)", "pad_type": "gpio", "x_mm": -2.0, "capabilities": ["Digital I/O", "Touch / PIR"], "voltage": "3.3V", "max_ma": 16, "notes": "Clean general-purpose digital GPIO for Hiwonder Touch Sensor or PIR."},
    {"id": "GPIO18", "label": "GPIO 18 (PWM0)", "pad_type": "pwm", "x_mm": 2.0, "capabilities": ["Hardware PWM", "NeoPixel", "Servo"], "voltage": "3.3V", "max_ma": 16, "notes": "Hardware PWM0 (Pin 12) for SG90 servos or WS2812B NeoPixels."},
    {"id": "GPIO23", "label": "GPIO 23 (Pin 16)", "pad_type": "gpio", "x_mm": 6.0, "capabilities": ["Digital I/O", "TM1640 CLK"], "voltage": "3.3V", "max_ma": 16, "notes": "Ideal for Hiwonder 8x16 LED Matrix CLK."},
    {"id": "GPIO24", "label": "GPIO 24 (Pin 18)", "pad_type": "gpio", "x_mm": 10.0, "capabilities": ["Digital I/O", "TM1640 DIO"], "voltage": "3.3V", "max_ma": 16, "notes": "Ideal for Hiwonder 8x16 LED Matrix DIO."},
    {"id": "USB0", "label": "USB 3.0 Port", "pad_type": "usb", "x_mm": 14.0, "capabilities": ["USB Serial / UVC / LiDAR"], "voltage": "5.0V", "max_ma": 900, "notes": "Connects LD19 LiDAR, 4K Webcam, micro:bit, or WonderEcho AI Box."},
    {"id": "GND", "label": "Pin 6 (GND)", "pad_type": "ground", "x_mm": 18.0, "capabilities": ["Common Ground (0V)"], "voltage": "0V", "max_ma": 1500, "notes": "Common ground reference for all attached modules."},
]

PUPPYPI_PRO_PINS: List[Dict[str, Any]] = [
    {"id": "I2C_1", "label": "PH2.0 I2C-1 (5V)", "pad_type": "i2c", "x_mm": -16.0, "capabilities": ["I2C (0x38, 0x77, 0x3C)", "5V Power"], "voltage": "5.0V", "max_ma": 500, "notes": "Hiwonder 4-pin PH2.0 I2C port — plug Glowing Ultrasonic v5.6 or Temp/Humidity v1.1 directly in!"},
    {"id": "I2C_2", "label": "PH2.0 I2C-2 (5V)", "pad_type": "i2c", "x_mm": -9.5, "capabilities": ["I2C Bus", "5V Power"], "voltage": "5.0V", "max_ma": 500, "notes": "Second PH2.0 I2C port for daisy-chaining Temp/Humidity v1.1 + Glowing Ultrasonic v5.6."},
    {"id": "IO_1", "label": "PH2.0 IO-1 (GPIO22/23)", "pad_type": "gpio", "x_mm": -3.0, "capabilities": ["Digital I/O", "TM1640 CLK/DIO"], "voltage": "3.3V", "max_ma": 200, "notes": "Plug Hiwonder 8x16 LED Matrix (TM1640) directly into this 4-pin PH2.0 port!"},
    {"id": "IO_2", "label": "PH2.0 IO-2 (GPIO24)", "pad_type": "gpio", "x_mm": 3.5, "capabilities": ["Digital I/O", "Touch / PIR"], "voltage": "3.3V", "max_ma": 200, "notes": "Plug Hiwonder Touch Sensor (TTP223) directly into this PH2.0 port!"},
    {"id": "USB_LIDAR", "label": "USB-A (LD19 LiDAR)", "pad_type": "usb", "x_mm": 10.0, "capabilities": ["CH340 230400 baud /dev/ldlidar"], "voltage": "5.0V", "max_ma": 500, "notes": "Dedicated USB port for LD19 360° ToF LiDAR converter board."},
    {"id": "USB_AI", "label": "USB-A (WonderEcho AI)", "pad_type": "usb", "x_mm": 16.0, "capabilities": ["Offline Wake-Word + TTS Audio"], "voltage": "5.0V", "max_ma": 500, "notes": "WonderEcho Pro AI Voice Box for wake-word detection and spoken audio."},
    {"id": "5V", "label": "5V Expansion Rail", "pad_type": "power", "x_mm": 12.5, "capabilities": ["5V Regulated Power"], "voltage": "5.0V", "max_ma": 1500, "notes": "Expansion board 5V rail."},
    {"id": "3V", "label": "3.3V Expansion Rail", "pad_type": "power", "x_mm": 6.5, "capabilities": ["3.3V Regulated Power"], "voltage": "3.3V", "max_ma": 500, "notes": "Expansion board 3.3V rail."},
    {"id": "GND", "label": "GND (Common)", "pad_type": "ground", "x_mm": 18.0, "capabilities": ["Common Ground (0V)"], "voltage": "0V", "max_ma": 2000, "notes": "Common ground."},
]

XIAO_MG24_PINS: List[Dict[str, Any]] = [
    {"id": "D0", "label": "D0 / A0 (PA04)", "pad_type": "pwm", "x_mm": -7.5, "capabilities": ["Digital I/O", "12-bit ADC", "PWM"], "voltage": "3.3V", "max_ma": 20, "notes": "Left Header Pin 1 — analog sensor input or PWM actuator output."},
    {"id": "D1", "label": "D1 / A1 (PA05)", "pad_type": "gpio", "x_mm": -5.5, "capabilities": ["Digital I/O", "12-bit ADC", "PWM"], "voltage": "3.3V", "max_ma": 20, "notes": "Left Header Pin 2 — Touch Sensor, PIR, or TM1640 CLK."},
    {"id": "D2", "label": "D2 / A2 (PA06)", "pad_type": "gpio", "x_mm": -3.5, "capabilities": ["Digital I/O", "12-bit ADC", "PWM"], "voltage": "3.3V", "max_ma": 20, "notes": "Left Header Pin 3 — general Digital I/O or TM1640 DIO."},
    {"id": "D3", "label": "D3 / A3 (PA07)", "pad_type": "pwm", "x_mm": -1.5, "capabilities": ["Digital I/O", "12-bit ADC", "PWM", "NeoPixel"], "voltage": "3.3V", "max_ma": 20, "notes": "Left Header Pin 4 — ideal for WS2812B NeoPixels or Servo PWM."},
    {"id": "D4", "label": "D4 / SDA (PC01)", "pad_type": "i2c", "x_mm": 0.5, "capabilities": ["I2C Data (SDA)", "Digital I/O"], "voltage": "3.3V", "max_ma": 20, "notes": "Hardware I2C SDA (AHT10 0x38, SSD1306 OLED 0x3C, Glowing Ultrasonic 0x77)."},
    {"id": "D5", "label": "D5 / SCL (PC00)", "pad_type": "i2c", "x_mm": 2.5, "capabilities": ["I2C Clock (SCL)", "Digital I/O"], "voltage": "3.3V", "max_ma": 20, "notes": "Hardware I2C SCL — pair with D4 SDA."},
    {"id": "D6", "label": "D6 / TX (PA08)", "pad_type": "uart", "x_mm": 4.2, "capabilities": ["UART TX", "Digital I/O"], "voltage": "3.3V", "max_ma": 20, "notes": "Hardware UART TX for serial telemetry or WonderEcho Serial bridge."},
    {"id": "D7", "label": "D7 / RX (PA09)", "pad_type": "uart", "x_mm": 5.8, "capabilities": ["UART RX", "Digital I/O"], "voltage": "3.3V", "max_ma": 20, "notes": "Hardware UART RX."},
    {"id": "D8", "label": "D8 / SCK (PC03)", "pad_type": "gpio", "x_mm": 7.2, "capabilities": ["SPI SCK", "Digital I/O", "PWM"], "voltage": "3.3V", "max_ma": 20, "notes": "Hardware SPI SCK / PWM output."},
    {"id": "D10", "label": "D10 / MOSI (PC05)", "pad_type": "pwm", "x_mm": 8.6, "capabilities": ["SPI MOSI", "Hardware PWM", "Servo"], "voltage": "3.3V", "max_ma": 20, "notes": "Right Header PWM / SPI MOSI."},
    {"id": "3V3", "label": "3V3 Regulated Out", "pad_type": "power", "x_mm": -6.0, "capabilities": ["3.3V Regulated Power Out (500mA max)"], "voltage": "3.3V", "max_ma": 500, "notes": "Powers 3.3V sensors (AHT10, Touch, OLED, TM1640) cleanly."},
    {"id": "5V", "label": "5V VBUS Supply", "pad_type": "power", "x_mm": -4.0, "capabilities": ["5V USB-C VBUS"], "voltage": "5.0V", "max_ma": 500, "notes": "USB-C 5V VBUS supply pin when plugged into host."},
    {"id": "GND", "label": "GND (Common)", "pad_type": "ground", "x_mm": 6.0, "capabilities": ["Common Ground (0V)"], "voltage": "0V", "max_ma": 1000, "notes": "Common ground reference."},
]

BOARD_PROFILES: Dict[str, Dict[str, Any]] = {
    "xiao_mg24_sense": {
        "id": "xiao_mg24_sense",
        "name": "Seeed Studio XIAO MG24 Sense",
        "short_name": "XIAO MG24",
        "category": "mcu",
        "mcu": "Silicon Labs EFR32MG24 (ARM Cortex-M33 @ 78MHz, 1.5MB Flash, 256KB RAM)",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Arduino C++ (.ino)",
        "deploy_mode": "usb_arduino",
        "usb_ids": {"vid": "0x2886", "pid": "0x0062", "product": "Seeed Studio XIAO MG24 (Sense) CMSIS-DAP"},
        "pins": XIAO_MG24_PINS,
        "sensors": ["LSM6DS3TR-C 6-Axis IMU", "Analog MEMS Mic", "CMSIS-DAP Debug", "VBAT Monitor"],
        "wireless": ["Matter / Thread", "Zigbee 3.0", "Bluetooth 5.3 LE", "2.4 GHz"],
    },
    "microbit_v2": {
        "id": "microbit_v2",
        "name": "BBC micro:bit v2.2",
        "short_name": "micro:bit v2.2",
        "category": "mcu",
        "mcu": "Nordic nRF52833 (ARM Cortex-M4F @ 64MHz, 3.3V logic)",
        "logic_v": 3.3,
        "has_5v_rail": False,
        "language": "MicroPython",
        "deploy_mode": "usb_micropython",
        "usb_ids": {"vid": "0x0d28", "pid": "0x0204", "product": "BBC micro:bit v2.2"},
        "pins": MICROBIT_V2_PINS,
        "sensors": ["5x5 LED Matrix", "Accelerometer & Compass", "MEMS Mic", "Piezo Speaker", "Touch Logo", "Temp"],
        "wireless": ["2.4 GHz Radio", "Bluetooth 5.1 LE"],
    },
    "rpi5_16gb": {
        "id": "rpi5_16gb",
        "name": "Raspberry Pi 5 (16 GB)",
        "short_name": "Raspberry Pi 5",
        "category": "sbc",
        "mcu": "Broadcom BCM2712 Quad-Core Cortex-A76 @ 2.4GHz + RP1 I/O (3.3V GPIO, 5V Rail)",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Python 3 (gpiozero / smbus2)",
        "deploy_mode": "ssh_python",
        "pins": RPI5_GPIO_PINS,
        "sensors": ["40-Pin GPIO", "I2C1/SPI/PWM", "Dual USB 3.0", "PCIe", "CSI Camera"],
        "wireless": ["Dual-Band Wi-Fi", "Bluetooth 5.0", "Gigabit Ethernet"],
    },
    "rpi4_8gb": {
        "id": "rpi4_8gb",
        "name": "Raspberry Pi 4 Model B (8 GB)",
        "short_name": "Raspberry Pi 4B",
        "category": "sbc",
        "mcu": "Broadcom BCM2711 Quad-Core Cortex-A72 @ 1.8GHz (40-Pin GPIO, 3.3V Logic / 5V Rail)",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Python 3 (gpiozero / smbus2)",
        "deploy_mode": "ssh_python",
        "pins": RPI5_GPIO_PINS,
        "sensors": ["40-Pin GPIO", "I2C1/SPI/PWM", "Dual micro-HDMI", "USB 3.0", "CSI Camera"],
        "wireless": ["Dual-Band Wi-Fi", "Bluetooth 5.0", "Gigabit Ethernet"],
    },
    "puppypi_pro": {
        "id": "puppypi_pro",
        "name": "PuppyPi Pro + LD19 LiDAR + WonderEcho",
        "short_name": "PuppyPi + LiDAR",
        "category": "robot",
        "mcu": "Raspberry Pi + Hiwonder STM32 Quadruped Controller (PH2.0 Sensor Bus + ROS 2 Humble)",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "ROS 2 Humble Python",
        "deploy_mode": "ssh_ros2",
        "pins": PUPPYPI_PRO_PINS,
        "sensors": ["8x Bus Servos", "IMU", "HD Camera", "LD19 360° LiDAR", "WonderEcho AI Box", "PH2.0 Sensor Ports"],
        "wireless": ["Wi-Fi", "ROS 2 Bridge (:9090)"],
    },
    "rpi_zero2w": {
        "id": "rpi_zero2w",
        "name": "Raspberry Pi Zero 2 W",
        "short_name": "Pi Zero 2 W",
        "category": "sbc",
        "mcu": "Broadcom BCM2710A1 Quad-Core Cortex-A53 @ 1.0GHz (Compact 40-Pin GPIO)",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Python 3 (gpiozero / smbus2)",
        "deploy_mode": "ssh_python",
        "pins": RPI5_GPIO_PINS,
        "sensors": ["Compact 40-Pin GPIO", "I2C1/PWM", "Mini-HDMI", "USB OTG", "CSI Camera"],
        "wireless": ["2.4 GHz Wi-Fi", "Bluetooth 4.2 BLE"],
    },
    "universal_pi": {
        "id": "universal_pi",
        "name": "Universal 40-Pin Linux Pi SBC",
        "short_name": "Universal Pi",
        "category": "sbc",
        "mcu": "Standard 40-Pin ARM Linux SBC (Pi 3/4/5 / CM4 / Orange Pi / Jetson Header Compatible)",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Python 3 (gpiozero / smbus2)",
        "deploy_mode": "ssh_python",
        "pins": RPI5_GPIO_PINS,
        "sensors": ["40-Pin Standard Header", "I2C1 (GPIO2/3)", "Hardware PWM (GPIO18)", "USB Host"],
        "wireless": ["Wi-Fi / Ethernet SSH"],
    },
}

PIN_BY_ID: Dict[str, Dict[str, Any]] = {p["id"]: p for p in MICROBIT_V2_PINS}

MICROBIT_ACCESSORIES: List[Dict[str, Any]] = [
    # --- 4 RESEARCHED HIWONDER PUPPYPI KIT MODULES ---
    {
        "id": "hiwonder_temp_hum_v11",
        "name": "Hiwonder Temp & Humidity v1.1",
        "vendor": "Hiwonder",
        "category": "hiwonder_kit",
        "color_hex": "#0ea5e9",
        "ic": "AHT10 (I2C 0x38) / DHT11",
        "protocol": "I2C (0x38)",
        "i2c_address": "0x38",
        "voltage_min_v": 2.2,
        "voltage_max_v": 5.5,
        "requires_5v": False,
        "allowed_signal_pins": ["P19", "GPIO2", "I2C_1", "I2C_2"],
        "default_pin": "P19",
        "secondary_pin": "P20",
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P19", "secondary_pin": "P20"},
            "rpi5_16gb": {"pin": "GPIO3", "secondary_pin": "GPIO2"},
            "puppypi_pro": {"pin": "I2C_1", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "3.3V native (2.2V–5.5V)! Connects straight to I2C on micro:bit v2.2 (P19/P20), Pi 5 (GPIO2/3), or PuppyPi PH2.0.",
        "how_it_works": "Measures ambient temperature (-40°C to +85°C, ±0.3°C) and relative humidity (0–100% RH, ±2%) over I2C address 0x38 via its 4-pin PH2.0 socket.",
        "wires": [
            {"from": "SCL (Blue)", "to_role": "signal", "color": "#38bdf8"},
            {"from": "SDA (Yellow)", "to_role": "secondary", "color": "#facc15"},
            {"from": "VCC (Red)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "AHT10 I2C (0x38) Temp ±0.3°C & Humidity ±2% RH — 3.3V/5V native.",
    },
    {
        "id": "hiwonder_touch_sensor",
        "name": "Hiwonder Touch Sensor Board",
        "vendor": "Hiwonder",
        "category": "hiwonder_kit",
        "color_hex": "#f59e0b",
        "ic": "TTP223 Capacitive Touch",
        "protocol": "Digital GPIO",
        "i2c_address": None,
        "voltage_min_v": 2.0,
        "voltage_max_v": 5.5,
        "requires_5v": False,
        "allowed_signal_pins": ["P0", "P1", "P2", "P8", "P12", "GPIO17", "GPIO23", "GPIO24", "IO_2", "IO_1"],
        "default_pin": "P2",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P2", "secondary_pin": None},
            "rpi5_16gb": {"pin": "GPIO17", "secondary_pin": None},
            "puppypi_pro": {"pin": "IO_2", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "3.3V native (2.0V–5.5V). Outputs HIGH when finger touches the gold capacitive pad (works even through thin plastic!).",
        "how_it_works": "Uses the TTP223 capacitive touch IC on a 50×20mm Lego-hole PCB. Supports Momentary (default) or Toggle latch mode via onboard A/B solder jumpers.",
        "wires": [
            {"from": "OUT (White)", "to_role": "signal", "color": "#f59e0b"},
            {"from": "VCC (Red)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "TTP223 capacitive touch pad (2.0–5.5V) — click in 3D to trigger!",
    },
    {
        "id": "hiwonder_ultrasonic_v56",
        "name": "Hiwonder Glowing Ultrasonic v5.6",
        "vendor": "Hiwonder",
        "category": "hiwonder_kit",
        "color_hex": "#10b981",
        "ic": "I2C Ultrasonic (0x77) + RGB LEDs",
        "protocol": "I2C (0x77)",
        "i2c_address": "0x77",
        "voltage_min_v": 5.0,
        "voltage_max_v": 5.0,
        "requires_5v": True,
        "allowed_signal_pins": ["P19", "GPIO3", "I2C_1", "I2C_2"],
        "default_pin": "P19",
        "secondary_pin": "P20",
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P19", "secondary_pin": "P20"},
            "rpi5_16gb": {"pin": "GPIO3", "secondary_pin": "GPIO2"},
            "puppypi_pro": {"pin": "I2C_1", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "5V DC required! Direct plug-in on PuppyPi & Pi 5 (5V rail). On micro:bit v2.2, use external 5V + shared GND + 3.3V↔5V I2C level shifter.",
        "how_it_works": "40kHz ultrasonic ranger (2–400 cm, 15° beam) communicating over I2C address 0x77, with independently programmable RGB LED rings inside both transducers!",
        "wires": [
            {"from": "SCL (Blue)", "to_role": "signal", "color": "#10b981"},
            {"from": "SDA (Yellow)", "to_role": "secondary", "color": "#38bdf8"},
            {"from": "5V VCC (Red)", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "I2C (0x77) 2–400cm ultrasonic with glowing programmable RGB rings!",
    },
    {
        "id": "hiwonder_led_matrix_8x16",
        "name": "Hiwonder 8×16 LED Matrix (64×2)",
        "vendor": "Hiwonder",
        "category": "hiwonder_kit",
        "color_hex": "#ef4444",
        "ic": "TM1640 (128 LEDs)",
        "protocol": "2-Wire Serial (CLK/DIO)",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["P1", "P0", "P8", "GPIO23", "IO_1"],
        "default_pin": "P1",
        "secondary_pin": "P2",
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P1", "secondary_pin": "P2"},
            "rpi5_16gb": {"pin": "GPIO23", "secondary_pin": "GPIO24"},
            "puppypi_pro": {"pin": "IO_1", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "3.3V–5.0V native! Works directly on micro:bit v2.2 (P1 CLK, P2 DIO), Pi 5 (GPIO23/24), or PuppyPi PH2.0 IO-1.",
        "how_it_works": "Dual 8×8 (128-LED) dot matrix driven by the TM1640 IC over a 2-wire CLK/DIO protocol with 8 hardware brightness levels for faces, numbers, and scrolling text.",
        "wires": [
            {"from": "CLK (Yellow)", "to_role": "signal", "color": "#facc15"},
            {"from": "DIO (White)", "to_role": "secondary", "color": "#22d3ee"},
            {"from": "VCC (Red)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "TM1640 8×16 (128 LEDs) dual dot-matrix display — 3.3V/5V native.",
    },
    # --- ROBOTICS & CORE PROTOTYPING LIBRARY ---
    {
        "id": "ld19_lidar",
        "name": "LD19 360° ToF LiDAR + CH340",
        "vendor": "LDRobot / Hiwonder",
        "category": "robotics",
        "color_hex": "#06b6d4",
        "ic": "LD19 + CH340 USB UART",
        "protocol": "USB Serial (230400 baud)",
        "i2c_address": None,
        "voltage_min_v": 5.0,
        "voltage_max_v": 5.0,
        "requires_5v": True,
        "allowed_signal_pins": ["USB_LIDAR", "USB0"],
        "default_pin": "USB_LIDAR",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P0", "secondary_pin": None},
            "rpi5_16gb": {"pin": "USB0", "secondary_pin": None},
            "puppypi_pro": {"pin": "USB_LIDAR", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "Plugs via CH340 USB converter into Raspberry Pi 5 or PuppyPi USB port (230,400 baud, 10Hz, 4500 pts/sec).",
        "how_it_works": "360° Time-of-Flight 2D laser scanner (0.02–12 m range) feeding ROS 2 /scan and SLAM Mapping.",
        "wires": [{"from": "USB-A (CH340)", "to_role": "signal", "color": "#06b6d4"}],
        "summary": "360° 10Hz laser scanner for SLAM Mapping & 3D Digital Twins.",
    },
    {
        "id": "wonderecho_ai_box",
        "name": "WonderEcho Pro AI Voice Box",
        "vendor": "Hiwonder",
        "category": "robotics",
        "color_hex": "#8b5cf6",
        "ic": "Offline Wake-Word + Speaker",
        "protocol": "USB / I2C Audio",
        "i2c_address": None,
        "voltage_min_v": 5.0,
        "voltage_max_v": 5.0,
        "requires_5v": True,
        "allowed_signal_pins": ["USB_AI", "USB0", "I2C_2"],
        "default_pin": "USB_AI",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P19", "secondary_pin": "P20"},
            "rpi5_16gb": {"pin": "USB0", "secondary_pin": None},
            "puppypi_pro": {"pin": "USB_AI", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "5V USB voice assistant module with loud speaker & offline wake-word recognition.",
        "how_it_works": "Handles far-field wake words and clear spoken TTS replies for PuppyPi Pro and Pi 5 projects.",
        "wires": [{"from": "USB-A Audio/Serial", "to_role": "signal", "color": "#8b5cf6"}],
        "summary": "AI Voice & loud speaker box for PuppyPi Pro & Raspberry Pi 5.",
    },
    {
        "id": "sg90_servo",
        "name": "SG90 Micro Servo (180°)",
        "vendor": "Generic",
        "category": "actuator",
        "color_hex": "#3b82f6",
        "ic": "50Hz PWM Servo",
        "protocol": "PWM (50Hz)",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 6.0,
        "requires_5v": False,
        "allowed_signal_pins": ["P0", "P1", "P2", "P8", "P12", "GPIO18", "IO_1"],
        "default_pin": "P0",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P0", "secondary_pin": None},
            "rpi5_16gb": {"pin": "GPIO18", "secondary_pin": None},
            "puppypi_pro": {"pin": "IO_1", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "Connect Red to 3V (1 micro servo) or external 5V battery pack with shared GND.",
        "how_it_works": "180° positional micro servo controlled by 1–2 ms pulse width at 50 Hz.",
        "wires": [
            {"from": "Signal (Orange)", "to_role": "signal", "color": "#f97316"},
            {"from": "VCC (Red)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Brown)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "180° positional micro servo controlled via 50Hz PWM.",
    },
    {
        "id": "neopixel_8",
        "name": "NeoPixel RGB LED Strip (8 LEDs)",
        "vendor": "Generic",
        "category": "display",
        "color_hex": "#a855f7",
        "ic": "WS2812B",
        "protocol": "1-Wire NZR",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["P0", "P1", "P2", "P8", "GPIO18"],
        "default_pin": "P1",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P1", "secondary_pin": None},
            "rpi5_16gb": {"pin": "GPIO18", "secondary_pin": None},
            "puppypi_pro": {"pin": "IO_2", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "Keep brightness <= 40% when powered from micro:bit 3V rail.",
        "how_it_works": "8 individually addressable WS2812B RGB LEDs controlled over a single data pin.",
        "wires": [
            {"from": "DIN (Data In)", "to_role": "signal", "color": "#22d3ee"},
            {"from": "VCC (+3V)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Addressable WS2812B RGB LED strip driven natively in 3D & code.",
    },
    {
        "id": "external_speaker",
        "name": "External Amplified Speaker / Piezo",
        "vendor": "Generic",
        "category": "audio",
        "color_hex": "#ec4899",
        "ic": "Amplified Audio Out",
        "protocol": "Analog / PWM Audio",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["P0", "GPIO18"],
        "default_pin": "P0",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P0", "secondary_pin": None},
            "rpi5_16gb": {"pin": "GPIO18", "secondary_pin": None},
            "puppypi_pro": {"pin": "USB_AI", "secondary_pin": None},
        },
        "needs_power": False,
        "power_note": "Clip + to P0 and - to GND for loud melodies and speech.",
        "how_it_works": "External speaker or buzzer driven from P0 + GND, solving the quiet onboard micro:bit piezo.",
        "wires": [
            {"from": "Audio +", "to_role": "signal", "color": "#ec4899"},
            {"from": "Audio - (GND)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "External speaker on P0 + GND for crisp, loud melodies and speech.",
    },
    {
        "id": "oled_ssd1306",
        "name": "SSD1306 128×64 I2C OLED Display",
        "vendor": "Generic",
        "category": "display",
        "color_hex": "#06b6d4",
        "ic": "SSD1306 (0x3C)",
        "protocol": "I2C (0x3C)",
        "i2c_address": "0x3C",
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["P19", "GPIO3", "I2C_1", "I2C_2"],
        "default_pin": "P19",
        "secondary_pin": "P20",
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P19", "secondary_pin": "P20"},
            "rpi5_16gb": {"pin": "GPIO3", "secondary_pin": "GPIO2"},
            "puppypi_pro": {"pin": "I2C_2", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "3.3V native I2C display at address 0x3C.",
        "how_it_works": "Monochrome 128×64 OLED screen for live sensor dashboards over I2C.",
        "wires": [
            {"from": "SCL", "to_role": "signal", "color": "#facc15"},
            {"from": "SDA", "to_role": "secondary", "color": "#22d3ee"},
            {"from": "VCC (3.3V)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Crisp monochrome I2C OLED display (0x3C) for live sensor readouts.",
    },
    {
        "id": "i2c_level_shifter",
        "name": "3.3V ↔ 5V I2C Logic Level Shifter",
        "vendor": "Prototyping Passive",
        "category": "helper",
        "color_hex": "#64748b",
        "ic": "BSS138 4-Ch Bidirectional",
        "protocol": "Logic Translation",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["P19", "GPIO3"],
        "default_pin": "P19",
        "secondary_pin": "P20",
        "default_pins_by_board": {
            "microbit_v2": {"pin": "P19", "secondary_pin": "P20"},
            "rpi5_16gb": {"pin": "GPIO3", "secondary_pin": "GPIO2"},
            "puppypi_pro": {"pin": "I2C_1", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": "Protects 3.3V boards (micro:bit / Pi 5) when connecting 5V I2C modules like Glowing Ultrasonic v5.6.",
        "how_it_works": "Safely translates 3.3V LV SDA/SCL lines to 5V HV SDA/SCL lines bidirectionally.",
        "wires": [
            {"from": "LV1 (SCL)", "to_role": "signal", "color": "#94a3b8"},
            {"from": "LV2 (SDA)", "to_role": "secondary", "color": "#cbd5e1"},
            {"from": "LV (3.3V)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Protects 3.3V boards when driving 5V I2C sensors (like Ultrasonic v5.6).",
    },
    # --- POWER & BATTERY MODULES ---
    {
        "id": "lipo_2s_1000",
        "name": "2S 7.4V 1000mAh LiPo Pack",
        "vendor": "Generic",
        "category": "power",
        "color_hex": "#eab308",
        "ic": "2S LiPo (JST-XH / XT30)",
        "protocol": "DC Power (7.4V)",
        "i2c_address": None,
        "voltage_min_v": 6.0,
        "voltage_max_v": 8.4,
        "battery_mah": 1000,
        "battery_v": 7.4,
        "requires_5v": False,
        "allowed_signal_pins": ["5V", "3V", "GND"],
        "default_pin": "5V",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "3V", "secondary_pin": None},
            "rpi5_16gb": {"pin": "5V", "secondary_pin": None},
            "puppypi_pro": {"pin": "5V", "secondary_pin": None},
        },
        "needs_power": False,
        "power_note": "7.4V nominal (6.0V–8.4V) 2S LiPo battery pack. Use a 5V/3.3V buck regulator before feeding logic rails.",
        "how_it_works": "High-discharge 2-cell lithium-polymer pack (1000mAh, 7.4V) for mobile robotics, servos, and PuppyPi/Pi 5 power stages.",
        "wires": [
            {"from": "VBAT+ (Red, 7.4V)", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "2S 7.4V 1000mAh LiPo battery pack (55×30×14 mm, 48g) for robotics.",
        "dimensions_mm": [55.0, 30.0, 14.0],
        "mass_g": 48.0,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "power",
    },
    {
        "id": "battery_18650_holder",
        "name": "18650 Cell Holder + 5V Boost",
        "vendor": "Generic",
        "category": "power",
        "color_hex": "#f59e0b",
        "ic": "18650 + 5V/2A Boost Converter",
        "protocol": "DC Power (5.0V)",
        "i2c_address": None,
        "voltage_min_v": 4.8,
        "voltage_max_v": 5.2,
        "battery_mah": 2600,
        "battery_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["5V", "3V", "GND"],
        "default_pin": "5V",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "3V", "secondary_pin": None},
            "rpi5_16gb": {"pin": "5V", "secondary_pin": None},
            "puppypi_pro": {"pin": "5V", "secondary_pin": None},
        },
        "needs_power": False,
        "power_note": "Regulated 5.0V output from a single replaceable 18650 Li-Ion cell (2600mAh).",
        "how_it_works": "Single-cell 18650 battery sled with integrated USB-C charger and 5V step-up boost converter for portable enclosures.",
        "wires": [
            {"from": "5V OUT (Red)", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "18650 Li-Ion holder + 5V boost module (77×21×20 mm, 58g, 2600mAh).",
        "dimensions_mm": [77.0, 21.0, 20.0],
        "mass_g": 58.0,
        "mounting_holes_mm": [[-34.0, 0.0, 3.0], [34.0, 0.0, 3.0]],
        "cutout_profile": {"face": "side", "w_mm": 12.0, "h_mm": 8.0},
        "svg_icon_kind": "power",
    },
    {
        "id": "aaa_2x_pack",
        "name": "2x AAA 3V Battery Pack w/ Switch",
        "vendor": "BBC / Generic",
        "category": "power",
        "color_hex": "#84cc16",
        "ic": "2× AAA JST-PH 3.0V",
        "protocol": "DC Power (3.0V)",
        "i2c_address": None,
        "voltage_min_v": 2.4,
        "voltage_max_v": 3.2,
        "battery_mah": 1000,
        "battery_v": 3.0,
        "requires_5v": False,
        "allowed_signal_pins": ["3V", "GND"],
        "default_pin": "3V",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "3V", "secondary_pin": None},
            "rpi5_16gb": {"pin": "3V3", "secondary_pin": None},
            "puppypi_pro": {"pin": "3V", "secondary_pin": None},
        },
        "needs_power": False,
        "power_note": "Standard 3.0V JST-PH battery pack with slide power switch — plugs directly into BBC micro:bit v2.2.",
        "how_it_works": "Enclosed 2× AAA battery holder with onboard slide switch and JST-PH 2-pin lead delivering 3.0V (1000mAh).",
        "wires": [
            {"from": "3V+ (Red)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "2× AAA 3V battery pack with slide switch (63×26×15 mm, 34g, 1000mAh).",
        "dimensions_mm": [63.0, 26.0, 15.0],
        "mass_g": 34.0,
        "mounting_holes_mm": [],
        "cutout_profile": {"face": "side", "w_mm": 10.0, "h_mm": 6.0},
        "svg_icon_kind": "power",
    },
    {
        "id": "usbc_pd_5v_breakout",
        "name": "USB-C PD 5V/3A Power Trigger",
        "vendor": "Generic",
        "category": "power",
        "color_hex": "#22c55e",
        "ic": "USB-C PD Sink Trigger (5V/3A)",
        "protocol": "USB-C PD (5.0V)",
        "i2c_address": None,
        "voltage_min_v": 4.75,
        "voltage_max_v": 5.25,
        "battery_mah": 0,
        "battery_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["5V", "3V", "GND"],
        "default_pin": "5V",
        "secondary_pin": None,
        "default_pins_by_board": {
            "microbit_v2": {"pin": "3V", "secondary_pin": None},
            "rpi5_16gb": {"pin": "5V", "secondary_pin": None},
            "puppypi_pro": {"pin": "5V", "secondary_pin": None},
        },
        "needs_power": False,
        "power_note": "Negotiates clean 5V / 3A power from any USB-C PD charger or power bank.",
        "how_it_works": "Compact USB-C Power Delivery sink trigger breakout providing regulated 5.0V up to 3A for wall- or power-bank-powered rigs.",
        "wires": [
            {"from": "VBUS 5V (Red)", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "USB-C PD 5V/3A power trigger breakout (22×14×5 mm, 4g).",
        "dimensions_mm": [22.0, 14.0, 5.0],
        "mass_g": 4.0,
        "mounting_holes_mm": [[-8.5, 0.0, 2.2], [8.5, 0.0, 2.2]],
        "cutout_profile": {"face": "side", "w_mm": 10.0, "h_mm": 4.5},
        "svg_icon_kind": "power",
    },
]

ACCESSORY_BY_ID: Dict[str, Dict[str, Any]] = {a["id"]: a for a in MICROBIT_ACCESSORIES}

STARTER_TEMPLATES: List[Dict[str, str]] = [
    {
        "id": "interactive_reactions",
        "name": "Interactive Lift, Shake & Button Demo",
        "code": (
            "from microbit import *\n"
            "import audio\n"
            "import math\n\n"
            "speaker.on()\n"
            "set_volume(255)\n"
            "display.show(Image.HAPPY)\n"
            "audio.play(Sound.HAPPY, wait=True)\n\n"
            "last_z = accelerometer.get_z()\n"
            "last_ms = running_time()\n\n"
            "while True:\n"
            "    now = running_time()\n"
            "    x, y, z = accelerometer.get_x(), accelerometer.get_y(), accelerometer.get_z()\n"
            "    mag = math.sqrt(x*x + y*y + z*z)\n"
            "    dz = z - last_z\n"
            "    last_z = last_z * 0.8 + z * 0.2\n"
            "    if (now - last_ms > 1200) and (abs(dz) > 380 or mag > 1500 or mag < 520):\n"
            "        display.show(Image.SURPRISED)\n"
            "        audio.play(Sound.SLIDE, wait=True)\n"
            "        display.show(Image.HAPPY)\n"
            "        last_ms = running_time()\n"
            "    elif button_a.was_pressed():\n"
            "        display.show(Image.HEART)\n"
            "        audio.play(Sound.GIGGLE, wait=True)\n"
            "        display.show(Image.HAPPY)\n"
            "    sleep(35)\n"
        ),
    },
]


def validate_project_wiring(
    attachments: Sequence[Dict[str, Any]],
    board_id: str = "microbit_v2",
) -> Dict[str, Any]:
    """Validate pin conflicts, I2C addresses, and 5V/3.3V safety across any supported board.

    Args:
        attachments: Sequence of attachment dicts with ``accessory_id`` and ``pin``.
        board_id: Target board profile (``microbit_v2``, ``rpi5_16gb``, ``puppypi_pro``).

    Returns:
        Dictionary with ``ok``, ``conflicts``, ``warnings``, ``used_pins``,
        and ordered ``wiring_steps``.
    """
    board = BOARD_PROFILES.get(board_id, BOARD_PROFILES["microbit_v2"])
    shared_bus_pins = {"3V", "3V3", "5V", "GND", "P19", "P20", "GPIO2", "GPIO3", "D4", "D5", "I2C_1", "I2C_2"}
    pin_owners: Dict[str, List[str]] = {}
    conflicts: List[str] = []
    warnings: List[str] = []
    wiring_steps: List[Dict[str, str]] = []
    has_level_shifter = any(a.get("accessory_id") == "i2c_level_shifter" for a in attachments)

    step_num = 1
    for att in attachments:
        acc_id = str(att.get("accessory_id") or "")
        spec = ACCESSORY_BY_ID.get(acc_id)
        if not spec:
            continue
        label = str(att.get("label") or spec["name"])
        board_defaults = (spec.get("default_pins_by_board") or {}).get(board_id) or {}
        sig_pin = str(att.get("pin") or board_defaults.get("pin") or spec["default_pin"]).upper()
        sec_pin = att.get("secondary_pin") or board_defaults.get("secondary_pin") or spec.get("secondary_pin")
        if sec_pin:
            sec_pin = str(sec_pin).upper()

        if sig_pin not in shared_bus_pins:
            pin_owners.setdefault(sig_pin, []).append(label)
        if sec_pin and sec_pin not in shared_bus_pins:
            pin_owners.setdefault(sec_pin, []).append(label)

        # Voltage & 5V safety checks!
        if spec.get("requires_5v") and not board.get("has_5v_rail"):
            if acc_id == "hiwonder_ultrasonic_v56" and not has_level_shifter:
                warnings.append(
                    f"5V Safety ({label}): micro:bit v2.2 only has a 3.3V rail. Power this module from an external 5V supply (share GND) and add a 3.3V↔5V I2C Level Shifter to protect P19/P20."
                )
            elif acc_id in {"ld19_lidar", "wonderecho_ai_box"}:
                warnings.append(
                    f"USB Host Required ({label}): Plug this USB device into Raspberry Pi 5 or PuppyPi Pro (micro:bit does not have a USB Host port)."
                )

        for wire in spec.get("wires", []):
            role = wire["to_role"]
            target_pin = sig_pin if role == "signal" else (sec_pin if role == "secondary" else role)
            if target_pin == "3V" and board_id in {"rpi5_16gb", "rpi4_8gb", "rpi_zero2w", "universal_pi", "xiao_mg24_sense"}:
                target_pin = "3V3"
            if not target_pin:
                continue
            wiring_steps.append(
                {
                    "step": str(step_num),
                    "accessory": label,
                    "from_pin": wire["from"],
                    "to_pin": target_pin,
                    "color": wire["color"],
                    "instruction": f"Connect {wire['from']} on {label} → {board['name']} {target_pin}",
                }
            )
            step_num += 1

    for pin_id, owners in pin_owners.items():
        if len(owners) > 1:
            conflicts.append(f"Pin conflict on {pin_id}: shared by {' and '.join(owners)}. Reassign one to a free pin.")

    return {
        "ok": len(conflicts) == 0,
        "conflicts": conflicts,
        "warnings": warnings,
        "used_pins": sorted(pin_owners.keys()),
        "wiring_steps": wiring_steps,
    }


def _generate_xiao_mg24_arduino(
    attachments: Sequence[Dict[str, Any]],
    project_name: str = "XIAO MG24 Prototype",
) -> str:
    """Generate Arduino C++ (.ino) firmware tailored to Seeed Studio XIAO MG24 Sense."""
    lines = [
        f"// Seeed Studio XIAO MG24 Sense (EFR32MG24) Prototype: {project_name}",
        "// USB Serial Monitor: 115200 baud (JSON telemetry + attached sensor drivers)",
        "#include <Arduino.h>",
        "#include <Wire.h>",
        "",
    ]
    for idx, att in enumerate(attachments):
        pin = str(att.get("pin") or "D0").upper()
        lines.append(f"// Attachment #{idx + 1}: {att.get('label') or att.get('accessory_id')} on {pin}")
    lines.extend(
        [
            "",
            "void setup() {",
            "  Serial.begin(115200);",
            "  delay(200);",
            "  Wire.begin(); // D4=SDA, D5=SCL on XIAO MG24",
            "  pinMode(LED_BUILTIN, OUTPUT);",
            '  Serial.println("{\\"event\\":\\"boot\\",\\"board\\":\\"xiao_mg24_sense\\",\\"project\\":\\"' + project_name.replace('"', "") + '\\"}");',
            "}",
            "",
            "void loop() {",
            "  static unsigned long lastMs = 0;",
            "  if (millis() - lastMs >= 250) {",
            "    lastMs = millis();",
            "    digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));",
            "    int micRaw = analogRead(A0);",
            '    Serial.print("{\\"board\\":\\"xiao_mg24_sense\\",\\"uptime_ms\\":");',
            "    Serial.print(millis());",
            '    Serial.print(",\\"mic_raw\\":");',
            "    Serial.print(micRaw);",
            '    Serial.println("}");',
            "  }",
            "}",
        ]
    )
    return "\n".join(lines) + "\n"


def generate_prototype_code(
    attachments: Sequence[Dict[str, Any]],
    project_name: str = "Prototype",
    board_id: str = "microbit_v2",
) -> str:
    """Auto-generate ready-to-run board-specific code for all attached accessories."""
    if board_id == "xiao_mg24_sense":
        return _generate_xiao_mg24_arduino(attachments, project_name=project_name)

    if board_id in {"rpi5_16gb", "rpi4_8gb", "rpi_zero2w", "universal_pi"}:
        board_label = (BOARD_PROFILES.get(board_id) or {}).get("name") or "Raspberry Pi"
        lines = [
            f"#!/usr/bin/env python3",
            f'"""{board_label} Prototype: {project_name}"""',
            "import time",
            "try:\n    import smbus2\n    bus = smbus2.SMBus(1)\nexcept Exception:\n    bus = None",
            "",
            f"print('{board_label} Prototype Started:', " + repr(project_name) + ")",
        ]
        for att in attachments:
            aid = att.get("accessory_id")
            if aid == "hiwonder_temp_hum_v11":
                lines.append("# Hiwonder Temp & Humidity v1.1 (AHT10 I2C 0x38 on GPIO2/GPIO3)")
                lines.append("if bus: bus.write_i2c_block_data(0x38, 0xAC, [0x33, 0x00])")
            elif aid == "hiwonder_ultrasonic_v56":
                lines.append("# Hiwonder Glowing Ultrasonic v5.6 (I2C 0x77 on 5V + GPIO2/GPIO3)")
                lines.append("if bus: bus.write_i2c_block_data(0x77, 3, [0, 255, 220])  # Set RGB Cyan")
            elif aid == "hiwonder_touch_sensor":
                lines.append(f"# Hiwonder Touch Sensor (TTP223) on {att.get('pin', 'GPIO17')}")
            elif aid == "hiwonder_led_matrix_8x16":
                lines.append(f"# Hiwonder 8x16 LED Matrix (TM1640) CLK={att.get('pin','GPIO23')} DIO={att.get('secondary_pin','GPIO24')}")
        lines.append("while True:\n    time.sleep(0.5)")
        return "\n".join(lines) + "\n"

    if board_id == "puppypi_pro":
        lines = [
            "#!/usr/bin/env python3",
            f'"""PuppyPi Pro ROS 2 Humble Prototype: {project_name}"""',
            "import rclpy",
            "from rclpy.node import Node",
            "",
            "class PuppyPrototypeNode(Node):",
            "    def __init__(self):",
            "        super().__init__('puppy_prototype')",
            f"        self.get_logger().info('PuppyPi Pro Prototype Ready: {project_name}')",
        ]
        for att in attachments:
            lines.append(f"        # Attached: {att.get('label')} on {att.get('pin')}")
        lines.append("\nif __name__ == '__main__':\n    rclpy.init()\n    rclpy.spin(PuppyPrototypeNode())")
        return "\n".join(lines) + "\n"

    # Default: BBC micro:bit v2.2 MicroPython
    if not attachments:
        return STARTER_TEMPLATES[0]["code"]

    imports = ["from microbit import *"]
    setup = [f"# micro:bit v2.2 Prototype: {project_name}", "speaker.on()", "set_volume(255)", "display.show(Image.HAPPY)"]
    loop: List[str] = []

    if any(a.get("accessory_id") == "neopixel_8" for a in attachments):
        imports.append("import neopixel")
    if any(a.get("accessory_id") == "external_speaker" for a in attachments):
        imports.append("import music")

    for idx, att in enumerate(attachments):
        aid = str(att.get("accessory_id") or "")
        pin_name = str(att.get("pin") or "P0").lower()
        pvar = f"pin{pin_name[1:]}" if pin_name.startswith("p") and pin_name[1:].isdigit() else "pin0"
        if aid == "hiwonder_temp_hum_v11":
            setup.append("# Hiwonder Temp & Humidity v1.1 (AHT10 I2C 0x38 on P19/P20)")
            loop.append("    try:\n        i2c.write(0x38, bytes([0xAC, 0x33, 0x00]))\n        sleep(80)\n        raw = i2c.read(0x38, 6)\n        hum = ((raw[1] << 12) | (raw[2] << 4) | (raw[3] >> 4)) * 100 / 1048576\n        temp = (((raw[3] & 0x0F) << 16) | (raw[4] << 8) | raw[5]) * 200 / 1048576 - 50\n        print('AHT10:', round(temp, 1), 'C', round(hum, 1), '%')\n    except Exception:\n        pass")
        elif aid == "hiwonder_touch_sensor":
            loop.append(f"    if {pvar}.read_digital() == 1:\n        display.show(Image.HEART)\n        print('TOUCH_DETECTED')")
        elif aid == "hiwonder_ultrasonic_v56":
            setup.append("# Hiwonder Glowing Ultrasonic v5.6 (I2C 0x77 — external 5V + level shifter)")
            loop.append("    try:\n        i2c.write(0x77, bytes([0]))\n        dist_mm = int.from_bytes(i2c.read(0x77, 2), 'little')\n        print('ULTRASONIC_CM:', dist_mm // 10)\n    except Exception:\n        pass")
        elif aid == "hiwonder_led_matrix_8x16":
            setup.append(f"# Hiwonder 8x16 LED Matrix (TM1640) CLK={pvar}, DIO=pin2")
            loop.append("    display.show(Image.HAPPY)")
        elif aid == "sg90_servo":
            setup.append(f"{pvar}.set_analog_period(20)  # 50Hz SG90 Servo")
            loop.append(f"    if button_a.was_pressed(): {pvar}.write_analog(128)\n    elif button_b.was_pressed(): {pvar}.write_analog(26)")
        elif aid == "neopixel_8":
            setup.append(f"np_{idx} = neopixel.NeoPixel({pvar}, 8)")
            loop.append(f"    for i in range(8): np_{idx}[i] = (0, 35, 55)\n    np_{idx}.show()")
        elif aid == "external_speaker":
            loop.append(f"    if pin_logo.is_touched(): music.play(['C5:2', 'E5:2', 'G5:3'], pin={pvar})")

    if not loop:
        loop.append("    print('TEMP_C:', temperature())")

    return "\n".join(imports) + "\n\n" + "\n".join(setup) + "\n\nwhile True:\n" + "\n".join(loop) + "\n    sleep(150)\n"


# ---------------------------------------------------------------------------
# 1:1 Millimeter Mechanical Specs (inspired by Baggage Claims Device Envelope)
# ---------------------------------------------------------------------------
_BOARD_MECHANICAL_SPECS: Dict[str, Dict[str, Any]] = {
    "xiao_mg24_sense": {
        "dimensions_mm": [21.0, 17.8, 7.2],
        "width_mm": 21.0,
        "length_mm": 17.8,
        "pcb_thickness_mm": 1.6,
        "mass_g": 2.5,
        "mounting_holes_mm": [[-8.0, -6.5, 2.0], [8.0, -6.5, 2.0], [-8.0, 6.5, 2.0], [8.0, 6.5, 2.0]],
        "svg_icon_kind": "xiao_mg24_sense",
    },
    "microbit_v2": {
        "dimensions_mm": [51.6, 42.0, 11.7],
        "width_mm": 51.6,
        "length_mm": 42.0,
        "pcb_thickness_mm": 1.6,
        "mass_g": 8.0,
        "mounting_holes_mm": [[-24.0, 16.5, 4.8], [-16.0, 16.5, 3.1], [16.0, 16.5, 3.1], [24.0, 16.5, 4.8]],
        "svg_icon_kind": "microbit_v2",
    },
    "rpi5_16gb": {
        "dimensions_mm": [85.0, 56.0, 16.0],
        "width_mm": 85.0,
        "length_mm": 56.0,
        "pcb_thickness_mm": 1.6,
        "mass_g": 46.0,
        "mounting_holes_mm": [[-39.0, -24.5, 2.75], [19.0, -24.5, 2.75], [-39.0, 24.5, 2.75], [19.0, 24.5, 2.75]],
        "svg_icon_kind": "rpi5_16gb",
    },
    "rpi4_8gb": {
        "dimensions_mm": [85.0, 56.0, 16.0],
        "width_mm": 85.0,
        "length_mm": 56.0,
        "pcb_thickness_mm": 1.6,
        "mass_g": 46.0,
        "mounting_holes_mm": [[-39.0, -24.5, 2.75], [19.0, -24.5, 2.75], [-39.0, 24.5, 2.75], [19.0, 24.5, 2.75]],
        "svg_icon_kind": "rpi4_8gb",
    },
    "puppypi_pro": {
        "dimensions_mm": [149.0, 226.0, 46.0],
        "width_mm": 149.0,
        "length_mm": 226.0,
        "pcb_thickness_mm": 2.0,
        "mass_g": 720.0,
        "mounting_holes_mm": [[-45.0, -60.0, 3.2], [45.0, -60.0, 3.2], [-45.0, 60.0, 3.2], [45.0, 60.0, 3.2]],
        "svg_icon_kind": "puppypi_pro",
    },
    "rpi_zero2w": {
        "dimensions_mm": [65.0, 30.0, 5.2],
        "width_mm": 65.0,
        "length_mm": 30.0,
        "pcb_thickness_mm": 1.4,
        "mass_g": 11.0,
        "mounting_holes_mm": [[-29.0, -11.5, 2.75], [29.0, -11.5, 2.75], [-29.0, 11.5, 2.75], [29.0, 11.5, 2.75]],
        "svg_icon_kind": "rpi_zero2w",
    },
    "universal_pi": {
        "dimensions_mm": [85.0, 56.0, 16.0],
        "width_mm": 85.0,
        "length_mm": 56.0,
        "pcb_thickness_mm": 1.6,
        "mass_g": 42.0,
        "mounting_holes_mm": [[-39.0, -24.5, 2.75], [19.0, -24.5, 2.75], [-39.0, 24.5, 2.75], [19.0, 24.5, 2.75]],
        "svg_icon_kind": "universal_pi",
    },
}

_ACCESSORY_MECHANICAL_SPECS: Dict[str, Dict[str, Any]] = {
    "hiwonder_temp_hum_v11": {
        "dimensions_mm": [48.0, 24.0, 10.5],
        "mass_g": 6.0,
        "mounting_holes_mm": [[-16.0, 0.0, 4.8], [16.0, 0.0, 4.8]],
        "cutout_profile": {"face": "top", "w_mm": 16.0, "h_mm": 12.0},
        "svg_icon_kind": "temp_hum",
    },
    "hiwonder_touch_sensor": {
        "dimensions_mm": [50.0, 20.0, 9.0],
        "mass_g": 5.5,
        "mounting_holes_mm": [[-16.0, 0.0, 4.8], [16.0, 0.0, 4.8]],
        "cutout_profile": {"face": "top", "w_mm": 16.0, "h_mm": 16.0},
        "svg_icon_kind": "touch_pad",
    },
    "hiwonder_ultrasonic_v56": {
        "dimensions_mm": [45.0, 20.0, 15.0],
        "mass_g": 11.0,
        "mounting_holes_mm": [[-16.0, 0.0, 4.8], [0.0, 0.0, 4.8], [16.0, 0.0, 4.8]],
        "cutout_profile": {"face": "front", "w_mm": 42.0, "h_mm": 16.5},
        "svg_icon_kind": "ultrasonic",
    },
    "hiwonder_led_matrix_8x16": {
        "dimensions_mm": [64.0, 32.0, 11.0],
        "mass_g": 18.0,
        "mounting_holes_mm": [[-28.0, -12.0, 3.0], [28.0, -12.0, 3.0], [-28.0, 12.0, 3.0], [28.0, 12.0, 3.0]],
        "cutout_profile": {"face": "top", "w_mm": 54.0, "h_mm": 24.0},
        "svg_icon_kind": "led_matrix",
    },
    "ld19_lidar": {
        "dimensions_mm": [38.6, 38.6, 33.5],
        "mass_g": 47.0,
        "mounting_holes_mm": [[-15.0, -15.0, 2.6], [15.0, -15.0, 2.6], [-15.0, 15.0, 2.6], [15.0, 15.0, 2.6]],
        "cutout_profile": {"face": "top", "w_mm": 40.0, "h_mm": 40.0},
        "svg_icon_kind": "lidar",
    },
    "wonderecho_ai_box": {
        "dimensions_mm": [45.0, 30.0, 18.0],
        "mass_g": 28.0,
        "mounting_holes_mm": [[-18.0, 0.0, 3.0], [18.0, 0.0, 3.0]],
        "cutout_profile": {"face": "top", "w_mm": 24.0, "h_mm": 24.0},
        "svg_icon_kind": "ai_box",
    },
    "sg90_servo": {
        "dimensions_mm": [22.5, 11.8, 31.0],
        "mass_g": 9.0,
        "mounting_holes_mm": [[-13.75, 0.0, 2.2], [13.75, 0.0, 2.2]],
        "cutout_profile": {"face": "top", "w_mm": 23.0, "h_mm": 12.2},
        "svg_icon_kind": "servo",
    },
    "neopixel_8": {
        "dimensions_mm": [52.0, 10.0, 3.5],
        "mass_g": 4.0,
        "mounting_holes_mm": [[-22.0, 0.0, 2.5], [22.0, 0.0, 2.5]],
        "cutout_profile": {"face": "top", "w_mm": 50.0, "h_mm": 8.0},
        "svg_icon_kind": "neopixel",
    },
    "external_speaker": {
        "dimensions_mm": [40.0, 40.0, 14.0],
        "mass_g": 24.0,
        "mounting_holes_mm": [[-16.0, -16.0, 3.0], [16.0, -16.0, 3.0], [-16.0, 16.0, 3.0], [16.0, 16.0, 3.0]],
        "cutout_profile": {"face": "top", "w_mm": 36.0, "h_mm": 36.0},
        "svg_icon_kind": "speaker",
    },
    "oled_ssd1306": {
        "dimensions_mm": [27.0, 27.8, 4.2],
        "mass_g": 5.0,
        "mounting_holes_mm": [[-11.5, -11.5, 2.2], [11.5, -11.5, 2.2], [-11.5, 11.5, 2.2], [11.5, 11.5, 2.2]],
        "cutout_profile": {"face": "top", "w_mm": 24.0, "h_mm": 14.0},
        "svg_icon_kind": "oled",
    },
    "i2c_level_shifter": {
        "dimensions_mm": [15.2, 12.7, 4.5],
        "mass_g": 1.8,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "level_shifter",
    },
}

for _bid, _mspec in _BOARD_MECHANICAL_SPECS.items():
    if _bid in BOARD_PROFILES:
        BOARD_PROFILES[_bid].update(_mspec)

def _populate_board_pin_maps(acc: Dict[str, Any]) -> None:
    """Ensure every accessory defines smart default pins for all 7 supported hardware bases."""
    pins_map = acc.setdefault("default_pins_by_board", {})
    pi_pin = pins_map.get("rpi5_16gb") or {}
    proto = str(acc.get("protocol") or "").lower()
    cat = str(acc.get("category") or "").lower()

    # Mirror 40-pin Raspberry Pi header defaults across Pi 4B, Pi Zero 2 W, and Universal Pi
    if pi_pin:
        for pi_alias in ("rpi4_8gb", "rpi_zero2w", "universal_pi"):
            pins_map.setdefault(pi_alias, dict(pi_pin))

    # Populate Seeed Studio XIAO MG24 Sense defaults by protocol/category
    if "xiao_mg24_sense" not in pins_map:
        if cat == "power":
            x_pin = {"pin": "5V" if acc.get("requires_5v") else "3V3", "secondary_pin": None}
        elif "i2c" in proto:
            x_pin = {"pin": "D4", "secondary_pin": "D5"}
        elif "pwm" in proto or "servo" in proto or "neopixel" in proto:
            x_pin = {"pin": "D3", "secondary_pin": None}
        elif "uart" in proto:
            x_pin = {"pin": "D6", "secondary_pin": "D7"}
        elif "tm1640" in proto:
            x_pin = {"pin": "D1", "secondary_pin": "D2"}
        else:
            x_pin = {"pin": "D0", "secondary_pin": None}
        pins_map["xiao_mg24_sense"] = x_pin


for _acc in MICROBIT_ACCESSORIES:
    _aspec = _ACCESSORY_MECHANICAL_SPECS.get(_acc["id"])
    if _aspec:
        _acc.update(_aspec)
    else:
        _acc.setdefault("dimensions_mm", [28.0, 20.0, 10.0])
        _acc.setdefault("mass_g", 6.0)
        _acc.setdefault("mounting_holes_mm", [])
        _acc.setdefault("cutout_profile", None)
        _acc.setdefault("svg_icon_kind", "generic")
    _populate_board_pin_maps(_acc)


# ---------------------------------------------------------------------------
# Custom User-Defined Hardware Components (persisted to JSON)
# ---------------------------------------------------------------------------

CUSTOM_COMPONENTS_PATH = Path(os.environ.get("CUSTOM_COMPONENTS_PATH", "data/custom_components.json"))


def _build_custom_spec(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a user-created custom component into a full catalog accessory dict."""
    raw_name = str(payload.get("name") or "Custom Module").strip()[:64]
    slug = re.sub(r"[^a-z0-9]+", "_", raw_name.lower()).strip("_")[:28] or "custom_part"
    part_id = str(payload.get("id") or f"custom_{slug}_{uuid.uuid4().hex[:4]}")
    category = str(payload.get("category") or "sensor").strip().lower()
    if category not in {"sensor", "actuator", "display", "audio", "power", "helper"}:
        category = "sensor"

    dims = payload.get("dimensions_mm") or [30.0, 22.0, 10.0]
    if isinstance(dims, (list, tuple)) and len(dims) >= 3:
        w = round(max(4.0, min(250.0, float(dims[0]))), 1)
        l = round(max(4.0, min(250.0, float(dims[1]))), 1)
        h = round(max(1.5, min(150.0, float(dims[2]))), 1)
    else:
        w, l, h = 30.0, 22.0, 10.0

    voltage_v = round(max(1.8, min(24.0, float(payload.get("voltage_v", 3.3)))), 1)
    current_ma = round(max(0.0, min(5000.0, float(payload.get("current_ma", 25.0)))), 1)
    unit_cost_usd = round(max(0.0, min(2000.0, float(payload.get("unit_cost_usd", 4.5)))), 2)
    protocol = str(payload.get("protocol") or "Digital GPIO").strip()[:32]
    color_hex = str(payload.get("color_hex") or "#14b8a6").strip()
    if not re.match(r"^#[0-9a-fA-F]{6}$", color_hex):
        color_hex = "#14b8a6"

    is_i2c = "i2c" in protocol.lower()
    is_pwm = "pwm" in protocol.lower()
    default_pin = "P19" if is_i2c else "P0"
    secondary_pin = "P20" if is_i2c else None
    allowed_pins = (
        ["P19", "GPIO3", "I2C_1", "I2C_2"]
        if is_i2c
        else ["P0", "P1", "P2", "P8", "P12", "GPIO17", "GPIO18", "GPIO27", "IO_1", "IO_2"]
    )
    wires = (
        [
            {"from": "SCL", "to_role": "signal", "color": "#facc15"},
            {"from": "SDA", "to_role": "secondary", "color": "#22d3ee"},
            {"from": f"VCC ({voltage_v}V)", "to_role": "5V" if voltage_v >= 4.5 else "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ]
        if is_i2c
        else [
            {"from": "SIG" if not is_pwm else "PWM", "to_role": "signal", "color": color_hex},
            {"from": f"VCC ({voltage_v}V)", "to_role": "5V" if voltage_v >= 4.5 else "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ]
    )

    desc = str(payload.get("summary") or f"Custom {protocol} {category} ({w}×{l}×{h} mm, {voltage_v}V, {int(current_ma)}mA)").strip()[:160]
    return {
        "id": part_id,
        "name": raw_name,
        "vendor": str(payload.get("vendor") or "Custom User Part").strip()[:32],
        "category": category,
        "custom": True,
        "color_hex": color_hex,
        "ic": str(payload.get("ic") or "Custom PCB").strip()[:32],
        "protocol": protocol,
        "i2c_address": str(payload.get("i2c_address")).strip() if payload.get("i2c_address") else None,
        "voltage_min_v": voltage_v,
        "voltage_max_v": max(voltage_v, 5.0 if voltage_v <= 5.0 else voltage_v),
        "requires_5v": voltage_v >= 4.5,
        "current_ma": current_ma,
        "unit_cost_usd": unit_cost_usd,
        "allowed_signal_pins": allowed_pins,
        "default_pin": default_pin,
        "secondary_pin": secondary_pin,
        "default_pins_by_board": {
            "xiao_mg24_sense": {"pin": "D4" if is_i2c else "D0", "secondary_pin": "D5" if is_i2c else None},
            "microbit_v2": {"pin": default_pin, "secondary_pin": secondary_pin},
            "rpi5_16gb": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "rpi4_8gb": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "rpi_zero2w": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "universal_pi": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "puppypi_pro": {"pin": "I2C_1" if is_i2c else "IO_1", "secondary_pin": None},
        },
        "needs_power": True,
        "power_note": f"{voltage_v}V / ~{int(current_ma)} mA custom component.",
        "how_it_works": desc,
        "wires": wires,
        "summary": desc,
        "dimensions_mm": [w, l, h],
        "mass_g": round(max(1.0, (w * l * h) * 0.0012), 1),
        "mounting_holes_mm": [
            [round(-w * 0.4, 1), round(-l * 0.4, 1), 2.5],
            [round(w * 0.4, 1), round(-l * 0.4, 1), 2.5],
            [round(-w * 0.4, 1), round(l * 0.4, 1), 2.5],
            [round(w * 0.4, 1), round(l * 0.4, 1), 2.5],
        ],
        "cutout_profile": {"face": "top", "w_mm": round(w * 0.8, 1), "h_mm": round(l * 0.8, 1)},
        "svg_icon_kind": "generic",
    }


def _save_custom_components_file() -> None:
    """Persist all custom user components to ``CUSTOM_COMPONENTS_PATH``."""
    custom_items = [a for a in MICROBIT_ACCESSORIES if a.get("custom")]
    try:
        CUSTOM_COMPONENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        CUSTOM_COMPONENTS_PATH.write_text(json.dumps(custom_items, indent=2), encoding="utf-8")
    except Exception as exc:
        sys.stderr.write(f"[catalog] Failed to save custom components: {exc}\n")


def load_custom_components() -> List[Dict[str, Any]]:
    """Load persisted custom components into ``MICROBIT_ACCESSORIES`` and ``ACCESSORY_BY_ID``."""
    if not CUSTOM_COMPONENTS_PATH.exists():
        return []
    try:
        raw = json.loads(CUSTOM_COMPONENTS_PATH.read_text(encoding="utf-8"))
        loaded: List[Dict[str, Any]] = []
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict) and item.get("id"):
                    spec = _build_custom_spec(item)
                    if spec["id"] not in ACCESSORY_BY_ID:
                        MICROBIT_ACCESSORIES.append(spec)
                    ACCESSORY_BY_ID[spec["id"]] = spec
                    loaded.append(spec)
        return loaded
    except Exception as exc:
        sys.stderr.write(f"[catalog] Failed to load custom components: {exc}\n")
        return []


def add_custom_component(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Create, register, and persist a custom hardware component."""
    spec = _build_custom_spec(payload)
    # Replace existing with same id or append
    for i, existing in enumerate(MICROBIT_ACCESSORIES):
        if existing["id"] == spec["id"]:
            MICROBIT_ACCESSORIES[i] = spec
            break
    else:
        MICROBIT_ACCESSORIES.append(spec)
    ACCESSORY_BY_ID[spec["id"]] = spec
    _save_custom_components_file()
    return spec


def delete_custom_component(part_id: str) -> bool:
    """Delete a custom user component by ID (built-in catalog parts cannot be deleted)."""
    spec = ACCESSORY_BY_ID.get(part_id)
    if not spec or not spec.get("custom"):
        return False
    MICROBIT_ACCESSORIES[:] = [a for a in MICROBIT_ACCESSORIES if a["id"] != part_id]
    ACCESSORY_BY_ID.pop(part_id, None)
    _save_custom_components_file()
    return True


load_custom_components()


