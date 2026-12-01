"""macOS host USB bridge for Seeed Studio XIAO MG24 Sense (VID 0x2886 / PID 0x0062).

Docker Desktop on macOS cannot pass ``/dev/cu.usbmodem*`` directly into Linux
containers. Run this lightweight host bridge on macOS to auto-detect attached
XIAO MG24 Sense boards, stream live 115200-baud telemetry into TwinScan Studio,
and optionally flash ``.ino`` sketches with ``arduino-cli``.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

XIAO_MG24_VID = 0x2886
XIAO_MG24_PID = 0x0062


def find_xiao_mg24_port() -> Optional[Dict[str, Any]]:
    """Auto-detect a connected Seeed Studio XIAO MG24 Sense USB serial port."""
    try:
        from serial.tools import list_ports  # type: ignore
    except Exception as exc:
        sys.stderr.write(f"[mac_xiao_bridge] pyserial unavailable: {exc}\n")
        return None

    for port in list_ports.comports():
        vid = getattr(port, "vid", None)
        pid = getattr(port, "pid", None)
        desc = f"{getattr(port, 'description', '')} {getattr(port, 'manufacturer', '')}".lower()
        if (vid == XIAO_MG24_VID and pid == XIAO_MG24_PID) or ("xiao" in desc and "mg24" in desc):
            return {
                "device": str(port.device),
                "serial_number": str(getattr(port, "serial_number", "") or ""),
                "description": str(getattr(port, "description", "") or "Seeed XIAO MG24 Sense"),
                "vid": f"0x{vid:04x}" if isinstance(vid, int) else "0x2886",
                "pid": f"0x{pid:04x}" if isinstance(pid, int) else "0x0062",
            }
    return None


def post_heartbeat(api_url: str, payload: Dict[str, Any]) -> bool:
    """Send live USB bridge telemetry/status to TwinScan backend."""
    url = api_url.rstrip("/") + "/api/microbit/hardware/xiao-heartbeat"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                return resp.status == 200
        except Exception as exc:
            sys.stderr.write(f"[mac_xiao_bridge] heartbeat retry {attempt + 1}/3: {exc}\n")
            time.sleep(0.3)
    return False


def flash_ino_with_arduino_cli(port: str, sketch_path: str) -> int:
    """Compile and upload an Arduino ``.ino`` sketch using local ``arduino-cli`` if installed."""
    fqbn = "SiliconLabs:silabs:xiao_mg24"
    cmd = ["arduino-cli", "compile", "--upload", "-p", port, "--fqbn", fqbn, sketch_path]
    proc = subprocess.run(cmd, check=False)
    return int(proc.returncode)


def run_bridge(api_url: str = "http://localhost:8000", baud: int = 115200, port_override: Optional[str] = None) -> None:
    """Stream live XIAO MG24 Sense USB serial lines to TwinScan until interrupted."""
    import serial  # type: ignore

    detected = {"device": port_override, "serial_number": ""} if port_override else find_xiao_mg24_port()
    if not detected or not detected.get("device"):
        raise RuntimeError("No Seeed Studio XIAO MG24 Sense found on USB (check cable & /dev/cu.usbmodem*).")

    dev = str(detected["device"])
    ser_num = str(detected.get("serial_number") or "")
    print(f"[mac_xiao_bridge] Connected to XIAO MG24 Sense at {dev} -> {api_url}")
    post_heartbeat(api_url, {"connected": True, "port": dev, "serial_number": ser_num, "line": "Bridge attached"})

    with serial.Serial(dev, baudrate=baud, timeout=0.5) as ser:
        while True:
            raw = ser.readline().decode("utf-8", errors="replace").strip()
            if not raw:
                post_heartbeat(api_url, {"connected": True, "port": dev, "serial_number": ser_num})
                continue
            telemetry: Dict[str, Any] = {}
            if raw.startswith("{") and raw.endswith("}"):
                try:
                    telemetry = json.loads(raw)
                except Exception:
                    telemetry = {}
            post_heartbeat(
                api_url,
                {
                    "connected": True,
                    "port": dev,
                    "serial_number": ser_num,
                    "line": raw[:240],
                    "telemetry": telemetry,
                },
            )


def main() -> None:
    """CLI entrypoint for macOS XIAO MG24 USB Bridge."""
    parser = argparse.ArgumentParser(description="TwinScan macOS USB bridge for Seeed XIAO MG24 Sense")
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--port", default=None)
    parser.add_argument("--flash", default=None, help="Optional path to .ino sketch to flash via arduino-cli")
    args = parser.parse_args()

    if args.flash:
        info = {"device": args.port} if args.port else find_xiao_mg24_port()
        if not info or not info.get("device"):
            raise SystemExit("No XIAO MG24 Sense USB port detected for --flash")
        sys.exit(flash_ino_with_arduino_cli(str(info["device"]), args.flash))

    run_bridge(api_url=args.api_url, baud=args.baud, port_override=args.port)


if __name__ == "__main__":
    main()
