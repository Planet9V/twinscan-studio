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
from typing import Any, Dict, Optional, Tuple

from src.microbit.catalog import BOARD_PROFILES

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


def build_xiao_platformio_zip(project: Dict[str, Any]) -> Tuple[bytes, str]:
    """Build a ready-to-flash Arduino IDE + PlatformIO firmware archive for Seeed XIAO boards."""
    bid = str(project.get("board_id") or "xiao_mg24_sense")
    profile = BOARD_PROFILES.get(bid) or BOARD_PROFILES["xiao_mg24_sense"]
    board_name = str(profile.get("name") or "Seeed Studio XIAO")
    raw_name = str(project.get("name") or f"{bid}_prototype")
    slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in raw_name)[:40].strip("_") or f"{bid}_prototype"
    code = str(project.get("code") or f"// {board_name} Firmware\n")

    if bid in {"xiao_esp32s3", "xiao_esp32s3_sense"}:
        platformio_ini = (
            f"; Eigenia TwinScan Studio — PlatformIO Config for {board_name}\n"
            "[env:seeed_xiao_esp32s3]\n"
            "platform = espressif32\n"
            "board = seeed_xiao_esp32s3\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
        )
        usb_note = "`0x303A:0x1001` (`/dev/cu.usbmodem*` on macOS)"
    elif bid == "esp32_cam_ov2640":
        platformio_ini = (
            "; Eigenia TwinScan Studio — PlatformIO Config for ESP32-CAM (OV2640)\n"
            "[env:esp32cam]\n"
            "platform = espressif32\n"
            "board = esp32cam\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
        )
        usb_note = "`0x1A86:0x7523` (USB-TTL UART @ 115200)"
    elif bid == "xiao_nrf52840":
        platformio_ini = (
            "; Eigenia TwinScan Studio — PlatformIO Config for Seeed Studio XIAO nRF52840\n"
            "[env:xiaoble]\n"
            "platform = nordicnrf52\n"
            "board = xiaoblesense\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
        )
        usb_note = "`0x2886:0x8044` (`/dev/cu.usbmodem*` on macOS)"
    else:
        platformio_ini = (
            "; Eigenia TwinScan Studio — PlatformIO Config for Seeed Studio XIAO MG24 Sense\n"
            "[env:seeed_xiao_mg24_sense]\n"
            "platform = https://github.com/Seeed-Studio/platform-siliconlabs.git\n"
            "board = seeed_xiao_mg24_sense\n"
            "framework = arduino\n"
            "monitor_speed = 115200\n"
        )
        usb_note = "`0x2886:0x0062` (`/dev/cu.usbmodem*` on macOS)"

    instructions = (
        f"# Flashing {raw_name} to {board_name}\n\n"
        f"- **USB VID/PID:** {usb_note}\n"
        "- **Option 1 (Arduino IDE):** Open `{slug}/{slug}.ino`, select **{board_name}**, pick the USB serial port, and click Upload.\n"
        "- **Option 2 (PlatformIO CLI):** Run `pio run -t upload` in this extracted folder.\n"
        "- **Option 3 (TwinScan macOS Live Bridge):** Run `.venv/bin/python -m src.bridge.mac_xiao_bridge` to stream USB serial & IMU telemetry into `/microbit`.\n"
    ).format(slug=slug, board_name=board_name)

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("platformio.ini", platformio_ini)
        zf.writestr("src/main.cpp", code)
        zf.writestr(f"{slug}/{slug}.ino", code)
        zf.writestr("FLASH_INSTRUCTIONS.md", instructions)
    return zbuf.getvalue(), f"{slug}_{bid}_firmware.zip"
