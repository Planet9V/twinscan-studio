"""Remote Raspberry Pi 5 USB Serial Bridge for BBC micro:bit v2.2.

Probes, deploys MicroPython ``main.py``, runs live hardware self-tests, and
reads real-time accelerometer / temperature / sound / button telemetry over
``/dev/ttyACM0`` on the connected Raspberry Pi host using Fernet-encrypted
fleet SSH credentials (with 3x retry and ``sys.stderr`` error logging).
"""

from __future__ import annotations

import base64
import io
import json
import os
import pty
import select
import sys
import time
import zipfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.microbit.catalog import (
    ACCESSORY_BY_ID,
    BOARD_PROFILES,
    _detect_xiao_capabilities,
    generate_prototype_code,
    validate_project_wiring,
)
from src.microbit.field_test import sanitize_device_link_protocol

MAX_BRIDGE_RETRIES = 3

# Latest telemetry heartbeat pushed by src/bridge/mac_xiao_bridge.py (host macOS USB bridge)
_XIAO_LIVE_STATE: Dict[str, Any] = {
    "connected": False,
    "port": None,
    "vid": "0x2886",
    "pid": "0x0062",
    "serial_number": None,
    "last_seen_ts": 0.0,
    "recent_lines": [],
    "telemetry": {},
}


def resolve_microbit_host(robot_store: Any, host_robot_id: Optional[str] = None) -> Tuple[str, str, str, str]:
    """Find the registered Raspberry Pi node hosting the BBC micro:bit v2.2.

    Args:
        robot_store: Registered fleet store with ``list_robots`` and ``get_robot_ssh_password``.
        host_robot_id: Optional explicit robot/Pi UUID.

    Returns:
        Tuple ``(ip_address, ssh_user, ssh_password, host_name)``.

    Raises:
        ValueError: If no suitable Raspberry Pi host is registered.
    """
    if robot_store is None:
        raise ValueError("Fleet robot store unavailable.")
    robots = list(robot_store.list_robots() or [])
    target = None
    if host_robot_id:
        target = next((r for r in robots if r.get("id") == host_robot_id), None)
    if target is None:
        target = next((r for r in robots if "pi 5" in str(r.get("name", "")).lower() or "rasp5" in str(r.get("name", "")).lower()), None)
    if target is None and robots:
        target = robots[0]
    if target is None:
        raise ValueError("No Raspberry Pi host found in Fleet.")
    ip = str(target.get("ip_address") or "").strip()
    user = str(target.get("ssh_user") or "ox").strip()
    pw = ""
    if hasattr(robot_store, "get_robot_ssh_password"):
        pw = robot_store.get_robot_ssh_password(target["id"]) or ""
    return ip, user, pw, str(target.get("name") or ip)


def _ssh_exec(ip: str, user: str, password: str, cmd: str, timeout_s: float = 14.0) -> str:
    last_err = "unknown"
    for attempt in range(1, MAX_BRIDGE_RETRIES + 1):
        try:
            pid, fd = pty.fork()
            if pid == 0:
                os.execvp(
                    "ssh",
                    [
                        "ssh",
                        "-o",
                        "StrictHostKeyChecking=no",
                        "-o",
                        "ConnectTimeout=5",
                        f"{user}@{ip}",
                        cmd,
                    ],
                )
            out = bytearray()
            sent_pw = False
            deadline = time.time() + timeout_s
            while time.time() < deadline:
                r, _, _ = select.select([fd], [], [], 0.2)
                if not r:
                    continue
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                out.extend(chunk)
                if not sent_pw and b"password:" in out.lower():
                    os.write(fd, (password + "\n").encode("utf-8"))
                    sent_pw = True
            try:
                os.waitpid(pid, 0)
            except Exception:
                pass
            return out.decode("utf-8", errors="replace")
        except Exception as exc:
            last_err = str(exc)
            sys.stderr.write(f"[microbit.bridge] SSH error attempt {attempt}/{MAX_BRIDGE_RETRIES}: {exc}\n")
            time.sleep(0.4 * attempt)
    raise RuntimeError(f"SSH bridge to {ip} failed: {last_err}")


def probe_microbit_hardware(ip: str, user: str, password: str, host_name: str) -> Dict[str, Any]:
    """Check whether a BBC micro:bit v2.2 (``0d28:0204``) is attached to the host Pi."""
    cmd = r'''python3 - << 'PYEOF'
import json, os, subprocess
usb = subprocess.run(["lsusb"], capture_output=True, text=True).stdout
found = "0d28:0204" in usb.lower()
tty = "/dev/ttyACM0" if os.path.exists("/dev/ttyACM0") else None
drive = os.path.exists("/dev/disk/by-label/MICROBIT")
print("MB_STATUS:" + json.dumps({"connected": found and bool(tty), "usb_detected": found, "serial_port": tty, "flash_drive": drive}))
PYEOF'''
    out = _ssh_exec(ip, user, password, cmd, timeout_s=10.0)
    for line in out.splitlines():
        if "MB_STATUS:" in line:
            data = json.loads(line.split("MB_STATUS:", 1)[1].strip())
            return {**data, "host_ip": ip, "host_name": host_name}
    return {"connected": False, "usb_detected": False, "serial_port": None, "flash_drive": False, "host_ip": ip, "host_name": host_name}


def deploy_micropython_code(ip: str, user: str, password: str, code: str) -> Dict[str, Any]:
    """Upload ``main.py`` via MicroPython raw REPL on ``/dev/ttyACM0`` and soft-reboot."""
    code_json = json.dumps(code)
    cmd = f'''python3 - << 'PYEOF'
import json, serial, time
CODE = {code_json}
s = serial.Serial("/dev/ttyACM0", 115200, timeout=0.5)
s.write(b"\\x03\\x03")
time.sleep(0.35)
s.read(4096)
s.write(b"\\x01")
time.sleep(0.3)
s.read(4096)
payload = f"f = open('main.py', 'w')\\nf.write({{CODE!r}})\\nf.close()\\nprint('DEPLOY_OK')\\n"
s.write(payload.encode("utf-8") + b"\\x04")
time.sleep(0.9)
up_resp = s.read(4096).decode("utf-8", errors="replace")
s.write(b"\\x02")
time.sleep(0.2)
s.write(b"\\x04")
time.sleep(1.2)
boot_resp = s.read(4096).decode("utf-8", errors="replace")
s.close()
print("MB_DEPLOY:" + json.dumps({{"ok": "DEPLOY_OK" in up_resp, "upload": up_resp.strip()[-120:], "boot": boot_resp.strip()[-300:]}}))
PYEOF'''
    out = _ssh_exec(ip, user, password, cmd, timeout_s=15.0)
    for line in out.splitlines():
        if "MB_DEPLOY:" in line:
            return json.loads(line.split("MB_DEPLOY:", 1)[1].strip())
    raise RuntimeError("micro:bit deploy did not return confirmation (check USB cable on Pi 5).")


def read_microbit_live_sensors(ip: str, user: str, password: str, run_chime: bool = False) -> Dict[str, Any]:
    """Read live accelerometer, temperature, light, sound level, and buttons from micro:bit v2.2."""
    chime_line = "audio.play(Sound.HAPPY, wait=True); display.show(Image.YES); " if run_chime else ""
    cmd = f'''python3 - << 'PYEOF'
import json, serial, time
s = serial.Serial("/dev/ttyACM0", 115200, timeout=0.4)
s.write(b"\\x03\\x03")
time.sleep(0.25)
s.read(4096)
s.write(b"\\x01")
time.sleep(0.2)
s.read(4096)
snippet = (
    "from microbit import *; import audio, json; "
    "{chime_line}"
    "d={{'ax':accelerometer.get_x(),'ay':accelerometer.get_y(),'az':accelerometer.get_z(),"
    "'temp_c':temperature(),'light':display.read_light_level(),'sound':microphone.sound_level(),"
    "'btn_a':button_a.is_pressed(),'btn_b':button_b.is_pressed(),'logo':pin_logo.is_touched()}}; "
    "print('SENS:' + json.dumps(d))\\n"
)
s.write(snippet.encode("utf-8") + b"\\x04")
time.sleep(1.0 if {str(run_chime)} else 0.55)
resp = s.read(4096).decode("utf-8", errors="replace")
# Soft-reboot back into user's main.py
s.write(b"\\x02")
time.sleep(0.1)
s.write(b"\\x04")
s.close()
for ln in resp.splitlines():
    if "SENS:" in ln:
        print("MB_SENS:" + ln.split("SENS:", 1)[1].strip())
        break
PYEOF'''
    out = _ssh_exec(ip, user, password, cmd, timeout_s=12.0)
    for line in out.splitlines():
        if "MB_SENS:" in line:
            data = json.loads(line.split("MB_SENS:", 1)[1].strip())
            return {"ok": True, "sensors": data}
    raise RuntimeError("Could not read live sensors from micro:bit v2.2 on /dev/ttyACM0.")


def update_xiao_heartbeat(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Update cached live state from the macOS XIAO MG24 USB serial bridge."""
    _XIAO_LIVE_STATE["connected"] = bool(payload.get("connected", True))
    if payload.get("port"):
        _XIAO_LIVE_STATE["port"] = str(payload["port"])
    if payload.get("serial_number"):
        _XIAO_LIVE_STATE["serial_number"] = str(payload["serial_number"])
    _XIAO_LIVE_STATE["last_seen_ts"] = time.time()
    line = str(payload.get("line") or "").strip()
    if line:
        hist = list(_XIAO_LIVE_STATE.get("recent_lines") or [])
        hist.append(line)
        _XIAO_LIVE_STATE["recent_lines"] = hist[-25:]
    if isinstance(payload.get("telemetry"), dict):
        _XIAO_LIVE_STATE["telemetry"] = dict(payload["telemetry"])
    return get_xiao_live_state()


def get_xiao_live_state() -> Dict[str, Any]:
    """Return current live status of Seeed Studio XIAO MG24 Sense via host bridge."""
    age = time.time() - float(_XIAO_LIVE_STATE.get("last_seen_ts") or 0.0)
    fresh = bool(_XIAO_LIVE_STATE.get("connected")) and age <= 12.0
    return {
        **_XIAO_LIVE_STATE,
        "connected": fresh,
        "age_s": round(age, 1) if _XIAO_LIVE_STATE.get("last_seen_ts") else None,
    }


def deploy_ssh_python_project(
    ip: str,
    user: str,
    password: str,
    project_name: str,
    code: str,
    *,
    is_ros2: bool = False,
) -> Dict[str, Any]:
    """Upload Python 3 or ROS 2 Humble node code over SSH and verify syntax via ``py_compile``."""
    slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(project_name or "prototype"))[:40] or "prototype"
    fname = "ros2_node.py" if is_ros2 else "app.py"
    remote_dir = f"~/twinscan_projects/{slug}"
    remote_path = f"{remote_dir}/{fname}"
    b64 = base64.b64encode(code.encode("utf-8")).decode("ascii")
    cmd = (
        f"mkdir -p {remote_dir} && "
        f"echo '{b64}' | base64 -d > {remote_path} && "
        f"python3 -m py_compile {remote_path} && "
        f"echo \"SSH_DEPLOY_OK:{remote_path}\""
    )
    out = _ssh_exec(ip, user, password, cmd, timeout_s=15.0)
    ok = "SSH_DEPLOY_OK:" in out
    if not ok:
        raise RuntimeError(f"SSH deployment verification failed on {ip}: {out.strip()[-240:]}")
    return {
        "ok": True,
        "host_ip": ip,
        "remote_path": remote_path,
        "syntax_ok": True,
        "upload": f"Uploaded & syntax-verified {remote_path}",
        "boot": out.strip()[-240:],
    }


def probe_board_hardware(
    board_id: str,
    robot_store: Any,
    host_robot_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Probe readiness for the active Hardware Basis (micro:bit, Pi 4/5/Zero/Universal, PuppyPi, or XIAO MG24)."""
    bid = str(board_id or "microbit_v2")
    profile = BOARD_PROFILES.get(bid) or BOARD_PROFILES["microbit_v2"]
    deploy_mode = str(profile.get("deploy_mode") or "usb_micropython")

    if bid in {"xiao_mg24_sense", "xiao_esp32s3", "xiao_esp32s3_sense", "xiao_nrf52840", "esp32_cam_ov2640"}:
        live = get_xiao_live_state()
        usb_ids = profile.get("usb_ids") or {}
        vid_pid = f"{str(usb_ids.get('vid', '0x2886')).replace('0x', '')}:{str(usb_ids.get('pid', '0x0062')).replace('0x', '')}"
        return {
            "board_id": bid,
            "deploy_mode": deploy_mode,
            "connected": bool(live.get("connected")),
            "host_name": "MacBook USB Bridge" if live.get("connected") else "Local USB / WebSerial",
            "serial_port": live.get("port") or f"/dev/cu.usbmodem* ({vid_pid})",
            "usb_ids": usb_ids,
            "webserial_supported": True,
            "bridge_cmd": ".venv/bin/python -m src.bridge.mac_xiao_bridge",
            "live": live,
        }

    ip, user, pw, host_name = resolve_microbit_host(robot_store, host_robot_id)
    if bid == "microbit_v2":
        res = probe_microbit_hardware(ip, user, pw, host_name)
        return {**res, "board_id": bid, "deploy_mode": deploy_mode}

    # Pi 5 / Pi 4 / Pi Zero 2 W / Universal Pi / PuppyPi Pro (SSH fleet targets)
    return {
        "board_id": bid,
        "deploy_mode": deploy_mode,
        "connected": bool(ip),
        "usb_detected": False,
        "serial_port": f"ssh://{user}@{ip}",
        "host_ip": ip,
        "host_name": host_name,
    }


def _build_platformio_lib_deps(
    board_id: str,
    attachments: Sequence[Dict[str, Any]],
    project_name: str = "",
    device_link_protocol: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Compute real PlatformIO ``lib_deps`` entries matching the board and attached accessories."""
    caps = _detect_xiao_capabilities(
        attachments,
        board_id,
        project_name=project_name,
        device_link_protocol=device_link_protocol,
    )
    deps: List[str] = []
    if caps["ble_role"] == "central" and board_id in {"xiao_esp32s3", "xiao_esp32s3_sense"}:
        deps.append("h2zero/NimBLE-Arduino@^1.4.2")
    elif caps["ble_role"] == "peripheral" and board_id == "xiao_nrf52840":
        deps.append("arduino-libraries/ArduinoBLE@^1.3.6")
    if caps["has_lsm6ds3"]:
        deps.append("sparkfun/SparkFun LSM6DS3 Breakout@^1.0.3")
    if caps["has_dfplayer_pro"]:
        deps.append("dfrobot/DFRobot_DF1201S@^1.0.2")
    elif caps["has_dfplayer_mini"]:
        deps.append("dfrobot/DFRobotDFPlayerMini@^1.0.6")
    if caps["has_mpu6050"]:
        deps.append("adafruit/Adafruit MPU6050@^2.2.6")
    att_ids = {str(a.get("accessory_id") or "").lower() for a in attachments}
    if "oled_ssd1306" in att_ids:
        deps.append("adafruit/Adafruit SSD1306@^2.5.10")
    if "neopixel_8" in att_ids:
        deps.append("adafruit/Adafruit NeoPixel@^1.12.3")
    return deps


def build_wiring_and_bringup_md(project: Dict[str, Any]) -> str:
    """Generate a hardware-accurate pin-by-pin wiring sheet and cold-test bring-up guide.

    Includes explicit power rail safety rules (e.g. wiring NS4168/MAX98357A Class-D
    amps to ``VBAT`` instead of ``3V3`` LDO, and CRITICAL 6V series -> 3.0V parallel
    rewiring + UL 4200A M2 captive screw checks for ``qteatak_2xcr2032_switch_holder``),
    cold-test multimeter continuity/voltage checks, and multi-device link protocol notes.

    Args:
        project: Hardware project dictionary containing ``board_id``, ``attachments``,
            optional ``sim_rules``, and optional ``device_link_protocol``.

    Returns:
        Markdown document string for ``WIRING_AND_BRINGUP.md``.
    """
    bid = str(project.get("board_id") or "xiao_mg24_sense")
    profile = BOARD_PROFILES.get(bid) or BOARD_PROFILES["xiao_mg24_sense"]
    board_name = str(profile.get("name") or bid)
    proj_name = str(project.get("name") or f"{bid} Prototype")
    attachments = list(project.get("attachments") or [])
    fam = project.get("product_family") if isinstance(project.get("product_family"), dict) else {}
    raw_proto = project.get("device_link_protocol") or fam.get("device_link_protocol")
    protocol = sanitize_device_link_protocol(raw_proto) if isinstance(raw_proto, dict) else None
    caps = _detect_xiao_capabilities(
        attachments,
        bid,
        project_name=proj_name,
        device_link_protocol=protocol,
    )
    usb_ids = profile.get("usb_ids") or {}
    vid_pid = f"{usb_ids.get('vid', '0x2886')}:{usb_ids.get('pid', '0x0062')}"

    lines: List[str] = [
        f"# Wiring & Cold-Test Bring-Up Sheet — {proj_name}",
        "",
        f"- **Controller Board:** {board_name} (`{bid}`)",
        f"- **MCU / Logic Level:** {profile.get('mcu', '3.3V MCU')} (`{profile.get('logic_v', 3.3)}V` logic)",
        f"- **USB VID:PID:** `{vid_pid}` (Serial Monitor / WebSerial `115200` baud)",
    ]
    if bid in {"xiao_esp32s3", "xiao_esp32s3_sense"}:
        lines.append("- **Mechanical Clearance:** Pre-soldered `X004IJNBVP` header height is `11.8 mm` -> enclosure internal cavity MUST be `>= 15.0 mm`.")

    # Critical Safety Callouts
    safety_notes: List[str] = []
    if caps["has_cr2032"]:
        safety_notes.append(
            "> **CRITICAL SAFETY WARNING (`qteatak_2xcr2032_switch_holder` — 6V Series -> 3.0V Parallel Rewiring + UL 4200A):**\n"
            "> Stock QTEATAK 2xCR2032 holders wire both cells in **6.0V series**, which will **instantly destroy** a 3.3V XIAO nRF52840 / MG24!\n"
            "> 1. **Rewire the holder to 3.0V parallel** (tie both `+` tabs together and both `-` tabs together, or insert a dedicated 3.3V low-Iq LDO).\n"
            "> 2. **Verify `<= 3.25V` DC open-circuit on a multimeter** BEFORE connecting to the XIAO `3V3`/`BAT+` rail.\n"
            "> 3. **UL 4200A / Reese's Law Compliance:** Secure the coin-cell enclosure cover with a captive **M2 brass heat-set insert + M2 machine screw** (tool required to open)."
        )
    if caps["has_i2s_amp"]:
        safety_notes.append(
            "> **POWER RAIL RULE (NS4168 / MAX98357A Class-D Audio Amp -> `VBAT`, NEVER `3V3`):**\n"
            "> Wire amplifier `VCC` directly to **`VBAT`** (3.7V Li-Po `BAT+` or 5V `VBUS`), **NOT** the XIAO `3V3` LDO pin! Loud 3W audio transients pull 400-600mA peaks and will brown out the MCU if fed from `3V3`."
        )
    if caps["has_fsr"]:
        safety_notes.append(
            "> **ADC1 PIN RULE (FSR408 Handle Strip):**\n"
            "> Keep the FSR408 + 10kΩ pull-down voltage divider strictly on **`D0` (ESP32-S3 ADC1)** — ADC2 pins fail while BLE radio is active."
        )
    if caps["has_dfplayer_pro"] or caps["has_dfplayer_mini"]:
        safety_notes.append(
            "> **UART PROTECTION RULE (DFPlayer Pro / Mini):**\n"
            "> Place a **1 kΩ series resistor** between XIAO `D6 (TX)` and DFPlayer `RX` to suppress audio ground-loop whine and protect 3.3V/5V UART pins."
        )

    if safety_notes:
        lines.extend(["", "## Critical Hardware Safety Warnings", ""])
        for note in safety_notes:
            lines.append(note)
            lines.append("")

    # Pin-by-Pin Wiring Table
    lines.extend(
        [
            "## Pin-by-Pin Wiring Table",
            "",
            "| # | Module / Accessory | Module Pin | XIAO / Board Pin | Rail / Bus Notes |",
            "|---|---|---|---|---|",
        ]
    )

    row_idx = 1
    if attachments:
        for att in attachments:
            acc_id = str(att.get("accessory_id") or "")
            spec = ACCESSORY_BY_ID.get(acc_id) or {}
            label = str(att.get("label") or spec.get("name") or acc_id)
            sig_pin = str(att.get("pin") or spec.get("default_pin") or "D0").upper()
            sec_pin = str(att.get("secondary_pin") or spec.get("secondary_pin") or "").upper()
            aid_l = f"{acc_id} {label}".lower()

            if "ns4168" in aid_l or "max98357" in aid_l or "i2s" in str(spec.get("protocol") or "").lower():
                for m_pin, b_pin, note in [
                    ("VCC / VIN", "VBAT (BAT+ / 5V)", "Power directly from VBAT/5V — NEVER 3V3 LDO"),
                    ("GND", "GND", "Common ground (keep lead short)"),
                    ("BCLK", sig_pin or "D1", "I2S Bit Clock"),
                    ("LRCK / WS", sec_pin or "D2", "I2S Word Select"),
                    ("DIN / SDATA", "D3", "I2S Serial Audio Data"),
                ]:
                    lines.append(f"| {row_idx} | {label} | `{m_pin}` | `{b_pin}` | {note} |")
                    row_idx += 1
            elif "dfplayer_pro" in aid_l or "dfplayer pro" in aid_l:
                for m_pin, b_pin, note in [
                    ("VIN", "5V / VBAT (or 3.3V)", "3.3V-5.0V supply; 128MB USB-C onboard flash"),
                    ("GND", "GND", "Common ground"),
                    ("RX", f"{sig_pin or 'D6'} (via 1kΩ)", "UART TX -> 1kΩ series resistor -> DFPlayer RX (115200 baud)"),
                    ("TX", sec_pin or "D7", "DFPlayer TX -> XIAO RX"),
                    ("SPK+ / SPK-", "Speaker +/-", "Direct 3W/0.5W speaker terminals"),
                ]:
                    lines.append(f"| {row_idx} | {label} | `{m_pin}` | `{b_pin}` | {note} |")
                    row_idx += 1
            elif "lsm6ds3" in aid_l:
                for m_pin, b_pin, note in [
                    ("VCC", "3V3", "3.3V regulated rail"),
                    ("GND", "GND", "Common ground"),
                    ("SDA", sig_pin or "D4", "Hardware I2C SDA (addr `0x6A`, SA0/SDO=GND)"),
                    ("SCL", sec_pin or "D5", "Hardware I2C SCL"),
                ]:
                    lines.append(f"| {row_idx} | {label} | `{m_pin}` | `{b_pin}` | {note} |")
                    row_idx += 1
            elif "fsr408" in aid_l or "fsr_408" in aid_l:
                for m_pin, b_pin, note in [
                    ("Lead 1", "3V3", "3.3V excitation rail"),
                    ("Lead 2 (Sense Node)", sig_pin or "D0", "ADC1 input (junction with 10kΩ pull-down to GND)"),
                ]:
                    lines.append(f"| {row_idx} | {label} | `{m_pin}` | `{b_pin}` | {note} |")
                    row_idx += 1
            elif "resistor_10k" in aid_l:
                lines.append(f"| {row_idx} | {label} | `10kΩ Leg 1 -> D0, Leg 2 -> GND` | `D0 / GND` | Pull-down resistor for FSR408 voltage divider |")
                row_idx += 1
            elif "cr2032" in aid_l:
                for m_pin, b_pin, note in [
                    ("POS (+) — REWIRED 3.0V PARALLEL", "3V3 / BAT+", "CRITICAL: Verify 3.0V parallel (NOT 6V series!) before connecting"),
                    ("NEG (-)", "GND", "Common ground; enclose under UL 4200A M2 captive screw"),
                ]:
                    lines.append(f"| {row_idx} | {label} | `{m_pin}` | `{b_pin}` | {note} |")
                    row_idx += 1
            else:
                erc = validate_project_wiring([att], board_id=bid)
                steps = erc.get("wiring_steps") or []
                if steps:
                    for st in steps:
                        lines.append(
                            f"| {row_idx} | {label} | `{st['from_pin']}` | `{st['to_pin']}` | {spec.get('protocol', 'GPIO')} |"
                        )
                        row_idx += 1
                else:
                    lines.append(f"| {row_idx} | {label} | `SIG` | `{sig_pin}` | {spec.get('protocol', 'GPIO')} |")
                    row_idx += 1
    else:
        lines.append("| 1 | Onboard Peripherals | `USB-C` | `VBUS / GND` | No external accessories attached |")

    # Cold-Test Multimeter Checklist
    lines.extend(
        [
            "",
            "## Cold-Test Multimeter Bring-Up Checklist",
            "",
            "Perform every check in order **before** powering the XIAO board:",
            "",
            "1. **Power OFF — Continuity / Short Check (Multimeter Continuity / Ω mode):**",
            "   - Probe `3V3` <-> `GND`: must read **open / > 10 kΩ** (NO continuity beep).",
            "   - Probe `VBAT / 5V` <-> `GND`: must read **open / > 10 kΩ** (NO continuity beep).",
            "   - Probe `D4 (SDA)` <-> `D5 (SCL)`: verify no solder bridge between adjacent header pins.",
            "2. **Power Source Open-Circuit Voltage Check (Multimeter DC Volts mode, MCU disconnected):**",
        ]
    )
    if caps["has_cr2032"]:
        lines.append("   - Measure QTEATAK 2xCR2032 holder leads with switch ON: MUST read **`2.90V – 3.25V` (3.0V parallel)**. If it reads `~6.0V`, STOP and rewire from series to parallel immediately!")
    else:
        lines.append("   - Measure battery / USB-C supply rail: `3.60V – 4.20V` (1S Li-Po) or `4.85V – 5.15V` (USB-C VBUS).")
    if caps["has_i2s_amp"]:
        lines.append("   - Confirm NS4168 / MAX98357A `VCC` has continuity to `VBAT`/`5V` and **zero continuity** to `3V3`.")
    if caps["has_fsr"]:
        lines.append("   - Measure `D0` to `GND` resistance with FSR untouched: should read **`~10.0 kΩ`** (10kΩ pull-down verified); pressing FSR smoothly drops resistance.")
    lines.extend(
        [
            "3. **Power ON — Live Rail & WebSerial Bring-Up (`115200` baud):**",
            "   - Connect USB-C, flash via `pio run -t upload`, and open Serial Monitor / WebSerial at `115200` baud.",
            f"   - Confirm boot JSON banner: `{{\"event\":\"boot\",\"board\":\"{bid}\",...}}`.",
            "   - Verify `3V3` pin sits at `3.25V – 3.35V` under load with zero brownout resets.",
        ]
    )

    if protocol:
        tr = protocol.get("trigger_rules") or {}
        ps = protocol.get("payload_schema") or {}
        lines.extend(
            [
                "",
                "## Multi-Device Link Protocol Summary",
                "",
                f"- **Protocol:** {protocol.get('protocol_name')} (`{protocol.get('transport')}`)",
                f"- **RSSI Hysteresis:** Trigger `>= {tr.get('trigger_rssi_dbm', -68)} dBm` / Rearm `<= {tr.get('rearm_rssi_dbm', -82)} dBm` / Cooldown `{tr.get('cooldown_s', 30)}s`",
                f"- **Payload Frame:** AD Type `{ps.get('ad_type', '0xFF')}`, Manufacturer ID `{ps.get('manufacturer_id', '0xFFFF')}`, `{ps.get('byte_length', 10)}` bytes (`{ps.get('crc_mode', 'crc8')}`)",
            ]
        )
        roles = protocol.get("roles") or []
        if roles:
            lines.append("- **Roles:** " + ", ".join(f"`{r.get('unit_id')}` ({r.get('role')}, `{r.get('board_id')}`)" for r in roles))

    return "\n".join(lines) + "\n"


def build_xiao_platformio_zip(
    project: Dict[str, Any],
    *,
    regenerate_firmware: bool = False,
) -> Tuple[bytes, str]:
    """Build a compile-ready PlatformIO + Arduino firmware archive with ``WIRING_AND_BRINGUP.md``.

    Dynamically populates ``platformio.ini`` ``lib_deps``, generates hardware-accurate
    ``src/main.cpp`` (when missing/stub or ``regenerate_firmware=True``), and bundles
    ``WIRING_AND_BRINGUP.md`` + ``FLASH_INSTRUCTIONS.md``.

    Args:
        project: Hardware project dict (``board_id``, ``name``, ``attachments``,
            optional ``sim_rules``, ``device_link_protocol``, ``code``).
        regenerate_firmware: Force fresh hardware-accurate C++ codegen from attachments.

    Returns:
        Tuple of ``(zip_bytes, archive_filename)``.
    """
    bid = str(project.get("board_id") or "xiao_mg24_sense")
    profile = BOARD_PROFILES.get(bid) or BOARD_PROFILES["xiao_mg24_sense"]
    board_name = str(profile.get("name") or "Seeed Studio XIAO")
    raw_name = str(project.get("name") or f"{bid}_prototype")
    slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in raw_name)[:40].strip("_") or f"{bid}_prototype"
    attachments = list(project.get("attachments") or [])
    sim_rules = list(project.get("sim_rules") or [])
    fam = project.get("product_family") if isinstance(project.get("product_family"), dict) else {}
    raw_proto = project.get("device_link_protocol") or fam.get("device_link_protocol")
    protocol = sanitize_device_link_protocol(raw_proto) if isinstance(raw_proto, dict) else None

    existing_code = str(project.get("code") or "").strip()
    if regenerate_firmware or not existing_code or ("#include" not in existing_code and attachments):
        code = generate_prototype_code(
            attachments,
            project_name=raw_name,
            board_id=bid,
            sim_rules=sim_rules,
            device_link_protocol=protocol,
        )
    else:
        code = str(project.get("code"))

    lib_deps = _build_platformio_lib_deps(
        bid,
        attachments,
        project_name=raw_name,
        device_link_protocol=protocol,
    )
    lib_deps_block = ""
    if lib_deps:
        lib_deps_block = "lib_deps =\n" + "".join(f"  {dep}\n" for dep in lib_deps)

    if bid in {"xiao_esp32s3", "xiao_esp32s3_sense"}:
        platformio_ini = (
            f"; Eigenia TwinScan Studio — PlatformIO Config for {board_name}\n"
            "[env:seeed_xiao_esp32s3]\n"
            "platform = espressif32@6.9.0\n"
            "board = seeed_xiao_esp32s3\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
            "build_flags =\n"
            "  -DARDUINO_USB_CDC_ON_BOOT=1\n"
            f"{lib_deps_block}"
        )
        usb_note = "`0x303A:0x1001` (`/dev/cu.usbmodem*` on macOS)"
    elif bid == "esp32_cam_ov2640":
        platformio_ini = (
            "; Eigenia TwinScan Studio — PlatformIO Config for ESP32-CAM (OV2640)\n"
            "[env:esp32cam]\n"
            "platform = espressif32@6.9.0\n"
            "board = esp32cam\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
            f"{lib_deps_block}"
        )
        usb_note = "`0x1A86:0x7523` (USB-TTL UART @ 115200)"
    elif bid == "xiao_nrf52840":
        platformio_ini = (
            f"; Eigenia TwinScan Studio — PlatformIO Config for {board_name}\n"
            "[env:xiaoblesense]\n"
            "platform = https://github.com/maxgerhardt/platform-nordicnrf52.git\n"
            "board = xiaoblesense\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
            f"{lib_deps_block}"
        )
        usb_note = "`0x2886:0x8044` (`/dev/cu.usbmodem*` on macOS)"
    else:
        platformio_ini = (
            f"; Eigenia TwinScan Studio — PlatformIO Config for {board_name}\n"
            "[env:seeed_xiao_mg24_sense]\n"
            "platform = https://github.com/Seeed-Studio/platform-siliconlabs.git\n"
            "board = seeed_xiao_mg24_sense\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
            f"{lib_deps_block}"
        )
        usb_note = "`0x2886:0x0062` (`/dev/cu.usbmodem*` on macOS)"

    wiring_md = build_wiring_and_bringup_md(project)
    instructions = (
        f"# Flashing {raw_name} to {board_name}\n\n"
        f"- **USB VID/PID:** {usb_note}\n"
        "- **Step 0 (Cold Test):** Complete every multimeter check in `WIRING_AND_BRINGUP.md` BEFORE connecting power.\n"
        f"- **Option 1 (PlatformIO CLI — Recommended):** Run `pio run -t upload && pio device monitor -b 115200` in this extracted folder.\n"
        f"- **Option 2 (Arduino IDE):** Open `{slug}/{slug}.ino`, install the libraries listed in `platformio.ini`, select **{board_name}**, pick the USB serial port, and click Upload.\n"
        "- **Option 3 (TwinScan WebSerial / Field-Test Capture):** Connect at `115200` baud and submit captured JSON telemetry lines to Field-Test Studio.\n"
    )

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("platformio.ini", platformio_ini)
        zf.writestr("src/main.cpp", code)
        zf.writestr(f"{slug}/{slug}.ino", code)
        zf.writestr("WIRING_AND_BRINGUP.md", wiring_md)
        zf.writestr("FLASH_INSTRUCTIONS.md", instructions)
    return zbuf.getvalue(), f"{slug}_{bid}_firmware.zip"
