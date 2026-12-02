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
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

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

XIAO_BOARD_IDS: frozenset[str] = frozenset({"xiao_mg24_sense", "xiao_esp32s3", "xiao_nrf52840"})
XIAO_BOARD_IDS: frozenset[str] = frozenset({"xiao_mg24_sense", "xiao_esp32s3", "xiao_esp32s3_sense", "xiao_nrf52840"})

ESP32_CAM_PINS: List[Dict[str, Any]] = [
    {"id": "5V", "label": "5V Input (2A min)", "pad_type": "power", "x_mm": -10.5, "capabilities": ["5V Regulated Power In"], "voltage": "5.0V", "max_ma": 2000, "notes": "Connect clean 5V >= 2A supply to prevent OV2640 Wi-Fi camera brownouts."},
    {"id": "3V3", "label": "3.3V Output Rail", "pad_type": "power", "x_mm": -8.0, "capabilities": ["3.3V Regulated Power Out"], "voltage": "3.3V", "max_ma": 500, "notes": "3.3V sensor logic rail."},
    {"id": "IO12", "label": "IO12 (HS2_DATA2)", "pad_type": "gpio", "x_mm": -5.5, "capabilities": ["Digital I/O", "PWM", "I2C SDA"], "voltage": "3.3V", "max_ma": 20, "notes": "Boot strapping pin (keep LOW at boot). Safe for general I/O after boot."},
    {"id": "IO13", "label": "IO13 (HS2_DATA3)", "pad_type": "gpio", "x_mm": -3.0, "capabilities": ["Digital I/O", "Analog ADC", "PWM", "I2C SCL"], "voltage": "3.3V", "max_ma": 20, "notes": "General Digital I/O & ADC2."},
    {"id": "IO14", "label": "IO14 (HS2_CLK)", "pad_type": "i2c", "x_mm": -0.5, "capabilities": ["Digital I/O", "I2C SDA", "PWM"], "voltage": "3.3V", "max_ma": 20, "notes": "Software I2C SDA (or SD_CLK when microSD unused)."},
    {"id": "IO15", "label": "IO15 (HS2_CMD)", "pad_type": "i2c", "x_mm": 2.0, "capabilities": ["Digital I/O", "I2C SCL", "PWM"], "voltage": "3.3V", "max_ma": 20, "notes": "Software I2C SCL (or SD_CMD when microSD unused)."},
    {"id": "IO2", "label": "IO2 (Onboard LED)", "pad_type": "pwm", "x_mm": 4.5, "capabilities": ["Digital I/O", "PWM"], "voltage": "3.3V", "max_ma": 20, "notes": "Boot strapping pin; free PWM/GPIO when SD disabled."},
    {"id": "IO4", "label": "IO4 (Flash LED)", "pad_type": "pwm", "x_mm": 7.0, "capabilities": ["Digital I/O", "PWM", "High-Power LED"], "voltage": "3.3V", "max_ma": 20, "notes": "Drives onboard bright white camera flash LED."},
    {"id": "U0T", "label": "U0TX (GPIO1)", "pad_type": "uart", "x_mm": 8.5, "capabilities": ["UART TX", "Digital I/O"], "voltage": "3.3V", "max_ma": 20, "notes": "UART0 TX for USB-TTL programmer / serial telemetry."},
    {"id": "U0R", "label": "U0RX (GPIO3)", "pad_type": "uart", "x_mm": 10.0, "capabilities": ["UART RX", "Digital I/O"], "voltage": "3.3V", "max_ma": 20, "notes": "UART0 RX for USB-TTL programmer."},
    {"id": "GND", "label": "GND (Common)", "pad_type": "ground", "x_mm": 12.0, "capabilities": ["Common Ground (0V)"], "voltage": "0V", "max_ma": 2000, "notes": "Common ground reference."},
]

XIAO_ESP32S3_PINS: List[Dict[str, Any]] = [
    {"id": "D0", "label": "D0 / A0 (GPIO1)", "pad_type": "pwm", "x_mm": -7.5, "capabilities": ["Digital I/O", "Analog ADC", "Touch", "PWM"], "voltage": "3.3V", "max_ma": 28, "notes": "Left Header Pin 1 — FSR Handle Sensor ADC divider input or On/Off/Volume button."},
    {"id": "D1", "label": "D1 / A1 (GPIO2 · I2S BCLK)", "pad_type": "gpio", "x_mm": -5.5, "capabilities": ["Digital I/O", "Analog ADC", "PWM", "I2S BCLK"], "voltage": "3.3V", "max_ma": 28, "notes": "Left Header Pin 2 — I2S Bit Clock (MAX98357A BCLK) or Digital I/O."},
    {"id": "D2", "label": "D2 / A2 (GPIO3 · I2S LRC)", "pad_type": "gpio", "x_mm": -3.5, "capabilities": ["Digital I/O", "Analog ADC", "PWM", "I2S LRC"], "voltage": "3.3V", "max_ma": 28, "notes": "Left Header Pin 3 — I2S Word Select (MAX98357A LRC) or Digital I/O."},
    {"id": "D3", "label": "D3 / A3 (GPIO4 · I2S DIN)", "pad_type": "pwm", "x_mm": -1.5, "capabilities": ["Digital I/O", "Analog ADC", "PWM", "I2S DIN", "NeoPixel"], "voltage": "3.3V", "max_ma": 28, "notes": "Left Header Pin 4 — I2S Data Out (MAX98357A DIN), PWM, or NeoPixels."},
    {"id": "D4", "label": "D4 / SDA (GPIO5)", "pad_type": "i2c", "x_mm": 0.5, "capabilities": ["I2C Data (SDA)", "Digital I/O", "Analog ADC"], "voltage": "3.3V", "max_ma": 28, "notes": "Hardware I2C SDA (LSM6DS3 IMU 0x6A, MPU-6050 0x68, AHT10 0x38, OLED 0x3C)."},
    {"id": "D5", "label": "D5 / SCL (GPIO6)", "pad_type": "i2c", "x_mm": 2.5, "capabilities": ["I2C Clock (SCL)", "Digital I/O", "Analog ADC"], "voltage": "3.3V", "max_ma": 28, "notes": "Hardware I2C SCL — pair with D4 SDA."},
    {"id": "D6", "label": "D6 / TX (GPIO43)", "pad_type": "uart", "x_mm": 4.2, "capabilities": ["UART TX", "Digital I/O"], "voltage": "3.3V", "max_ma": 28, "notes": "Hardware UART TX (DFPlayer Mini / WT588F02B-8S voice module RX)."},
    {"id": "D7", "label": "D7 / RX (GPIO44)", "pad_type": "uart", "x_mm": 5.8, "capabilities": ["UART RX", "Digital I/O"], "voltage": "3.3V", "max_ma": 28, "notes": "Hardware UART RX (DFPlayer Mini / WT588F02B-8S TX)."},
    {"id": "D8", "label": "D8 / SCK (GPIO7)", "pad_type": "gpio", "x_mm": 7.2, "capabilities": ["SPI SCK", "Digital I/O", "PWM"], "voltage": "3.3V", "max_ma": 28, "notes": "Hardware SPI SCK / General GPIO."},
    {"id": "D9", "label": "D9 / MISO (GPIO8)", "pad_type": "gpio", "x_mm": 7.9, "capabilities": ["SPI MISO", "Digital I/O", "PWM"], "voltage": "3.3V", "max_ma": 28, "notes": "Hardware SPI MISO / General GPIO."},
    {"id": "D10", "label": "D10 / MOSI (GPIO9)", "pad_type": "pwm", "x_mm": 8.6, "capabilities": ["SPI MOSI", "Hardware PWM", "Servo"], "voltage": "3.3V", "max_ma": 28, "notes": "Right Header PWM / SPI MOSI."},
    {"id": "3V3", "label": "3V3 Regulated Out (700mA)", "pad_type": "power", "x_mm": -6.0, "capabilities": ["3.3V Regulated Power Out (700mA max)"], "voltage": "3.3V", "max_ma": 700, "notes": "Onboard 3.3V LDO + Li-Po charge-regulated rail for sensors and MAX98357A logic."},
    {"id": "5V", "label": "5V VBUS / Li-Po Supply", "pad_type": "power", "x_mm": -4.0, "capabilities": ["5V USB-C VBUS / Li-Po Rail"], "voltage": "5.0V", "max_ma": 700, "notes": "USB-C 5V VBUS supply pin & onboard Li-Po battery charge management."},
    {"id": "GND", "label": "GND (Common)", "pad_type": "ground", "x_mm": 6.0, "capabilities": ["Common Ground (0V)"], "voltage": "0V", "max_ma": 1500, "notes": "Common ground reference."},
]

BOARD_PROFILES: Dict[str, Dict[str, Any]] = {
    "xiao_esp32s3": {
        "id": "xiao_esp32s3",
        "name": "Seeed Studio XIAO ESP32S3 (Pre-Soldered X004IJNBVP)",
        "short_name": "XIAO ESP32S3",
        "sku": "X004IJNBVP",
        "in_stock": True,
        "on_hand_qty": 3,
        "order_status": "Delivered",
        "category": "mcu",
        "mcu": "Espressif ESP32-S3R8 Dual-Core LX7 @ 240MHz (8MB Flash, 8MB PSRAM, Pre-Soldered X004IJNBVP)",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Arduino C++ (.ino)",
        "deploy_mode": "usb_arduino",
        "usb_ids": {"vid": "0x303A", "pid": "0x1001", "product": "Seeed Studio XIAO ESP32S3 (X004IJNBVP)"},
        "pins": XIAO_ESP32S3_PINS,
        "sensors": ["Built-in Li-Po Charger", "Pre-Soldered 2.54mm Headers", "I2S Audio", "12-bit ADC", "Touch"],
        "wireless": ["Wi-Fi 2.4 GHz", "Bluetooth 5.0 LE (Mesh/Banter)"],
    },
    "xiao_esp32s3_sense": {
        "id": "xiao_esp32s3_sense",
        "name": "Seeed Studio XIAO ESP32S3 Sense (Camera + Mic + SD)",
        "short_name": "XIAO S3 Sense",
        "in_stock": True,
        "on_hand_qty": 2,
        "order_status": "Ordered Nov 26",
        "category": "mcu",
        "mcu": "Espressif ESP32-S3R8 @ 240MHz + OV2640 Camera + Digital PDM Mic + microSD Slot",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Arduino C++ (.ino)",
        "deploy_mode": "usb_arduino",
        "usb_ids": {"vid": "0x303A", "pid": "0x1001", "product": "Seeed Studio XIAO ESP32S3 Sense"},
        "pins": XIAO_ESP32S3_PINS,
        "sensors": ["OV2640 2MP Camera", "Digital PDM Mic", "microSD Slot", "Li-Po Charger"],
        "wireless": ["Wi-Fi 2.4 GHz", "Bluetooth 5.0 LE"],
    },
    "xiao_mg24_sense": {
        "id": "xiao_mg24_sense",
        "name": "Seeed Studio XIAO MG24 Sense",
        "name": "Seeed Studio XIAO MG24 Sense (3PCS Pack)",
        "short_name": "XIAO MG24",
        "in_stock": True,
        "on_hand_qty": 3,
        "order_status": "Delivered",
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
    "xiao_nrf52840": {
        "id": "xiao_nrf52840",
        "name": "Seeed Studio XIAO nRF52840 (Ultra-Low-Power BLE)",
        "name": "Seeed Studio XIAO nRF52840 Sense (3PCS · IMU + Mic + BLE)",
        "short_name": "XIAO nRF52840",
        "in_stock": True,
        "on_hand_qty": 3,
        "order_status": "Delivered",
        "category": "mcu",
        "mcu": "Nordic nRF52840 ARM Cortex-M4F @ 64MHz (1MB Flash, 256KB RAM, 5uA Deep Sleep)",
        "mcu": "Nordic nRF52840 ARM Cortex-M4F @ 64MHz + Onboard LSM6DS3TR-C IMU + PDM Mic",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Arduino C++ (.ino)",
        "deploy_mode": "usb_arduino",
        "usb_ids": {"vid": "0x2886", "pid": "0x8044", "product": "Seeed Studio XIAO nRF52840"},
        "usb_ids": {"vid": "0x2886", "pid": "0x8044", "product": "Seeed Studio XIAO nRF52840 Sense"},
        "pins": XIAO_MG24_PINS,
        "sensors": ["Built-in Li-Po Charger", "NFC Antenna Pads", "Ultra-Low-Power Sleep"],
        "sensors": ["LSM6DS3TR-C 6-Axis IMU", "PDM Mic", "Built-in Li-Po Charger", "NFC Pads"],
        "wireless": ["Bluetooth 5.0 LE", "NFC"],
    },
    "esp32_cam_ov2640": {
        "id": "esp32_cam_ov2640",
        "name": "Aideepen ESP32-CAM (OV2640 + 2.4GHz Antenna)",
        "short_name": "ESP32-CAM",
        "in_stock": True,
        "on_hand_qty": 2,
        "order_status": "Delivered",
        "category": "mcu",
        "mcu": "Espressif ESP32-S Dual-Core 240MHz + OV2640 2MP Camera + microSD + External Antenna",
        "logic_v": 3.3,
        "has_5v_rail": True,
        "language": "Arduino C++ (.ino)",
        "deploy_mode": "usb_arduino",
        "usb_ids": {"vid": "0x1A86", "pid": "0x7523", "product": "ESP32-CAM CH340/FTDI UART"},
        "pins": ESP32_CAM_PINS,
        "sensors": ["OV2640 2MP Camera", "Flash LED (IO4)", "microSD Card Slot", "External IPEX Antenna"],
        "wireless": ["Wi-Fi 2.4 GHz", "Bluetooth 4.2 BLE"],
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
    # --- DELIVERED / ON-HAND AMAZON BENCH INVENTORY ---
    {
        "id": "noyito_lsm6ds3_imu",
        "name": "NOYITO LSM6DS3 6-Axis Accel + Gyro",
        "vendor": "NOYITO / Amazon",
        "category": "sensor",
        "in_stock": True,
        "on_hand_qty": 3,
        "order_status": "Delivered",
        "color_hex": "#a855f7",
        "ic": "ST LSM6DS3 (I2C 0x6A / SPI)",
        "protocol": "I2C (0x6A)",
        "i2c_address": "0x6A",
        "voltage_min_v": 1.8,
        "voltage_max_v": 3.6,
        "requires_5v": False,
        "allowed_signal_pins": ["D4", "P19", "GPIO3", "IO14", "I2C_1", "I2C_2"],
        "default_pin": "D4",
        "secondary_pin": "D5",
        "default_pins_by_board": {
            "xiao_esp32s3": {"pin": "D4", "secondary_pin": "D5"},
            "xiao_esp32s3_sense": {"pin": "D4", "secondary_pin": "D5"},
            "xiao_mg24_sense": {"pin": "D4", "secondary_pin": "D5"},
            "xiao_nrf52840": {"pin": "D4", "secondary_pin": "D5"},
            "esp32_cam_ov2640": {"pin": "IO14", "secondary_pin": "IO15"},
            "microbit_v2": {"pin": "P19", "secondary_pin": "P20"},
            "rpi5_16gb": {"pin": "GPIO3", "secondary_pin": "GPIO2"},
        },
        "needs_power": True,
        "power_note": "3.3V logic ONLY (1.8V–3.6V max). Pair SDA->D4, SCL->D5 on XIAO.",
        "how_it_works": "6-DOF IMU measuring +-16g impact/drop spikes, free-fall (<0.3g), orientation & carousel rotation over I2C 0x6A.",
        "wires": [
            {"from": "SDA (Yellow)", "to_role": "signal", "color": "#22d3ee"},
            {"from": "SCL (Blue)", "to_role": "secondary", "color": "#facc15"},
            {"from": "VCC 3.3V (Red)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Delivered 6-axis IMU (18.5×13.0×3.0 mm, 3.3V I2C 0x6A) for impact & tilt triggers.",
        "dimensions_mm": [18.5, 13.0, 3.0],
        "mass_g": 2.0,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "imu_breakout",
        "shape_hint": "imu_breakout",
    },
    {
        "id": "lsm6ds3tr_c_qwiic_imu",
        "name": "LSM6DS3TR-C Qwiic 6-Axis IMU Breakout",
        "vendor": "Amazon",
        "category": "sensor",
        "in_stock": True,
        "on_hand_qty": 3,
        "order_status": "Arriving Dec 15",
        "color_hex": "#22d3ee",
        "ic": "LSM6DS3TR-C (I2C 0x6A · STEMMA QT)",
        "protocol": "I2C (0x6A)",
        "i2c_address": "0x6A",
        "voltage_min_v": 3.0,
        "voltage_max_v": 5.5,
        "requires_5v": False,
        "allowed_signal_pins": ["D4", "P19", "GPIO3", "IO14", "I2C_1", "I2C_2"],
        "default_pin": "D4",
        "secondary_pin": "D5",
        "needs_power": True,
        "power_note": "Onboard 3.3V LDO & dual STEMMA QT / Qwiic JST-SH ports; 3.3V–5V safe.",
        "how_it_works": "Ultra-low-power (~10uA Wake-on-Motion) 6-axis accelerometer/gyro with hardware tap & free-fall interrupts.",
        "wires": [
            {"from": "SDA", "to_role": "signal", "color": "#22d3ee"},
            {"from": "SCL", "to_role": "secondary", "color": "#facc15"},
            {"from": "VIN (Red)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "STEMMA QT LSM6DS3TR-C IMU (25.4×17.8×4.6 mm, I2C 0x6A, Arriving Dec 15).",
        "dimensions_mm": [25.4, 17.8, 4.6],
        "mass_g": 2.4,
        "mounting_holes_mm": [[-10.2, -6.4, 2.5], [10.2, -6.4, 2.5], [-10.2, 6.4, 2.5], [10.2, 6.4, 2.5]],
        "cutout_profile": None,
        "svg_icon_kind": "imu_breakout",
        "shape_hint": "imu_breakout",
    },
    {
        "id": "nulllab_ns4168_i2s_amp_spk",
        "name": "NULLLAB NS4168 I2S Amp + 3W Speaker Kit",
        "vendor": "NULLLAB / Amazon",
        "category": "audio",
        "in_stock": True,
        "on_hand_qty": 4,
        "order_status": "Delivered",
        "color_hex": "#3b82f6",
        "ic": "NS4168 Class-D I2S (2.5W–3W)",
        "protocol": "I2S Audio",
        "i2c_address": None,
        "voltage_min_v": 3.0,
        "voltage_max_v": 5.5,
        "requires_5v": False,
        "allowed_signal_pins": ["D1", "D2", "D3", "GPIO18", "P0"],
        "default_pin": "D1",
        "secondary_pin": "D2",
        "needs_power": True,
        "power_note": "3.0V–5.5V. Power VCC from VBAT/5V on XIAO ESP32S3 so loud 3W peaks never brown out 3V3 LDO!",
        "how_it_works": "Filterless NS4168 mono Class-D I2S amplifier (8–96 kHz, anti-clipping) pre-paired via JST to a 3W enclosed speaker.",
        "wires": [
            {"from": "BCLK", "to_role": "signal", "color": "#38bdf8"},
            {"from": "LRCK / WS", "to_role": "secondary", "color": "#a855f7"},
            {"from": "VCC (5V/BAT)", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Delivered 2-Pack (×2=4) NS4168 I2S Amp & 3W Cavity Speaker (38.4×22.4×12.0 mm, 3–5.5V).",
        "dimensions_mm": [38.4, 22.4, 12.0],
        "mass_g": 16.0,
        "mounting_holes_mm": [],
        "cutout_profile": {"face": "top", "w_mm": 28.0, "h_mm": 18.0},
        "svg_icon_kind": "audio_amp",
        "shape_hint": "audio_amp",
        "enclosure_hints": ["acoustic_grille"],
    },
    {
        "id": "dfplayer_pro_128mb",
        "name": "DFPlayer Pro MP3 [128MB Flash + USB-C]",
        "vendor": "DFRobot / Amazon",
        "category": "audio",
        "in_stock": True,
        "on_hand_qty": 2,
        "order_status": "Delivered",
        "color_hex": "#8b5cf6",
        "ic": "DFR0768 (128MB Onboard + Dual 3W Amp)",
        "protocol": "UART Serial",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["D6", "D7", "P8", "P12", "GPIO17", "IO_1"],
        "default_pin": "D6",
        "secondary_pin": "D7",
        "needs_power": True,
        "power_note": "3.3V–5V; 128MB internal USB-C flash removes microSD card rattle! Add 1kΩ series resistor on RX.",
        "how_it_works": "Stores MP3/WAV comedy clips in 128MB onboard storage over USB-C and drives dual 3W speakers via UART AT commands.",
        "wires": [
            {"from": "RX (via 1kΩ)", "to_role": "signal", "color": "#38bdf8"},
            {"from": "TX", "to_role": "secondary", "color": "#facc15"},
            {"from": "VIN (3.3-5V)", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Delivered (×2) DFRobot DFPlayer Pro 128MB USB-C MP3 module (23.0×24.5×5.5 mm, UART D6/D7).",
        "dimensions_mm": [23.0, 24.5, 5.5],
        "mass_g": 4.2,
        "mounting_holes_mm": [],
        "cutout_profile": {"face": "side", "w_mm": 10.0, "h_mm": 4.5},
        "svg_icon_kind": "voice_module",
        "shape_hint": "voice_module",
    },
    {
        "id": "seeed_xiao_round_display",
        "name": "Seeed 1.28\" Round Touch Display (XIAO)",
        "vendor": "Seeed Studio / Amazon",
        "category": "display",
        "in_stock": True,
        "on_hand_qty": 1,
        "order_status": "Ordered Nov 26",
        "color_hex": "#0ea5e9",
        "ic": "GC9A01 (240×240) + FT6236 + PCF8563 RTC",
        "protocol": "I2C (0x38)",
        "i2c_address": "0x38",
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["D4", "P19", "GPIO3", "I2C_1"],
        "default_pin": "D4",
        "secondary_pin": "D5",
        "needs_power": True,
        "power_note": "Plug-in XIAO shield w/ onboard microSD, RTC, and 3.7V LiPo charger (JST 1.25). Shares D4/D5 I2C + SPI D8/D10.",
        "how_it_works": "Circular 240×240 IPS capacitive touch shield that snaps directly onto any Seeed XIAO MCU.",
        "wires": [
            {"from": "I2C SDA (Touch/RTC)", "to_role": "signal", "color": "#22d3ee"},
            {"from": "I2C SCL", "to_role": "secondary", "color": "#facc15"},
            {"from": "3V3", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "1.28\" 240×240 Round Touch Shield for XIAO w/ microSD + RTC + LiPo charger (39×39×7.2 mm).",
        "dimensions_mm": [39.0, 39.0, 7.2],
        "mass_g": 12.0,
        "mounting_holes_mm": [],
        "cutout_profile": {"face": "top", "w_mm": 34.0, "h_mm": 34.0},
        "svg_icon_kind": "round_display",
        "shape_hint": "round_display",
        "enclosure_hints": ["button_hole"],
    },
    {
        "id": "meccanixity_fsr408_strip",
        "name": "MECCANIXITY FSR408 Film Pressure Strip",
        "vendor": "MECCANIXITY / Amazon",
        "category": "sensor",
        "in_stock": True,
        "on_hand_qty": 3,
        "order_status": "Ordered Nov 26",
        "color_hex": "#eab308",
        "ic": "FSR408 (30g–10kg Force Strip)",
        "protocol": "Analog ADC",
        "i2c_address": None,
        "voltage_min_v": 2.0,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["D0", "P0", "P1", "P2", "IO_2"],
        "default_pin": "D0",
        "secondary_pin": None,
        "needs_power": True,
        "power_note": "Wire with 10kΩ pull-down voltage divider to ESP32-S3 ADC1 (D0). Avoid ADC2 when BLE is active!",
        "how_it_works": "0.35mm thin flexible piezo-resistive strip (~170mm overall length) that drops resistance under luggage-handle grip.",
        "wires": [
            {"from": "Sense Divider (D0)", "to_role": "signal", "color": "#eab308"},
            {"from": "3V3 Excitation", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (via 10kΩ)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Ordered Nov 26 (×3) FSR408 thin pressure strip (46×14×1.8 mm mount / 170mm tail, ADC D0).",
        "dimensions_mm": [46.0, 14.0, 1.8],
        "mass_g": 2.5,
        "mounting_holes_mm": [],
        "cutout_profile": {"face": "side", "w_mm": 16.0, "h_mm": 2.5},
        "svg_icon_kind": "fsr_strip",
        "shape_hint": "fsr_strip",
        "enclosure_hints": ["ribbon_slot"],
    },
    {
        "id": "meccanixity_20mm_05w_spk",
        "name": "MECCANIXITY 20mm 8Ω 0.5W Metal Speaker",
        "vendor": "MECCANIXITY / Amazon",
        "category": "audio",
        "in_stock": True,
        "on_hand_qty": 3,
        "order_status": "Ordered Nov 26",
        "color_hex": "#f59e0b",
        "ic": "20mm 8Ω 0.5W Mini Driver",
        "protocol": "Audio Out",
        "i2c_address": None,
        "voltage_min_v": 2.5,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["SPK_OUT", "D3", "P0"],
        "default_pin": "SPK_OUT",
        "secondary_pin": None,
        "needs_power": False,
        "power_note": "Passive 8Ω 0.5W speaker — drive from DFPlayer Pro / WT588F / NS4168 output (not raw GPIO).",
        "how_it_works": "Slim 20×4.5mm metal-shell speaker pre-wired with 2-pin leads for Unit B Baggage Tag voice prompts.",
        "wires": [
            {"from": "SPK+ (Red)", "to_role": "signal", "color": "#f97316"},
            {"from": "SPK- (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Ordered Nov 26 (×3) 20mm 8Ω 0.5W thin metal speaker (20.0×20.0×4.5 mm).",
        "dimensions_mm": [20.0, 20.0, 4.5],
        "mass_g": 4.0,
        "mounting_holes_mm": [],
        "cutout_profile": {"face": "top", "w_mm": 16.0, "h_mm": 16.0},
        "svg_icon_kind": "speaker",
        "shape_hint": "speaker_round",
        "enclosure_hints": ["acoustic_grille"],
    },
    {
        "id": "qteatak_2xcr2032_switch_holder",
        "name": "QTEATAK 2×CR2032 Holder w/ Switch",
        "vendor": "QTEATAK / Amazon",
        "category": "power",
        "in_stock": True,
        "on_hand_qty": 12,
        "order_status": "Delivered",
        "color_hex": "#64748b",
        "ic": "2×CR2032 Box w/ Slide Switch (0.14g Li)",
        "protocol": "Power",
        "i2c_address": None,
        "voltage_min_v": 3.0,
        "voltage_max_v": 6.0,
        "battery_mah": 450,
        "battery_v": 3.0,
        "requires_5v": False,
        "allowed_signal_pins": ["3V3", "3V", "5V", "GND"],
        "default_pin": "3V3",
        "secondary_pin": None,
        "needs_power": False,
        "power_note": "CRITICAL SAFETY CHECK: Stock 2×CR2032 holders wire cells in 6V series — route through a 3.3V LDO or rewire in 3.0V parallel for XIAO! Enforce UL 4200A M2 case screw.",
        "how_it_works": "Enclosed coin-cell sled with slide switch and 150mm leads (56×23.5×5.5 mm). 0.14g Li-metal meets IATA ≤0.3g checked-bag limit.",
        "wires": [
            {"from": "VCC (Regulate 3.3V)", "to_role": "3V", "color": "#ef4444"},
            {"from": "GND (Black)", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Delivered 6-Pack (×2=12) QTEATAK 2×CR2032 Holder w/ Switch (56.0×23.5×5.5 mm · Check 6V/3V wiring!).",
        "dimensions_mm": [56.0, 23.5, 5.5],
        "mass_g": 11.0,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "coin_cell_holder",
        "shape_hint": "coin_cell_holder",
        "enclosure_hints": ["ul4200a_m2_screw"],
    },
    {
        "id": "qwork_braided_steel_cable",
        "name": "QWORK 2mm Steel Braided Tag Cable",
        "vendor": "QWORK / Amazon",
        "category": "mechanical",
        "in_stock": True,
        "on_hand_qty": 10,
        "order_status": "Delivered",
        "color_hex": "#94a3b8",
        "ic": "2mm Stainless Barrel-Lock Cable",
        "protocol": "Mechanical",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 5.0,
        "requires_5v": False,
        "allowed_signal_pins": ["MECH", "GND"],
        "default_pin": "MECH",
        "secondary_pin": None,
        "needs_power": False,
        "power_note": "Passive mechanical anchor — adds a 4.5mm reinforced cable eyelet cutout to 3D enclosures.",
        "how_it_works": "Twist-barrel 2mm braided stainless cable loop engineered to survive checked baggage handling on Unit B tags.",
        "wires": [{"from": "Eyelet Anchor", "to_role": "GND", "color": "#94a3b8"}],
        "summary": "Delivered QWORK 2mm stainless steel luggage tag cable loop (12×10×6 mm anchor, adds case eyelet).",
        "dimensions_mm": [12.0, 10.0, 6.0],
        "mass_g": 4.5,
        "mounting_holes_mm": [],
        "cutout_profile": {"face": "top", "w_mm": 5.0, "h_mm": 5.0},
        "svg_icon_kind": "cable_loop",
        "shape_hint": "cable_loop",
        "enclosure_hints": ["lanyard_eyelet"],
    },
    {
        "id": "resistor_10k_fsr_divider",
        "name": "10kΩ 1/2W 1% Resistor Pack + 23AWG Wire",
        "vendor": "Amazon",
        "category": "helper",
        "in_stock": True,
        "on_hand_qty": 100,
        "order_status": "Delivered",
        "color_hex": "#f97316",
        "ic": "10kΩ Metal-Film Pull-Down",
        "protocol": "Analog Divider",
        "i2c_address": None,
        "voltage_min_v": 1.8,
        "voltage_max_v": 24.0,
        "requires_5v": False,
        "allowed_signal_pins": ["D0", "P0", "MECH"],
        "default_pin": "MECH",
        "secondary_pin": None,
        "needs_power": False,
        "power_note": "Required pull-down leg for FSR408 handle grip voltage divider (3V3 -> FSR -> D0 -> 10kΩ -> GND).",
        "how_it_works": "Precision 10kΩ 1/2W 1% resistor for FSR408 analog voltage dividers + 23 AWG copper hookup wire.",
        "wires": [{"from": "FSR Node", "to_role": "GND", "color": "#f97316"}],
        "summary": "Delivered 100pcs 10kΩ 1/2W 1% resistors + 23 AWG copper wire for FSR dividers & pull-ups.",
        "dimensions_mm": [10.0, 4.0, 4.0],
        "mass_g": 1.0,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "resistor_10k",
        "shape_hint": "pcb",
    },
    {
        "id": "eastbull_microsd_32gb",
        "name": "EASTBULL 32GB Class 10 MicroSD (10-Pack)",
        "vendor": "EASTBULL / Amazon",
        "category": "helper",
        "in_stock": True,
        "on_hand_qty": 10,
        "order_status": "Delivered",
        "color_hex": "#ef4444",
        "ic": "32GB UHS-I FAT32 Card",
        "protocol": "Mechanical",
        "i2c_address": None,
        "voltage_min_v": 3.3,
        "voltage_max_v": 3.3,
        "requires_5v": False,
        "allowed_signal_pins": ["MECH"],
        "default_pin": "MECH",
        "secondary_pin": None,
        "needs_power": False,
        "power_note": "Format FAT32 for XIAO ESP32S3 Sense, ESP32-CAM, Round Display, and DFPlayer audio clip banks.",
        "how_it_works": "Stores WAV/MP3 comedy voice clips and camera frames across microcontroller & Pi prototypes.",
        "wires": [{"from": "SD Slot", "to_role": "GND", "color": "#94a3b8"}],
        "summary": "Delivered 10-Pack 32GB UHS-I Class 10 microSD cards (15.0×11.0×1.0 mm).",
        "dimensions_mm": [15.0, 11.0, 1.0],
        "mass_g": 0.5,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "microsd",
        "shape_hint": "pcb",
    },
    {
        "id": "geeekpi_35_touch_rpi",
        "name": "GeeekPi 3.5\" SPI Touch Screen + Fan Case",
        "vendor": "GeeekPi / Amazon",
        "category": "display",
        "in_stock": True,
        "on_hand_qty": 1,
        "order_status": "Delivered",
        "color_hex": "#06b6d4",
        "ic": "ILI9486 320×480 SPI + XPT2046 Touch",
        "protocol": "SPI + Touch",
        "i2c_address": None,
        "voltage_min_v": 5.0,
        "voltage_max_v": 5.0,
        "requires_5v": True,
        "allowed_signal_pins": ["GPIO23", "GPIO24", "GPIO17", "GPIO18", "P13"],
        "default_pin": "GPIO23",
        "secondary_pin": "GPIO17",
        "needs_power": True,
        "power_note": "5V via 40-pin Raspberry Pi GPIO header + cooling fan included.",
        "how_it_works": "Drops onto Pi 4/5 40-pin GPIO to provide local telemetry touchscreen UI inside ABS bench case.",
        "wires": [
            {"from": "SPI SCK/MOSI", "to_role": "signal", "color": "#06b6d4"},
            {"from": "TP_IRQ", "to_role": "secondary", "color": "#facc15"},
            {"from": "5V", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Delivered GeeekPi 3.5\" 320×480 SPI Touchscreen + Case for Raspberry Pi (85.4×55.6×26.0 mm).",
        "dimensions_mm": [85.4, 55.6, 26.0],
        "mass_g": 68.0,
        "mounting_holes_mm": [[-39.0, -24.5, 2.75], [19.0, -24.5, 2.75], [-39.0, 24.5, 2.75], [19.0, 24.5, 2.75]],
        "cutout_profile": {"face": "top", "w_mm": 73.4, "h_mm": 49.0},
        "svg_icon_kind": "rpi_touch_35",
        "shape_hint": "pcb",
    },
    {
        "id": "miuzei_rpi4_case_psu",
        "name": "Miuzei RPi 4 Case + Fan + 5V 3A USB-C PSU",
        "vendor": "Miuzei / Amazon",
        "category": "power",
        "in_stock": True,
        "on_hand_qty": 2,
        "order_status": "Delivered",
        "color_hex": "#6366f1",
        "ic": "5V 3A USB-C PSU + Active Cooling Kit",
        "protocol": "DC Power (5.0V)",
        "i2c_address": None,
        "voltage_min_v": 5.0,
        "voltage_max_v": 5.2,
        "battery_mah": 0,
        "requires_5v": False,
        "allowed_signal_pins": ["5V", "GND"],
        "default_pin": "5V",
        "secondary_pin": None,
        "needs_power": False,
        "power_note": "Clean 5V 3A bench PSU with inline switch & cooling fan for Raspberry Pi 4B / test rigs.",
        "how_it_works": "Complete Pi 4 bench housing, heatsinks, cooling fan, and switched 5V 3A power adapter.",
        "wires": [
            {"from": "5V USB-C", "to_role": "5V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ],
        "summary": "Delivered (×2) Miuzei Raspberry Pi 4 Case + Fan + 5V 3A USB-C PSU (92×63×32 mm).",
        "dimensions_mm": [92.0, 63.0, 32.0],
        "mass_g": 85.0,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "power",
        "shape_hint": "pcb",
    },
    {
        "id": "anker_usbc_7in1_hub",
        "name": "Anker 7-in-1 USB-C Multi-Port Bench Hub",
        "vendor": "Anker / Amazon",
        "category": "helper",
        "in_stock": True,
        "on_hand_qty": 1,
        "order_status": "Delivered",
        "color_hex": "#64748b",
        "ic": "USB-C PD + 2×USB-A + SD/TF + HDMI",
        "protocol": "USB Host / SD",
        "i2c_address": None,
        "voltage_min_v": 5.0,
        "voltage_max_v": 20.0,
        "requires_5v": True,
        "allowed_signal_pins": ["USB0", "USB_LIDAR", "USB_AI", "MECH"],
        "default_pin": "MECH",
        "secondary_pin": None,
        "needs_power": False,
        "power_note": "Bench hub for flashing XIAO boards, imaging 32GB microSD cards & Raspberry Pi display testing.",
        "how_it_works": "7-in-1 aluminum USB-C hub with built-in microSD/SD reader and USB-A ports for simultaneous flashing.",
        "wires": [{"from": "USB-C Host", "to_role": "GND", "color": "#64748b"}],
        "summary": "Delivered Anker 7-in-1 USB-C Hub w/ SD/microSD & HDMI for Mac bench flashing (117×53×16 mm).",
        "dimensions_mm": [117.0, 53.0, 16.0],
        "mass_g": 72.0,
        "mounting_holes_mm": [],
        "cutout_profile": None,
        "svg_icon_kind": "usb_hub",
        "shape_hint": "pcb",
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
    shared_bus_pins = {"3V", "3V3", "5V", "BAT+", "GND", "P19", "P20", "GPIO2", "GPIO3", "D4", "D5", "I2C_1", "I2C_2", "SPK_OUT", "MECH"}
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

        proto_lower = str(spec.get("protocol") or "").lower()
        is_passive_or_power = spec.get("category") in {"power", "mechanical"} or "audio out" in proto_lower or "speaker" in proto_lower
        if not is_passive_or_power:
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
            if target_pin == "3V" and board_id in ({"rpi5_16gb", "rpi4_8gb", "rpi_zero2w", "universal_pi", "esp32_cam_ov2640"} | XIAO_BOARD_IDS):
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


def _detect_xiao_capabilities(
    attachments: Sequence[Dict[str, Any]],
    board_id: str,
    project_name: str = "",
    device_link_protocol: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Detect attached hardware peripherals and wireless link role for XIAO codegen."""
    att_entries: List[Tuple[str, str, str, str, str]] = []
    for att in attachments:
        aid = str(att.get("accessory_id") or "").lower()
        spec = ACCESSORY_BY_ID.get(str(att.get("accessory_id") or "")) or {}
        label = str(att.get("label") or spec.get("name") or aid).lower()
        proto = str(spec.get("protocol") or "").lower()
        pin = str(att.get("pin") or spec.get("default_pin") or "D0").upper()
        sec = str(att.get("secondary_pin") or spec.get("secondary_pin") or "").upper()
        att_entries.append((aid, label, proto, pin, sec))

    blob = " ".join(f"{aid} {lbl} {proto}" for aid, lbl, proto, _, _ in att_entries)
    name_l = str(project_name or "").lower()

    has_i2s_amp = any(
        "ns4168" in aid or "max98357" in aid or "ns4168" in lbl or "max98357" in lbl or "i2s" in proto
        for aid, lbl, proto, _, _ in att_entries
    )
    has_dfplayer_pro = any(
        "dfplayer_pro" in aid or "dfplayer pro" in lbl or "df1201" in lbl or "dfr0768" in lbl
        for aid, lbl, _, _, _ in att_entries
    )
    has_dfplayer_mini = (not has_dfplayer_pro) and any(
        "dfplayer" in aid or "dfplayer" in lbl
        for aid, lbl, _, _, _ in att_entries
    )
    has_uart_voice = (not has_dfplayer_pro and not has_dfplayer_mini) and any(
        "wt588" in aid or "wt588" in lbl or ("uart" in proto and "voice" in lbl)
        for aid, lbl, proto, _, _ in att_entries
    )
    has_ext_lsm6ds3 = any("lsm6ds3" in aid or "lsm6ds3" in lbl for aid, lbl, _, _, _ in att_entries)
    has_mpu6050 = any("mpu6050" in aid or "mpu-6050" in lbl or "mpu6050" in lbl for aid, lbl, _, _, _ in att_entries)
    has_onboard_imu = board_id in {"xiao_nrf52840", "xiao_mg24_sense"}
    has_fsr = any(
        "fsr408" in aid or "fsr_408" in aid or "fsr" in lbl or "resistor_10k_fsr" in aid
        for aid, lbl, _, _, _ in att_entries
    )
    has_cr2032 = any("cr2032" in aid or "cr2032" in lbl or "coin" in lbl for aid, lbl, _, _, _ in att_entries)
    has_button = any("button" in aid or "button" in lbl or "tact" in lbl for aid, lbl, _, _, _ in att_entries)
    has_speaker = any("spk" in aid or "speaker" in lbl for aid, lbl, _, _, _ in att_entries)

    # Resolve wireless role from device_link_protocol if present, else infer cleanly
    ble_role = "none"
    trigger_rssi = -68
    rearm_rssi = -82
    cooldown_s = 30.0
    mfg_id_hex = "0xFFFF"
    byte_length = 10
    if isinstance(device_link_protocol, dict):
        tr = device_link_protocol.get("trigger_rules") or {}
        if tr.get("trigger_rssi_dbm") is not None:
            trigger_rssi = int(tr["trigger_rssi_dbm"])
        if tr.get("rearm_rssi_dbm") is not None:
            rearm_rssi = int(tr["rearm_rssi_dbm"])
        if tr.get("cooldown_s") is not None:
            cooldown_s = float(tr["cooldown_s"])
        ps = device_link_protocol.get("payload_schema") or {}
        if ps.get("manufacturer_id"):
            mfg_id_hex = str(ps["manufacturer_id"])
        if ps.get("byte_length"):
            byte_length = int(ps["byte_length"])
        roles = list(device_link_protocol.get("roles") or [])
        matched_role = None
        for r in roles:
            if not isinstance(r, dict):
                continue
            r_board = str(r.get("board_id") or "")
            r_label = str(r.get("label") or "").lower()
            r_uid = str(r.get("unit_id") or "").lower()
            if (r_label and r_label in name_l) or (r_uid and r_uid in name_l.replace(" ", "_")):
                matched_role = str(r.get("role") or "")
                break
            if r_board and r_board == board_id and len(roles) >= 2:
                matched_role = str(r.get("role") or "")
        if matched_role in {"central", "observer", "gateway"}:
            ble_role = "central"
        elif matched_role in {"peripheral", "broadcaster"}:
            ble_role = "peripheral"
        elif len(roles) >= 2:
            ble_role = "peripheral" if board_id == "xiao_nrf52840" else "central"

    if ble_role == "none":
        if "puck" in name_l:
            ble_role = "standalone"
        elif board_id == "xiao_nrf52840" and (has_cr2032 or has_dfplayer_pro or has_uart_voice or "tag" in name_l or "unit b" in name_l):
            ble_role = "peripheral"
        elif board_id in {"xiao_esp32s3", "xiao_esp32s3_sense"} and (has_i2s_amp or has_fsr or "unit a" in name_l or "carry-on" in name_l):
            ble_role = "central"
        elif has_dfplayer_pro and (has_ext_lsm6ds3 or has_mpu6050):
            ble_role = "standalone"

    is_puck_classifier = (
        "puck" in name_l
        or (ble_role == "standalone" and (has_dfplayer_pro or has_dfplayer_mini) and (has_ext_lsm6ds3 or has_mpu6050 or has_onboard_imu))
    )

    return {
        "has_i2s_amp": has_i2s_amp,
        "has_dfplayer_pro": has_dfplayer_pro,
        "has_dfplayer_mini": has_dfplayer_mini,
        "has_uart_voice": has_uart_voice,
        "has_ext_lsm6ds3": has_ext_lsm6ds3,
        "has_mpu6050": has_mpu6050,
        "has_onboard_imu": has_onboard_imu,
        "has_lsm6ds3": has_ext_lsm6ds3 or has_onboard_imu,
        "has_fsr": has_fsr,
        "has_cr2032": has_cr2032,
        "has_button": has_button,
        "has_speaker": has_speaker,
        "ble_role": ble_role,
        "is_puck_classifier": is_puck_classifier,
        "trigger_rssi_dbm": trigger_rssi,
        "rearm_rssi_dbm": rearm_rssi,
        "cooldown_s": cooldown_s,
        "mfg_id_hex": mfg_id_hex,
        "byte_length": byte_length,
        "blob": blob,
    }


def _generate_xiao_mg24_arduino(
    attachments: Sequence[Dict[str, Any]],
    project_name: str = "XIAO Prototype",
    board_id: str = "xiao_mg24_sense",
    *,
    sim_rules: Optional[Sequence[Dict[str, Any]]] = None,
    device_link_protocol: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate compile-ready, hardware-accurate C++ firmware for Seeed Studio XIAO boards.

    Dynamically emits drivers for I2S Class-D audio (NS4168/MAX98357A on VBAT),
    DFPlayer Pro (``DFRobot_DF1201S`` UART D6/D7), LSM6DS3 6-axis IMU (I2C 0x6A
    or onboard Sense IMU), FSR408 analog grip divider (ADC1 D0), NimBLE Central
    ``0xFF`` manufacturer-data parser (ESP32-S3), ArduinoBLE Peripheral ``0xFF``
    advertiser (nRF52840), and the 10-gag motion classifier.

    Args:
        attachments: Sequence of attached module dicts.
        project_name: Human-readable project name.
        board_id: Target XIAO / ESP32 board identifier.
        sim_rules: Optional list of trigger-reaction rules from the project.
        device_link_protocol: Optional sanitized ``device_link_protocol`` dict.

    Returns:
        Complete Arduino/PlatformIO C++ source code string.
    """
    board_label = (BOARD_PROFILES.get(board_id) or {}).get("name") or "Seeed Studio XIAO"
    caps = _detect_xiao_capabilities(
        attachments,
        board_id,
        project_name=project_name,
        device_link_protocol=device_link_protocol,
    )
    safe_proj = (
        str(project_name or "XIAO Prototype")
        .replace("\\", "\\\\")
        .replace('"', "")
        .replace("\n", " ")
        .strip()
        or "XIAO Prototype"
    )
    # Strip non-ASCII chars (e.g. em-dash) so BLE advertisement names stay strict ASCII
    ascii_proj = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in safe_proj)
    ascii_proj = " ".join(ascii_proj.split()) or "TwinScan-BLE"
    is_esp32s3 = board_id in {"xiao_esp32s3", "xiao_esp32s3_sense"}
    is_nrf52 = board_id == "xiao_nrf52840"
    rules_list = list(sim_rules or [])

    mfg_int = 0xFFFF
    try:
        mfg_int = int(str(caps["mfg_id_hex"]), 0) & 0xFFFF
    except ValueError:
        mfg_int = 0xFFFF
    mfg_lo = mfg_int & 0xFF
    mfg_hi = (mfg_int >> 8) & 0xFF

    lines: List[str] = [
        f"// ============================================================================",
        f"// {board_label} — {safe_proj}",
        f"// Generated by Eigenia TwinScan Studio | Board: {board_id}",
        "// USB Serial Telemetry: 115200 baud (JSON lines compatible with field_test.py)",
    ]
    if caps["has_i2s_amp"]:
        lines.append("// POWER RULE: Wire NS4168 / MAX98357A VCC to VBAT (3.7V Li-Po / 5V), NEVER 3V3 LDO!")
    if caps["has_cr2032"]:
        lines.append("// CRITICAL SAFETY: Stock 2xCR2032 holder is 6V series -> REWIRE TO 3.0V PARALLEL before connecting XIAO! Add UL 4200A M2 screw.")
    for idx, att in enumerate(attachments):
        pin = str(att.get("pin") or "D0").upper()
        sec = f" / {str(att['secondary_pin']).upper()}" if att.get("secondary_pin") else ""
        lines.append(f"// Attachment #{idx + 1}: {att.get('label') or att.get('accessory_id')} -> {pin}{sec}")
    lines.append("// ============================================================================")
    lines.append("")
    lines.append("#include <Arduino.h>")
    lines.append("#include <Wire.h>")
    lines.append("#include <math.h>")

    if caps["has_lsm6ds3"]:
        lines.append("#include <SparkFunLSM6DS3.h>")
    if caps["has_dfplayer_pro"]:
        lines.append("#include <DFRobot_DF1201S.h>")
    if caps["has_i2s_amp"] and is_esp32s3:
        lines.append("#include <driver/i2s.h>")
    if caps["ble_role"] == "central" and is_esp32s3:
        lines.append("#include <NimBLEDevice.h>")
    elif caps["ble_role"] == "peripheral" and is_nrf52:
        lines.append("#include <ArduinoBLE.h>")

    lines.append("")
    lines.append("// --- Hardware Pin Definitions ---")
    if caps["has_fsr"]:
        lines.append("#define FSR_HANDLE_PIN      D0   // ADC1 only on ESP32-S3 (ADC2 conflicts with BLE)")
        lines.append("static const int FSR_GRIP_THRESHOLD = 1450;")
    elif caps["has_button"] or caps["is_puck_classifier"]:
        lines.append("#define BTN_MODE_PIN        D0   // Single tactile On/Off/Volume button (INPUT_PULLUP)")
    if caps["has_i2s_amp"]:
        lines.append("#define I2S_BCLK_PIN        D1   // NS4168 / MAX98357A BCLK")
        lines.append("#define I2S_LRC_PIN         D2   // NS4168 / MAX98357A LRCK / WS")
        lines.append("#define I2S_DIN_PIN         D3   // NS4168 / MAX98357A DIN (VCC -> VBAT!)")
    if caps["has_dfplayer_pro"] or caps["has_dfplayer_mini"] or caps["has_uart_voice"]:
        lines.append("#define AUDIO_UART_TX_PIN   D6   // Connect via 1kOhm series resistor to module RX")
        lines.append("#define AUDIO_UART_RX_PIN   D7   // Connect to module TX")

    lines.append("")
    lines.append("// --- Device Link Protocol Constants (0xFF Manufacturer Specific Data) ---")
    lines.append(f"static const uint8_t  BLE_AD_TYPE_MFG       = 0xFF;")
    lines.append(f"static const uint16_t BLE_MFG_COMPANY_ID    = 0x{mfg_int:04X};")
    lines.append(f"static const int      TRIGGER_RSSI_DBM      = {caps['trigger_rssi_dbm']};")
    lines.append(f"static const int      REARM_RSSI_DBM        = {caps['rearm_rssi_dbm']};")
    lines.append(f"static const uint32_t LINK_COOLDOWN_MS      = {int(caps['cooldown_s'] * 1000)}UL;")
    lines.append(f"static const size_t   LINK_FRAME_BYTES      = {max(10, int(caps['byte_length']))};")
    lines.append(f"static const size_t   SIM_RULE_COUNT        = {len(rules_list)};")

    lines.append("")
    lines.append("static uint8_t crc8Maxim(const uint8_t* data, size_t len) {")
    lines.append("  uint8_t crc = 0x00;")
    lines.append("  for (size_t i = 0; i < len; ++i) {")
    lines.append("    crc ^= data[i];")
    lines.append("    for (uint8_t b = 0; b < 8; ++b) {")
    lines.append("      crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x07) : (uint8_t)(crc << 1);")
    lines.append("    }")
    lines.append("  }")
    lines.append("  return crc;")
    lines.append("}")
    lines.append("")

    if caps["has_lsm6ds3"]:
        lines.append("LSM6DS3 imu(I2C_MODE, 0x6A);")
        lines.append("static bool imuReady = false;")
    if caps["has_dfplayer_pro"]:
        lines.append("DFRobot_DF1201S dfPlayer;")
        lines.append("static bool dfPlayerReady = false;")
        lines.append("static uint8_t currentVolume = 22;")

    if caps["has_i2s_amp"] and is_esp32s3:
        lines.extend(
            [
                "",
                "static void initI2SAudio() {",
                "  i2s_config_t cfg = {};",
                "  cfg.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX);",
                "  cfg.sample_rate = 16000;",
                "  cfg.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;",
                "  cfg.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;",
                "  cfg.communication_format = I2S_COMM_FORMAT_STAND_I2S;",
                "  cfg.intr_alloc_flags = 0;",
                "  cfg.dma_buf_count = 6;",
                "  cfg.dma_buf_len = 128;",
                "  i2s_pin_config_t pins = {};",
                "  pins.bck_io_num = I2S_BCLK_PIN;",
                "  pins.ws_io_num = I2S_LRC_PIN;",
                "  pins.data_out_num = I2S_DIN_PIN;",
                "  pins.data_in_num = I2S_PIN_NO_CHANGE;",
                "  i2s_driver_install(I2S_NUM_0, &cfg, 0, nullptr);",
                "  i2s_set_pin(I2S_NUM_0, &pins);",
                "}",
                "",
                "static void playI2SToneCue(uint16_t freqHz, uint16_t durationMs) {",
                "  const int sampleRate = 16000;",
                "  const int totalSamples = (sampleRate * durationMs) / 1000;",
                "  int16_t buf[128];",
                "  int produced = 0;",
                "  while (produced < totalSamples) {",
                "    int chunk = min(128, totalSamples - produced);",
                "    for (int i = 0; i < chunk; ++i) {",
                "      float phase = 2.0f * PI * (float)freqHz * (float)(produced + i) / (float)sampleRate;",
                "      buf[i] = (int16_t)(sinf(phase) * 9000.0f);",
                "    }",
                "    size_t written = 0;",
                "    i2s_write(I2S_NUM_0, buf, chunk * sizeof(int16_t), &written, portMAX_DELAY);",
                "    produced += chunk;",
                "  }",
                "}",
            ]
        )

    if caps["has_dfplayer_pro"]:
        lines.extend(
            [
                "",
                "static void playDfProTrack(uint8_t trackNum, const char* label) {",
                "  if (dfPlayerReady) {",
                "    dfPlayer.playFileNum(trackNum);",
                "  }",
                '  Serial.print("{\\"ts_ms\\":");',
                "  Serial.print(millis());",
                f'  Serial.print(",\\"board\\":\\"{board_id}\\",\\"event\\":\\"audio_track\\",\\"track\\":");',
                "  Serial.print(trackNum);",
                '  Serial.print(",\\"label\\":\\"");',
                "  Serial.print(label);",
                '  Serial.println("\\"}");',
                "}",
            ]
        )

    if caps["ble_role"] == "central" and is_esp32s3:
        lines.extend(
            [
                "",
                "static bool peerProximityArmed = true;",
                "static uint32_t lastLinkTriggerMs = 0;",
                "",
                "class PeerAdvCallbacks : public NimBLEAdvertisedDeviceCallbacks {",
                "  void onResult(NimBLEAdvertisedDevice* dev) override {",
                "    if (!dev->haveManufacturerData()) return;",
                "    std::string mfg = dev->getManufacturerData(); // AD Type 0xFF payload",
                "    if (mfg.size() < LINK_FRAME_BYTES) return;",
                "    const uint8_t* raw = reinterpret_cast<const uint8_t*>(mfg.data());",
                "    uint16_t companyId = (uint16_t)raw[0] | ((uint16_t)raw[1] << 8);",
                "    if (companyId != BLE_MFG_COMPANY_ID) return;",
                "    uint8_t expectedCrc = crc8Maxim(raw, 9);",
                "    bool crcOk = (expectedCrc == raw[9]);",
                "    uint16_t eventMask = (uint16_t)raw[4] | ((uint16_t)raw[5] << 8);",
                "    uint16_t peerMv = (uint16_t)raw[6] | ((uint16_t)raw[7] << 8);",
                "    int rssi = dev->getRSSI();",
                "    uint32_t now = millis();",
                "    if (!peerProximityArmed && rssi <= REARM_RSSI_DBM) {",
                "      peerProximityArmed = true;",
                "    }",
                "    bool triggered = false;",
                "    if (crcOk && peerProximityArmed && rssi >= TRIGGER_RSSI_DBM && (now - lastLinkTriggerMs >= LINK_COOLDOWN_MS || lastLinkTriggerMs == 0)) {",
                "      peerProximityArmed = false;",
                "      lastLinkTriggerMs = now;",
                "      triggered = true;",
                "    }",
                '    Serial.print("{\\"ts_ms\\":");',
                "    Serial.print(now);",
                f'    Serial.print(",\\"unit_id\\":\\"unit_a\\",\\"event\\":\\"");',
                '    Serial.print(triggered ? "proximity_match" : "ble_adv_rx");',
                '    Serial.print("\\",\\"rssi_dbm\\":");',
                "    Serial.print(rssi);",
                '    Serial.print(",\\"vbat_v\\":");',
                "    Serial.print((float)peerMv / 1000.0f, 3);",
                '    Serial.print(",\\"event_mask\\":");',
                "    Serial.print(eventMask);",
                '    Serial.print(",\\"crc_ok\\":");',
                '    Serial.print(crcOk ? "true" : "false");',
                '    Serial.print(",\\"payload_hex\\":\\"");',
                "    for (size_t i = 0; i < 10; ++i) {",
                '      if (raw[i] < 0x10) Serial.print("0");',
                "      Serial.print(raw[i], HEX);",
                "    }",
                '    Serial.println("\\"}");',
                "    if (triggered) {",
                "      playI2SToneCue(880, 180);" if caps["has_i2s_amp"] else "      // Trigger linked unit cue",
                "    }",
                "  }",
                "};",
            ]
        )
    elif caps["ble_role"] == "peripheral" and is_nrf52:
        lines.extend(
            [
                "",
                "static uint16_t activeEventMask = 0x0000;",
                "static uint8_t advSeqNum = 0;",
                "static uint8_t mfgFrame[10] = {",
                f"  0x{mfg_lo:02X}, 0x{mfg_hi:02X}, 0x01, 0x02, 0x00, 0x00, 0xB8, 0x0B, 0x00, 0x00",
                "};",
                "",
                "static void updateBleManufacturerAdv(uint16_t eventMask, uint16_t batteryMv) {",
                f"  mfgFrame[0] = 0x{mfg_lo:02X};",
                f"  mfgFrame[1] = 0x{mfg_hi:02X};",
                "  mfgFrame[2] = 0x01; // protocol_ver",
                "  mfgFrame[3] = 0x02; // peripheral role flags",
                "  mfgFrame[4] = (uint8_t)(eventMask & 0xFF);",
                "  mfgFrame[5] = (uint8_t)((eventMask >> 8) & 0xFF);",
                "  mfgFrame[6] = (uint8_t)(batteryMv & 0xFF);",
                "  mfgFrame[7] = (uint8_t)((batteryMv >> 8) & 0xFF);",
                "  mfgFrame[8] = advSeqNum++;",
                "  mfgFrame[9] = crc8Maxim(mfgFrame, 9);",
                "  BLE.stopAdvertise();",
                "  BLE.setManufacturerData(mfgFrame, sizeof(mfgFrame)); // AD Type 0xFF",
                "  BLE.advertise();",
                '  Serial.print("{\\"ts_ms\\":");',
                "  Serial.print(millis());",
                '  Serial.print(",\\"unit_id\\":\\"unit_b\\",\\"event\\":\\"ble_adv_tx\\",\\"vbat_v\\":");',
                "  Serial.print((float)batteryMv / 1000.0f, 3);",
                '  Serial.print(",\\"event_mask\\":");',
                "  Serial.print(eventMask);",
                '  Serial.print(",\\"crc_ok\\":true,\\"payload_hex\\":\\"");',
                "  for (size_t i = 0; i < sizeof(mfgFrame); ++i) {",
                '    if (mfgFrame[i] < 0x10) Serial.print("0");',
                "    Serial.print(mfgFrame[i], HEX);",
                "  }",
                '  Serial.println("\\"}");',
                "}",
            ]
        )

    if caps["is_puck_classifier"]:
        lines.extend(
            [
                "",
                "// --- All 10 Ranked Gags Motion Classifier (Weekend Puck PoC) ---",
                "static const char* GAG_NAMES[10] = {",
                '  "01_drop_impact",',
                '  "02_checkin_scale_lift",',
                '  "03_handle_lift_tilt",',
                '  "04_carousel_spin",',
                '  "05_tarmac_rumble",',
                '  "06_inverted_90deg",',
                '  "07_freefall_scream",',
                '  "08_cargo_hold_still",',
                '  "09_overhead_bin_shake",',
                '  "10_scanner_double_tap"',
                "};",
                "static uint32_t freefallStartMs = 0;",
                "static uint32_t lastMotionMs = 0;",
                "static uint32_t lastGagMs = 0;",
                "static uint8_t shakeBursts = 0;",
                "static float prevGMag = 1.0f;",
                "",
                "static uint8_t classifyTenRankedGags(float ax, float ay, float az, float gz, uint32_t now) {",
                "  float gMag = sqrtf(ax * ax + ay * ay + az * az);",
                "  float deltaG = fabsf(gMag - prevGMag);",
                "  prevGMag = gMag;",
                "  if (gMag < 0.35f) {",
                "    if (freefallStartMs == 0) freefallStartMs = now;",
                "    if (now - freefallStartMs >= 300) { freefallStartMs = 0; return 7; } // 07 Free-fall >0.3s",
                "  } else {",
                "    freefallStartMs = 0;",
                "  }",
                "  if (gMag > 3.8f) { lastMotionMs = now; return 1; }                         // 01 Drop / Impact",
                "  if (fabsf(gz) > 95.0f) { lastMotionMs = now; return 4; }                   // 04 Carousel Spin",
                "  if (az < -0.55f) { lastMotionMs = now; return 6; }                         // 06 Inverted >90deg",
                "  if (deltaG > 0.75f) {",
                "    lastMotionMs = now;",
                "    shakeBursts++;",
                "    if (shakeBursts >= 3) { shakeBursts = 0; return 9; }                   // 09 Overhead Bin Shake",
                "    return 2;                                                              // 02 Check-In Scale Lift",
                "  }",
                "  if (ax < -0.70f || ax > 0.70f) { lastMotionMs = now; return 3; }           // 03 Handle Lift Tilt",
                "  if (deltaG > 0.25f && deltaG <= 0.75f) { lastMotionMs = now; return 5; }   // 05 Tarmac Rumble",
                "  if (now - lastMotionMs > 30000UL) { lastMotionMs = now; return 8; }        // 08 Cargo Hold Dark/Still",
                "  return 0;",
                "}",
            ]
        )

    lines.extend(
        [
            "",
            "void setup() {",
            "  Serial.begin(115200);",
            "  delay(250);",
            "  Wire.begin(); // D4=SDA, D5=SCL on Seeed Studio XIAO family",
            "  pinMode(LED_BUILTIN, OUTPUT);",
        ]
    )
    if caps["has_fsr"]:
        lines.append("  pinMode(FSR_HANDLE_PIN, INPUT); // ADC1 D0 with 10kOhm pull-down to GND")
    elif caps["has_button"] or caps["is_puck_classifier"]:
        lines.append("  pinMode(BTN_MODE_PIN, INPUT_PULLUP);")

    if caps["has_lsm6ds3"]:
        lines.append("  imuReady = (imu.begin() == 0);")
    if caps["has_i2s_amp"] and is_esp32s3:
        lines.append("  initI2SAudio();")
    if caps["has_dfplayer_pro"]:
        if is_esp32s3:
            lines.append("  Serial1.begin(115200, SERIAL_8N1, AUDIO_UART_RX_PIN, AUDIO_UART_TX_PIN);")
        else:
            lines.append("  Serial1.begin(115200);")
        lines.append("  dfPlayerReady = dfPlayer.begin(Serial1);")
        lines.append("  if (dfPlayerReady) {")
        lines.append("    dfPlayer.setVol(currentVolume);")
        lines.append("    dfPlayer.switchFunction(dfPlayer.MUSIC);")
        lines.append("    dfPlayer.setPlayMode(dfPlayer.SINGLE);")
        lines.append("  }")
    elif caps["has_dfplayer_mini"] or caps["has_uart_voice"]:
        lines.append("  Serial1.begin(9600);")

    if caps["ble_role"] == "central" and is_esp32s3:
        lines.extend(
            [
                f'  NimBLEDevice::init("{ascii_proj[:28].strip()}");',
                "  NimBLEScan* scanner = NimBLEDevice::getScan();",
                "  scanner->setAdvertisedDeviceCallbacks(new PeerAdvCallbacks(), true);",
                "  scanner->setActiveScan(true);",
                "  scanner->setInterval(80);",
                "  scanner->setWindow(45);",
                "  scanner->start(0, nullptr, false);",
            ]
        )
    elif caps["ble_role"] == "peripheral" and is_nrf52:
        lines.extend(
            [
                "  if (BLE.begin()) {",
                f'    BLE.setLocalName("{ascii_proj[:24].strip()}");',
                "    updateBleManufacturerAdv(0x0000, 3000);",
                "  }",
            ]
        )

    lines.append(
        f'  Serial.println("{{\\"event\\":\\"boot\\",\\"board\\":\\"{board_id}\\",\\"project\\":\\"{safe_proj}\\"}}");'
    )
    lines.append("}")
    lines.append("")
    lines.append("void loop() {")
    lines.append("  uint32_t now = millis();")

    if caps["ble_role"] == "peripheral" and is_nrf52:
        lines.append("  BLE.poll();")

    if caps["has_fsr"]:
        lines.extend(
            [
                "  static uint32_t lastFsrMs = 0;",
                "  int fsrRaw = analogRead(FSR_HANDLE_PIN);",
                "  if (fsrRaw > FSR_GRIP_THRESHOLD && now - lastFsrMs > 1800) {",
                "    lastFsrMs = now;",
                '    Serial.print("{\\"ts_ms\\":"); Serial.print(now);',
                '    Serial.print(",\\"unit_id\\":\\"unit_a\\",\\"event\\":\\"handle_grip\\",\\"fsr_raw\\":");',
                '    Serial.print(fsrRaw); Serial.println("}");',
                "    playI2SToneCue(660, 140);" if (caps["has_i2s_amp"] and is_esp32s3) else "    digitalWrite(LED_BUILTIN, LOW);",
                "  }",
            ]
        )

    if caps["is_puck_classifier"]:
        lines.extend(
            [
                "  static uint32_t lastBtnMs = 0;",
                "  if (digitalRead(BTN_MODE_PIN) == LOW && now - lastBtnMs > 320) {",
                "    lastBtnMs = now;",
                "    currentVolume = (currentVolume >= 28) ? 10 : (currentVolume + 6);" if caps["has_dfplayer_pro"] else "    // Toggle volume",
                "    if (dfPlayerReady) dfPlayer.setVol(currentVolume);" if caps["has_dfplayer_pro"] else "",
                '    playDfProTrack(10, GAG_NAMES[9]);' if caps["has_dfplayer_pro"] else "",
                "  }",
            ]
        )

    lines.extend(
        [
            "  static uint32_t lastPollMs = 0;",
            "  if (now - lastPollMs >= 200) {",
            "    lastPollMs = now;",
            "    digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));",
        ]
    )
    if caps["has_lsm6ds3"]:
        lines.extend(
            [
                "    float ax = imuReady ? imu.readFloatAccelX() : 0.0f;",
                "    float ay = imuReady ? imu.readFloatAccelY() : 0.0f;",
                "    float az = imuReady ? imu.readFloatAccelZ() : 1.0f;",
                "    float gz = imuReady ? imu.readFloatGyroZ()  : 0.0f;",
                "    float gMag = sqrtf(ax * ax + ay * ay + az * az);",
            ]
        )
        if caps["is_puck_classifier"]:
            lines.extend(
                [
                    "    uint8_t gag = classifyTenRankedGags(ax, ay, az, gz, now);",
                    "    if (gag > 0 && now - lastGagMs >= 1600) {",
                    "      lastGagMs = now;",
                    "      playDfProTrack(gag, GAG_NAMES[gag - 1]);" if caps["has_dfplayer_pro"] else '      Serial.printf("{\\"ts_ms\\":%lu,\\"event\\":\\"%s\\"}\\n", (unsigned long)now, GAG_NAMES[gag - 1]);',
                    "    }",
                ]
            )
        elif caps["ble_role"] == "peripheral" and is_nrf52:
            lines.extend(
                [
                    "    uint16_t newMask = activeEventMask;",
                    "    if (gMag > 3.8f) newMask |= (1u << 0);        // b0: Drop >4G",
                    "    if (fabsf(gz) > 95.0f) newMask |= (1u << 1);  // b1: Carousel Spin",
                    "    if (az < -0.55f) newMask |= (1u << 3);        // b3: Inverted >90deg",
                    "    if (newMask != activeEventMask) {",
                    "      activeEventMask = newMask;",
                    "      updateBleManufacturerAdv(activeEventMask, 2980);",
                    '      playDfProTrack(1, "trauma_event");' if caps["has_dfplayer_pro"] else "",
                    "    }",
                ]
            )
        else:
            lines.extend(
                [
                    '    Serial.print("{\\"ts_ms\\":"); Serial.print(now);',
                    f'    Serial.print(",\\"board\\":\\"{board_id}\\",\\"event\\":\\"telemetry\\",\\"g_mag\\":");',
                    "    Serial.print(gMag, 2);",
                    '    Serial.println("}");',
                ]
            )
    else:
        lines.extend(
            [
                "    int sensorRaw = analogRead(D0);",
                f'    Serial.print("{{\\"board\\":\\"{board_id}\\",\\"uptime_ms\\":");',
                "    Serial.print(now);",
                '    Serial.print(",\\"a0_raw\\":");',
                "    Serial.print(sensorRaw);",
                '    Serial.println("}");',
            ]
        )

    lines.extend(["  }", "}"])
    return "\n".join(ln for ln in lines if ln is not None) + "\n"


def generate_prototype_code(
    attachments: Sequence[Dict[str, Any]],
    project_name: str = "Prototype",
    board_id: str = "microbit_v2",
    *,
    sim_rules: Optional[Sequence[Dict[str, Any]]] = None,
    device_link_protocol: Optional[Dict[str, Any]] = None,
) -> str:
    """Auto-generate ready-to-run board-specific code for all attached accessories."""
    if board_id in XIAO_BOARD_IDS or board_id == "esp32_cam_ov2640":
        return _generate_xiao_mg24_arduino(
            attachments,
            project_name=project_name,
            board_id=board_id,
            sim_rules=sim_rules,
            device_link_protocol=device_link_protocol,
        )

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
    "xiao_esp32s3": {
        "dimensions_mm": [21.0, 17.8, 11.8],
        "width_mm": 21.0,
        "length_mm": 17.8,
        "pcb_thickness_mm": 1.6,
        "mass_g": 3.4,
        "mounting_holes_mm": [[-8.0, -6.5, 2.0], [8.0, -6.5, 2.0], [-8.0, 6.5, 2.0], [8.0, 6.5, 2.0]],
        "svg_icon_kind": "xiao_esp32s3",
    },
    "xiao_esp32s3_sense": {
        "dimensions_mm": [21.0, 17.8, 15.0],
        "width_mm": 21.0,
        "length_mm": 17.8,
        "pcb_thickness_mm": 1.6,
        "mass_g": 5.0,
        "mounting_holes_mm": [[-8.0, -6.5, 2.0], [8.0, -6.5, 2.0], [-8.0, 6.5, 2.0], [8.0, 6.5, 2.0]],
        "svg_icon_kind": "xiao_esp32s3_sense",
    },
    "xiao_mg24_sense": {
        "dimensions_mm": [21.0, 17.8, 7.2],
        "width_mm": 21.0,
        "length_mm": 17.8,
        "pcb_thickness_mm": 1.6,
        "mass_g": 2.5,
        "mounting_holes_mm": [[-8.0, -6.5, 2.0], [8.0, -6.5, 2.0], [-8.0, 6.5, 2.0], [8.0, 6.5, 2.0]],
        "svg_icon_kind": "xiao_mg24_sense",
    },
    "xiao_nrf52840": {
        "dimensions_mm": [21.0, 17.8, 7.2],
        "width_mm": 21.0,
        "length_mm": 17.8,
        "pcb_thickness_mm": 1.6,
        "mass_g": 2.6,
        "mounting_holes_mm": [[-8.0, -6.5, 2.0], [8.0, -6.5, 2.0], [-8.0, 6.5, 2.0], [8.0, 6.5, 2.0]],
        "svg_icon_kind": "xiao_nrf52840",
    },
    "esp32_cam_ov2640": {
        "dimensions_mm": [40.5, 27.0, 12.0],
        "width_mm": 40.5,
        "length_mm": 27.0,
        "pcb_thickness_mm": 1.6,
        "mass_g": 10.0,
        "mounting_holes_mm": [[-17.0, -10.5, 2.5], [17.0, -10.5, 2.5]],
        "svg_icon_kind": "esp32_cam_ov2640",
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

    # Populate Seeed Studio XIAO family defaults by protocol/category
    if cat == "power":
        x_pin = {"pin": "5V" if acc.get("requires_5v") else "3V3", "secondary_pin": None}
    elif "i2c" in proto:
        x_pin = {"pin": "D4", "secondary_pin": "D5"}
    elif "i2s" in proto:
        x_pin = {"pin": "D1", "secondary_pin": "D2"}
    elif "pwm" in proto or "servo" in proto or "neopixel" in proto:
        x_pin = {"pin": "D3", "secondary_pin": None}
    elif "uart" in proto:
        x_pin = {"pin": "D6", "secondary_pin": "D7"}
    elif "tm1640" in proto:
        x_pin = {"pin": "D1", "secondary_pin": "D2"}
    else:
        x_pin = {"pin": "D0", "secondary_pin": None}
    for xid in XIAO_BOARD_IDS:
        pins_map.setdefault(xid, dict(x_pin))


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
MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY = "microbit_custom_components_json"
_CUSTOM_COMPONENTS_LOCK = threading.Lock()
_CUSTOM_COMPONENTS_REPO: Any = None


def _build_custom_spec(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a user-created custom component into a full catalog accessory dict."""
    raw_name = str(payload.get("name") or "Custom Module").strip()[:64]
    slug = re.sub(r"[^a-z0-9]+", "_", raw_name.lower()).strip("_")[:28] or "custom_part"
    part_id = str(payload.get("id") or f"custom_{slug}_{uuid.uuid4().hex[:4]}")
    category = str(payload.get("category") or "sensor").strip().lower()
    if category not in {"sensor", "actuator", "display", "audio", "power", "helper", "mechanical"}:
        category = "sensor"

    dims = payload.get("dimensions_mm") or [30.0, 22.0, 10.0]
    if isinstance(dims, (list, tuple)) and len(dims) >= 3:
        w = round(max(4.0, min(250.0, float(dims[0]))), 1)
        l = round(max(4.0, min(250.0, float(dims[1]))), 1)
        h = round(max(1.5, min(150.0, float(dims[2]))), 1)
    else:
        w, l, h = 30.0, 22.0, 10.0

    voltage_v = round(max(1.8, min(24.0, float(payload.get("voltage_v", payload.get("voltage_min_v", 3.3))))), 1)
    current_ma = round(max(0.0, min(5000.0, float(payload.get("current_ma", 25.0)))), 1)
    unit_cost_usd = round(max(0.0, min(2000.0, float(payload.get("unit_cost_usd", 4.5)))), 2)
    protocol = str(payload.get("protocol") or "Digital GPIO").strip()[:32]
    color_hex = str(payload.get("color_hex") or "#14b8a6").strip()
    if not re.match(r"^#[0-9a-fA-F]{6}$", color_hex):
        color_hex = "#14b8a6"

    proto_lower = protocol.lower()
    is_i2c = "i2c" in proto_lower
    is_pwm = "pwm" in proto_lower
    is_i2s = "i2s" in proto_lower
    is_uart = "uart" in proto_lower
    is_power = category == "power" or proto_lower == "power"
    is_mech = category == "mechanical" or proto_lower == "mechanical"
    is_speaker = "audio out" in proto_lower or "speaker" in proto_lower

    if is_i2c:
        default_pin, secondary_pin = "P19", "P20"
        xiao_pin, xiao_sec = "D4", "D5"
        allowed_pins = ["P19", "D4", "GPIO3", "I2C_1", "I2C_2"]
        wires = [
            {"from": "SCL", "to_role": "signal", "color": "#facc15"},
            {"from": "SDA", "to_role": "secondary", "color": "#22d3ee"},
            {"from": f"VCC ({voltage_v}V)", "to_role": "5V" if voltage_v >= 4.5 else "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ]
    elif is_i2s:
        default_pin, secondary_pin = "P0", "P1"
        xiao_pin, xiao_sec = "D1", "D2"
        allowed_pins = ["D1", "D2", "D3", "GPIO18", "P0"]
        wires = [
            {"from": "BCLK", "to_role": "signal", "color": "#38bdf8"},
            {"from": "LRC / WS", "to_role": "secondary", "color": "#a855f7"},
            {"from": f"VIN ({voltage_v}V)", "to_role": "5V" if voltage_v >= 4.5 else "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ]
    elif is_uart:
        default_pin, secondary_pin = "P8", "P12"
        xiao_pin, xiao_sec = "D6", "D7"
        allowed_pins = ["D6", "D7", "P8", "P12", "GPIO17", "IO_1"]
        wires = [
            {"from": "TX", "to_role": "signal", "color": "#38bdf8"},
            {"from": "RX", "to_role": "secondary", "color": "#facc15"},
            {"from": f"VCC ({voltage_v}V)", "to_role": "5V" if voltage_v >= 4.5 else "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ]
    elif is_power:
        default_pin, secondary_pin = ("5V" if voltage_v >= 4.5 else "3V"), None
        xiao_pin, xiao_sec = ("5V" if voltage_v >= 4.5 else "3V3"), None
        allowed_pins = ["3V3", "5V", "3V", "BAT+"]
        wires = [
            {"from": f"+{voltage_v}V", "to_role": "5V" if voltage_v >= 4.5 else "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ]
    elif is_mech:
        default_pin, secondary_pin = "MECH", None
        xiao_pin, xiao_sec = "MECH", None
        allowed_pins = ["MECH", "GND"]
        wires = [{"from": "Mount", "to_role": "GND", "color": "#94a3b8"}]
    elif is_speaker:
        default_pin, secondary_pin = "P0", None
        xiao_pin, xiao_sec = "SPK_OUT", None
        allowed_pins = ["SPK_OUT", "D3", "P0", "GPIO18"]
        wires = [
            {"from": "SPK+", "to_role": "signal", "color": "#f97316"},
            {"from": "SPK-", "to_role": "GND", "color": "#334155"},
        ]
    else:
        default_pin, secondary_pin = "P0", None
        xiao_pin, xiao_sec = "D0", None
        allowed_pins = ["P0", "P1", "P2", "P8", "P12", "D0", "D1", "D2", "D3", "D8", "D9", "D10", "GPIO17", "GPIO18", "GPIO27", "IO_1", "IO_2"]
        wires = [
            {"from": "SIG" if not is_pwm else "PWM", "to_role": "signal", "color": color_hex},
            {"from": f"VCC ({voltage_v}V)", "to_role": "5V" if voltage_v >= 4.5 else "3V", "color": "#ef4444"},
            {"from": "GND", "to_role": "GND", "color": "#334155"},
        ]

    shape_hint = str(payload.get("shape_hint") or "pcb").strip()[:32]
    raw_hints = payload.get("enclosure_hints") or []
    enclosure_hints = [str(h).strip()[:32] for h in raw_hints if str(h).strip()] if isinstance(raw_hints, list) else []
    vendor_url = str(payload.get("vendor_url") or "").strip()[:300]
    notes = str(payload.get("notes") or "").strip()[:240]
    battery_mah = payload.get("battery_mah")

    desc = str(payload.get("summary") or f"Custom {protocol} {category} ({w}×{l}×{h} mm, {voltage_v}V, {int(current_ma)}mA)").strip()[:160]
    raw_svg_icon = str(payload.get("svg_icon_kind") or "").strip()
    svg_icon_kind = raw_svg_icon or (shape_hint if shape_hint != "pcb" else "generic")
    spec: Dict[str, Any] = {
        "id": part_id,
        "name": raw_name,
        "vendor": str(payload.get("vendor") or "Custom User Part").strip()[:48],
        "category": category,
        "custom": True,
        "color_hex": color_hex,
        "ic": str(payload.get("ic") or "Custom PCB").strip()[:48],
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
            "xiao_esp32s3": {"pin": xiao_pin, "secondary_pin": xiao_sec},
            "xiao_mg24_sense": {"pin": xiao_pin, "secondary_pin": xiao_sec},
            "xiao_nrf52840": {"pin": xiao_pin, "secondary_pin": xiao_sec},
            "microbit_v2": {"pin": default_pin, "secondary_pin": secondary_pin},
            "rpi5_16gb": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "rpi4_8gb": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "rpi_zero2w": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "universal_pi": {"pin": "GPIO3" if is_i2c else "GPIO17", "secondary_pin": "GPIO2" if is_i2c else None},
            "puppypi_pro": {"pin": "I2C_1" if is_i2c else "IO_1", "secondary_pin": None},
        },
        "needs_power": not is_mech,
        "power_note": f"{voltage_v}V / ~{int(current_ma)} mA component.",
        "how_it_works": notes or desc,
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
        "svg_icon_kind": svg_icon_kind,
        "shape_hint": shape_hint,
        "enclosure_hints": enclosure_hints,
    }
    if vendor_url:
        spec["vendor_url"] = vendor_url
    if notes:
        spec["notes"] = notes
    if battery_mah is not None:
        try:
            spec["battery_mah"] = int(float(battery_mah))
        except (TypeError, ValueError):
            pass
    _populate_board_pin_maps(spec)
    return spec


def _save_custom_components_file() -> None:
    """Persist all custom user components to ``CUSTOM_COMPONENTS_PATH``."""
    with _CUSTOM_COMPONENTS_LOCK:
        custom_items = [dict(a) for a in MICROBIT_ACCESSORIES if a.get("custom")]
    try:
        CUSTOM_COMPONENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        CUSTOM_COMPONENTS_PATH.write_text(json.dumps(custom_items, indent=2), encoding="utf-8")
    except Exception as exc:
        sys.stderr.write(f"[catalog] Failed to save custom components: {exc}\n")


def _persist_custom_components_to_repo() -> bool:
    """Persist all custom user components to the attached settings repository."""
    with _CUSTOM_COMPONENTS_LOCK:
        repo = _CUSTOM_COMPONENTS_REPO
        custom_items = [dict(a) for a in MICROBIT_ACCESSORIES if a.get("custom")]
    if repo is None or not hasattr(repo, "upsert_settings"):
        return False
    try:
        payload = json.dumps(custom_items)
        repo.upsert_settings(
            {MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY: payload},
            source_ip="microbit_catalog",
        )
        return True
    except Exception as exc:
        sys.stderr.write(f"[catalog] Failed to persist custom components to repository: {exc}\n")
        return False


def attach_custom_components_repository(repo: Any) -> int:
    """Attach a settings repository and hydrate persisted custom hardware components.

    Reads ``MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY`` from ``repo.get_settings_raw()``
    (or ``get_raw_settings()``), parses the JSON list of custom component specs, and
    registers any missing custom components into ``MICROBIT_ACCESSORIES`` and
    ``ACCESSORY_BY_ID``. If the repository does not have any custom components stored
    yet but local disk already loaded some, persists them into ``repo`` so nothing is
    lost across redeploys.

    Args:
        repo: Settings repository implementing ``get_settings_raw()`` (or
            ``get_raw_settings()``) and ``upsert_settings()``.

    Returns:
        Number of custom components hydrated from ``repo`` (or seeded from local
        memory into ``repo`` when ``repo`` had none stored yet).
    """
    global _CUSTOM_COMPONENTS_REPO
    with _CUSTOM_COMPONENTS_LOCK:
        _CUSTOM_COMPONENTS_REPO = repo
    if repo is None:
        return 0

    getter = getattr(repo, "get_settings_raw", None) or getattr(repo, "get_raw_settings", None)
    if getter is None:
        return 0

    try:
        raw = getter() or {}
    except Exception as exc:
        sys.stderr.write(f"[catalog] Failed to load custom components from repository: {exc}\n")
        return 0

    blob = str(raw.get(MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY) or "").strip()
    parsed: List[Any] = []
    if blob:
        try:
            decoded = json.loads(blob)
            if isinstance(decoded, list):
                parsed = decoded
        except Exception as exc:
            sys.stderr.write(f"[catalog] Failed to parse persisted custom components JSON: {exc}\n")
            return 0

    if parsed:
        hydrated = 0
        with _CUSTOM_COMPONENTS_LOCK:
            for item in parsed:
                if not isinstance(item, dict) or not item.get("id"):
                    continue
                spec = _build_custom_spec(item)
                spec["custom"] = True
                if not spec.get("svg_icon_kind"):
                    spec["svg_icon_kind"] = "generic"
                _populate_board_pin_maps(spec)
                part_id = spec["id"]
                if part_id not in ACCESSORY_BY_ID:
                    MICROBIT_ACCESSORIES.append(spec)
                    ACCESSORY_BY_ID[part_id] = spec
                hydrated += 1
        return hydrated

    with _CUSTOM_COMPONENTS_LOCK:
        local_custom = [a for a in MICROBIT_ACCESSORIES if a.get("custom")]
    if local_custom:
        _persist_custom_components_to_repo()
        return len(local_custom)
    return 0


def load_custom_components() -> List[Dict[str, Any]]:
    """Load persisted custom components into ``MICROBIT_ACCESSORIES`` and ``ACCESSORY_BY_ID``."""
    if not CUSTOM_COMPONENTS_PATH.exists():
        return []
    try:
        raw = json.loads(CUSTOM_COMPONENTS_PATH.read_text(encoding="utf-8"))
        loaded: List[Dict[str, Any]] = []
        if isinstance(raw, list):
            with _CUSTOM_COMPONENTS_LOCK:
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
    """Create, register, and persist a custom hardware component.

    Args:
        payload: Custom hardware component fields.

    Returns:
        Normalized custom component specification registered in memory and persisted
        to the attached repository (when available) as well as the local JSON file.
    """
    spec = _build_custom_spec(payload)
    with _CUSTOM_COMPONENTS_LOCK:
        # Replace existing with same id or append
        for i, existing in enumerate(MICROBIT_ACCESSORIES):
            if existing["id"] == spec["id"]:
                MICROBIT_ACCESSORIES[i] = spec
                break
        else:
            MICROBIT_ACCESSORIES.append(spec)
        ACCESSORY_BY_ID[spec["id"]] = spec
    _save_custom_components_file()
    _persist_custom_components_to_repo()
    return spec


def delete_custom_component(part_id: str) -> bool:
    """Delete a custom user component by ID (built-in catalog parts cannot be deleted).

    Args:
        part_id: Catalog ID of the custom component to delete.

    Returns:
        ``True`` if the custom component existed and was removed, else ``False``.
    """
    with _CUSTOM_COMPONENTS_LOCK:
        spec = ACCESSORY_BY_ID.get(part_id)
        if not spec or not spec.get("custom"):
            return False
        MICROBIT_ACCESSORIES[:] = [a for a in MICROBIT_ACCESSORIES if a["id"] != part_id]
        ACCESSORY_BY_ID.pop(part_id, None)
    _save_custom_components_file()
    _persist_custom_components_to_repo()
    return True


load_custom_components()


