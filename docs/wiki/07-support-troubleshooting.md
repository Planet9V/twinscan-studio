---
title: "Support & Troubleshooting Runbook"
description: "Field-verified troubleshooting runbook for TwinScan Studio v2.5.0 and Hiwonder PuppyPi Pro covering Docker Desktop overlayfs recovery, clean .next rebuilds, Chrome remote debugging, LD19/ROS 2/WonderEcho hardware fixes, OpenRouter fallback, MCAP import/export, PCB DRC warnings, and CAD Auto-Clear."
category: "Support"
audience: "Operators & Support Engineers"
---

# Support & Troubleshooting Runbook (v2.5.0)

Every hardware, Docker, telemetry, and CAD/EDA failure mode in this runbook was reproduced, root-caused, and verified against **TwinScan Studio v2.5.0** and our live **Hiwonder PuppyPi Pro** (`Raspberry Pi 5 Model B Rev 1.1`, `192.168.1.119`).

## Rapid Triage Decision Tree

```mermaid
flowchart TB
  Start["Incident Reported in TwinScan v2.5.0"] --> Domain{"Where is the failure?"}

  Domain -->|"Docker / UI Build / Browser"| D1{"Docker overlayfs read-only<br>or wedged com.docker.backend?"}
  D1 -->|Yes| DF1["Quit Docker Desktop, killall com.docker.backend,<br>docker builder prune -f, restart"]
  D1 -->|No| DF2["Corrupted .next/*.json or blank UI:<br>docker compose build --no-cache frontend"]

  Domain -->|"PuppyPi Hardware / ROS 2"| H1{"LD19 spins but<br>/dev/ldlidar missing?"}
  H1 -->|Yes| HF1["Swap charge-only USB cable<br>for 4-wire data cable (D+/D-)"]
  H1 -->|No| H2{"/scan dropping or<br>ldlidar timeout spam?"}
  H2 -->|Yes| HF2["Deduplicate ldlidar_stl_ros2<br>via awk (avoid 15-char pkill -x)"]
  H2 -->|No| H3{"WonderEcho USB audio<br>flaps or drops?"}
  H3 -->|Yes| HF3["Move WonderEcho to black<br>USB 2.0 Port 1-2"]
  H3 -->|No| HF4["Check /dev/video0 0666, ROS 2 ubuntu user,<br>2S LiPo (>=7.1V) & MicroSD (<85%)"]

  Domain -->|"Telemetry / CAD / PCB / AI"| S1{"MCAP, PCB DRC, CAD collision,<br>or OpenRouter fallback?"}
  S1 -->|"MCAP invalid"| SF1["Verify 8-byte MCAP0 magic & >=36B<br>in src/telemetry/mcap_writer.py"]
  S1 -->|"PCB DRC WARN"| SF2["Inspect unrouted_nets & edge clearance<br>in generate_carrier_pcb_layout()"]
  S1 -->|"CAD overlap"| SF3["Run 1-Click Auto-Clear<br>auto_clear_cad_collisions()"]

  style Start fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Domain fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style D1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style DF1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style DF2 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style H1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style HF1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style H2 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style HF2 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style H3 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style HF3 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style HF4 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style S1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style SF1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style SF2 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style SF3 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  linkStyle default stroke:#8b949e
```

## 1. Workstation Docker Desktop, Next.js & Browser Fixes (v2.5.0)

| # | Symptom | Verified Root Cause | Permanent Fix | Source / Command |
| --- | --- | --- | --- | --- |
| **D1** | `docker compose build` hangs indefinitely or fails with `read-only file system` on `overlayfs` | Docker Desktop VM `com.docker.backend` wedged or virtual disk / BuildKit cache exhausted | Quit Docker Desktop, run `killall com.docker.backend` (macOS) / restart WSL (`wsl --shutdown`), reopen Docker Desktop, then run `docker builder prune -f` | `docker-compose.yml:1` |
| **D2** | Frontend fails during `npm run build` or runtime with `SyntaxError` / `ENOENT` on `.next/*.json` (`routes-manifest.json`, `build-manifest.json`) | Interrupted build or stale cached Docker layer inside `Dockerfile.frontend` | Delete any host `frontend/.next` directory if developing locally and run a clean no-cache rebuild: `docker compose build --no-cache frontend && docker compose up -d frontend` | `Dockerfile.frontend:6` |
| **D3** | Need to inspect WebGL (`DigitalTwin3D` / `BabylonTwinCanvas`), WebRTC (`/overwatch`), or mobile LAN browser errors | Remote devices or headless Chrome sessions lack an attached DevTools console | Open `chrome://inspect/#remote-debugging` in desktop Chrome (USB/ADB or port-forwarded target) to attach live Console, Network, and WebGL inspectors without modifying app code | `frontend/src/components/layout/EigeniaShell.tsx:100` |
| **D4** | OpenRouter VLM / embedding calls return offline placeholders or curated fallback models | `OPENROUTER_API_KEY` is unset, placeholder (`your_openrouter_api_key_here`), or rate-limited | Open `/config?tab=ai` to save a valid key in PG18. Meanwhile, Stage-1 OpenCV CLAHE + `zxing-cpp` barcode decoding (`offline-stage1`), `deterministic_fallback_embedding()`, and `build_curated_fallback_catalog()` keep local AI working offline | `src/vision/openrouter_client.py:293`, `src/vision/openrouter_catalog.py:641` |

## 2. Hiwonder PuppyPi Pro Hardware & ROS 2 Fixes

| # | Symptom | Verified Root Cause | Permanent Fix | Source Citation |
| --- | --- | --- | --- | --- |
| **H1** | LD19 LiDAR spins physically, yet `/dev/ldlidar` is absent & `lsusb` shows no CP2102/CH340 | LD19 motor only needs `5 V + GND`; a **charge-only 2-wire USB cable** (missing `D+/D-`) spins the rotor with zero USB enumeration | Swap to a verified **4-wire data USB cable**. Pi 5 USB power is a shared `1600 mA` rail; check `ld19_verdict` in hardware diagnostics | `src/robot/pi5_diagnostics.py:637` |
| **H2** | `/scan` stutters or `/tmp/ldlidar_ros2.log` spams `get ldlidar data is time out` | Linux `/proc/<pid>/comm` truncates at **15 chars**, so `pkill -x ldlidar_stl_ros2_node` (21 chars) silently fails, spawning 2–4 competing processes | Kill via `ps -eo pid,args \| awk '/ldlidar_stl_ros2/ && !/awk/ {print $1}'` and launch the direct C++ binary once (`ps_count == 1`) | `src/robot/ssh_manager.py:2431` |
| **H3** | WonderEcho Pro audio/mic disconnects repeatedly (`usb 3-1: error -19`) | Plugged into Pi 5 blue USB 3.0 Port `3-1` with intermittent link resets | Move WonderEcho Pro to **black USB 2.0 Port `1-2`** (`0` flaps verified); `parse_usb_audio_card_index()` resolves Card 2/3 dynamically | `src/robot/voice_manager.py:781` |
| **H4** | `usb_cam` fails to open camera or `ros_robot_controller` throws `No module named 'serial'` | `/dev/video0` lacks `0666` permissions, or container nodes launched as `root` instead of `ubuntu` (`pyserial` is in `/home/ubuntu/.local`) | Run `sudo chmod 666 /dev/video0 /dev/video1 /dev/rrc` and launch all ROS 2 nodes via `sudo docker exec -d -u ubuntu puppypi_ros2 ...` | `src/robot/ssh_manager.py:536` |
| **H5** | Patrol / Explorer halts with `stopped_lidar_lost` during brief Wi-Fi hiccup | Secondary ROSBridge socket paused `>1.5 s` while primary `/scan` was still alive | `RobotPatrolManager` subscribes cleanly over ROSBridge (`_run_scan_subscriber()`), holds `paused_lidar_wait` (`0 m/s`) during transient drops, and resumes cleanly | `src/robot/patrol_engine.py:329` |
| **H6** | Explorer unexpectedly enters `returning_home` mid-room | `compute_battery_pct_2s()` dropped to `<=25%` (`~7.10 V` on 2S LiPo `6.4–8.4 V`) under walking load | Normal safety RTH! Let PuppyPi dock at AprilTag `#0`, power off, and balance-charge the 2S LiPo to `8.4 V` | `src/robot/explorer_engine.py:40`, `src/robot/explorer_engine.py:303` |
| **H7** | MicroSD usage warning (`>=85%`) in `/catalog` | Accumulated rotated ROS logs in `/home/ubuntu/.ros/log` and `/tmp/*lidar*.log` | Click **Clean Stale Logs** on `/catalog` (`clean_robot_stale_logs()`), pruning only `>24 h` (`86400 s`) stale logs | `src/robot/ssh_manager.py:2556` |
| **H8** | `apriltag` AI Vision mode threw `IndexError` on OpenCV 5.1 | OpenCV `5.1.0` returns 1D `(N,)` `ids` instead of 2D `(N, 1)` | Fixed in `detect_apriltags()` using `int(np.asarray(tag_id_arr).ravel()[0])` | `src/vision/robot_ai_vision.py:674` |

## 3. Telemetry MCAP, Carrier PCB DRC & CAD Auto-Clear Checks

| Subsystem | Symptom / Alert | Diagnostic Check & Fix | Source |
| --- | --- | --- | --- |
| **MCAP Import / Export (`/playback`)** | `POST /api/telemetry/recordings/import` returns HTTP `400` or empty frames | Confirm uploaded file is non-empty, starts and ends with the 8-byte `MCAP_MAGIC` (`\x89MCAP0\r\n`, `>= 36` bytes total), or is valid UTF-8 `.jsonl` / `.jsonl.gz`. Test round-trip via `POST /api/telemetry/recordings/sample` and `GET /api/telemetry/recordings/{id}/export.mcap` | `src/telemetry/recorder.py:307`, `src/telemetry/mcap_writer.py:199`, `src/api/routes_telemetry.py:68` |
| **Carrier PCB DRC (`/microbit`)** | `drc.status` reports `WARN` (`unrouted_nets`) or `FAIL` (`edge_clearance_mm`, `min_trace_width_mm`, `min_drill_mm`) | Inspect `generate_carrier_pcb_layout()` rules (`min_trace_width_mm >= 0.15`, `min_drill_mm >= 0.30`, `edge_clearance_mm >= 0.50`, `unrouted_nets == 0`). Enlarge enclosure envelope (`_board_dims_mm()`) or wire missing host bus pins before exporting `export_gerbers_zip()` / `export_kicad_pcb()` | `src/microbit/pcb_exporter.py:276`, `src/microbit/pcb_exporter.py:443` |
| **CAD Collisions (`/microbit`)** | `check_cad_collisions()` flags `overlap_volume_mm3 > 0` between parts and shell walls | Click **1-Click Auto-Clear** in the CAD Studio (`auto_clear_cad_collisions()`), which carves CSG `cut` clearance pockets sized by the material's `clearance_mm + 0.25 mm` (minimum `0.4 mm`) | `src/microbit/cad_kernel.py:1132`, `frontend/src/components/microbit/CadStudioPanel.tsx:408` |

## 4. Recovery Sequence: Live ROS 2 `/scan` After Wi-Fi Drop

```mermaid
sequenceDiagram
  autonumber
  participant Op as "Operator / Support"
  participant Pi as "PuppyPi Pro (192.168.1.119)"
  participant API as "TwinScan Backend (:8000)"
  participant UI as "UI (/twin and /patrol)"

  Op->>Pi: Check lsusb -t and ls -la /dev/ldlidar /dev/wonderecho
  Op->>API: POST /api/robots/{id}/patrol/start-lidar
  API->>Pi: Deduplicate via awk and launch 1 direct ldlidar_stl_ros2_node
  Pi-->>API: /scan live at 10 Hz (0 timeout errors in /tmp/ldlidar_ros2.log)
  API->>API: Auto-switch source_mode="robot_ros2" and reconnect ROSBridge :9090
  API-->>UI: Green LD19 LIVE badge and 5 sector distances restored
```

## 5. Essential Live Health & Diagnostic Commands

### On Your Workstation (Docker Stack)
```bash
# Check container health & backend /health JSON
docker ps --format "table {{.Names}}\t{{.Status}}"
curl -s http://localhost:8000/health | python3 -m json.tool

# Verify PolicyGate SHA-256 audit chain integrity
curl -s http://localhost:8000/api/policy/audit/verify | python3 -m json.tool

# Verify live LiDAR source mode, Hz, and cardinal clearances
curl -s http://localhost:8000/api/lidar/snapshot | python3 -c '
import sys, json; d = json.load(sys.stdin)
print({k: d.get(k) for k in ("source_mode","actual_hz","scan_count","point_count","robot_scan_connected","rotation_offset_deg","cardinal_m")})'

# Generate & export a sample MCAP session to verify Foxglove binary framing
SID=$(curl -s -X POST http://localhost:8000/api/telemetry/recordings/sample | python3 -c 'import sys,json; print(json.load(sys.stdin)["session"]["session_id"])')
curl -s -o /tmp/sample.mcap "http://localhost:8000/api/telemetry/recordings/${SID}/export.mcap" && ls -lh /tmp/sample.mcap
```

### Directly on PuppyPi Pro (`ssh pi@192.168.1.119`)
```bash
# 1. Verify USB tree, serial symlinks, and ALSA audio card
lsusb -t && ls -la /dev/ldlidar /dev/wonderecho /dev/video0 /dev/rrc && arecord -l

# 2. Verify PMIC voltages, temperature, and zero throttling
vcgencmd pmic_read_adc | grep -E "EXT5V_V|VDD_CORE" && vcgencmd get_throttled && vcgencmd measure_temp

# 3. Verify exactly 1 ldlidar process and measure /scan Hz
sudo docker exec -u ubuntu puppypi_ros2 bash -c '
  source /opt/ros/humble/setup.bash
  export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ROS_LOCALHOST_ONLY=0 ROS_DOMAIN_ID=0
  echo "ldlidar_count=$(ps -eo pid,args | awk "/ldlidar_stl_ros2/ && !/awk/ {c++} END {print c+0}")"
  ros2 node list
  timeout 4 ros2 topic hz /scan
'
```

## References

- Docker Compose stack and frontend build stages (`docker-compose.yml:1`, `Dockerfile.frontend:6`)
- Pi 5 PMIC, USB flap counter, and LD19 cable verdict (`src/robot/pi5_diagnostics.py:192`)
- Single-instance LD19 launcher (`awk` deduplication) and 24h stale log cleaner (`src/robot/ssh_manager.py:2431`, `src/robot/ssh_manager.py:2556`)
- Dynamic USB ALSA card auto-detector (`src/robot/voice_manager.py:781`)
- Patrol LiDAR subscriber and Explorer 2S LiPo RTH (`src/robot/patrol_engine.py:329`, `src/robot/explorer_engine.py:40`)
- OpenRouter offline Stage-1 and curated model catalog fallbacks (`src/vision/openrouter_client.py:293`, `src/vision/openrouter_catalog.py:641`)
- Foxglove MCAP v0 framing, import, and export (`src/telemetry/recorder.py:307`, `src/telemetry/mcap_writer.py:199`)
- Carrier PCB DRC checks and CSG CAD Auto-Clear (`src/microbit/pcb_exporter.py:276`, `src/microbit/cad_kernel.py:1132`)
