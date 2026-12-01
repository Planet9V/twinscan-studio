---
title: "Introduction & First-Time User Step-Through"
description: "Complete v2.6.0 first-time user introduction to TwinScan Studio: zero-cloud local stack, 5 activatable modules + 5 presets, 7 hardware basis profiles, and First 15 Minutes launch paths."
category: "Getting Started"
audience: "First-Time Users, Makers, Robotics Operators, STEM Labs"
---

# Introduction & First-Time User Step-Through

## Overview: What TwinScan Studio Does (and Why It Exists)

Most robotics and hardware workflows force you to juggle five disconnected tools: RViz for LiDAR, SSH terminals for ROS 2, a cloud SaaS for telemetry playback, KiCad for wiring, and Fusion 360 for enclosures—while paying per-seat fees or sending hardware IP to external clouds.

**TwinScan Studio v2.6.0** unifies both worlds in one self-hosted Docker Compose stack (`docker-compose.yml:1`, `src/app/factory.py:179`) running locally on your Mac, Linux, or Windows WSL2 workstation with **zero mandatory cloud accounts** and **zero RTX GPU requirement**:

- **Live Robotics & Telemetry:** Drive a physical **Hiwonder PuppyPi Pro** (or built-in simulator), record synchronized LiDAR/pose/event frames, and export Foxglove-compatible `.mcap` files (`src/api/routes_telemetry.py:102`, `src/telemetry/mcap_writer.py:67`).
- **Metric 3D Spatial Twins:** Reconstruct real rooms at `2.16 cm` RMSE (`5.0–6.9 Hz` live LD19 LiDAR + Depth Anything V2), run ROS 2 SLAM, or triangulate multi-camera Overwatch targets (`src/lidar/scene_reconstructor.py:1043`, `src/api/routes_overwatch.py:24`).
- **Zero-Hardware Electronics, CAD & 2-Layer PCB Fab (7 Hardware Bases):** Build and save independent projects around **Seeed Studio XIAO MG24 Sense** (Arduino C++ / PlatformIO / WebSerial), **BBC micro:bit v2.2**, **Raspberry Pi 5**, **Raspberry Pi 4 Model B**, **PuppyPi Pro + LD19 LiDAR**, **Raspberry Pi Zero 2 W**, or **Universal 40-Pin Linux Pi**—attaching Hiwonder or custom parts with real-time `PERMIT`/`WARN`/`DENY` electrical rules (`src/microbit/interface_rules.py:72`), watertight `manifold3d`/`build123d` Split-Lid `.STEP`/`.3MF` enclosures (`src/microbit/cad_kernel.py:1`), and JLCPCB-ready 2-layer RS-274X Gerbers + `.kicad_pcb` (`src/microbit/pcb_exporter.py:443`).
- **Policy-Gated AI Copilot:** Use 28 unified tools (`12` Hardware/CAD + `16` Robot MCP) guarded by `PolicyGate` risk tiers, `<untrusted_*>` prompt-injection delimiters, Just-In-Time (JIT) approval leases, and a SHA-256 hash-chained audit ledger (`src/ai/tool_registry.py:76`, `src/security/policy_gate.py:31`).

---

## How the 5 Activatable Modules + 5 Presets Work

Feature bloat slows down first-time users and wastes network calls. TwinScan v2.5.0 solves this with **5 Activatable Modules**, **22 Submodules**, and **5 One-Click Presets** defined in `src/api/routes_modules.py:15` and `frontend/src/config/studioModules.ts:45`:

- **Clean Navigation Menus:** Only active modules and submodules appear in the left sidebar (`frontend/src/components/layout/EigeniaShell.tsx:62`), while `core_system` (`Mission Control`, `Settings`, `Wiki`) stays pinned (`locked: true`) so you can never lock yourself out (`src/api/routes_modules.py:74`).
- **Lazy Loading & Polling Gate:** When you are designing hardware without a robot attached (`Hardware Maker` preset), `needsRobotPolling` evaluates to `false` (`frontend/src/context/StudioModuleContext.tsx:233`), which pauses background robot and LiDAR polling loops inside `StudioContext` (`frontend/src/context/StudioContext.tsx:379`)—eliminating idle connection warnings and browser overhead.
- **Persistent Preferences:** Switching a preset via `ModuleActivatorDrawer` (`frontend/src/components/layout/ModuleActivatorDrawer.tsx:12`) updates `localStorage` immediately and persists to PostgreSQL via `POST /api/studio/modules/preset` (`src/api/routes_modules.py:272`).

| Preset ID | Label | Active Modules | Best When You Want To... |
| --- | --- | --- | --- |
| `guided_starter` | **Guided Starter (Default)** | `hardware_cad`, `robot_ops` (Drive/Playback), `core_system` | Start cleanly with CAD, Carrier PCB Fab, and `.mcap` Telemetry Playback without 19 menus at once |
| `hardware_maker` | **Hardware Maker** | `hardware_cad`, `core_system` | Design schematics, `.STEP`/`.3MF` enclosures, and 2-layer PCBs with **zero robot polling overhead** |
| `robot_operator` | **Robot Operator** | `robot_ops`, `spatial_twin` (`/twin`, `/slam`), `core_system` | Drive PuppyPi, run VFH patrol/explore, scan 3D rooms, and record/replay `.mcap` missions |
| `spatial_scanner` | **Spatial Scanner** | `spatial_twin`, `robot_ops` (Playback), `core_system` | Capture 3D `.glb` room twins, run SLAM, use Room Twin Studio, and calibrate Overwatch cameras |
| `full_studio` | **Full Studio** | All `5` Modules (`22` Submodules, `19` Routes) | Unlock every Robot, Spatial, Hardware/CAD, PCB, Vision, Voice, and Knowledge Graph tool |

```mermaid
flowchart TB
  subgraph Presets["5 One-Click Studio Presets"]
    GS["Guided Starter (Default)"]
    HM["Hardware Maker"]
    RO["Robot Operator"]
    SS["Spatial Scanner"]
    FS["Full Studio (All 5)"]
  end

  subgraph Gate["StudioModuleProvider + Polling Gate"]
    CTX["applyPreset() -> POST /api/studio/modules/preset"]
    POLL{"needsRobotPolling?<br>(robot_ops OR spatial_twin)"}
  end

  subgraph Runtime["Browser & Backend Effect"]
    PAUSE["Zero Robot Polling<br>(Pure CAD / PCB / Flasher)"]
    LIVE["Live ROSBridge + LiDAR<br>+ Telemetry Recorder Active"]
  end

  GS --> CTX
  HM --> CTX
  RO --> CTX
  SS --> CTX
  FS --> CTX
  CTX --> POLL
  POLL -- "false (Hardware Maker)" --> PAUSE
  POLL -- "true (Ops / Spatial / Starter)" --> LIVE

  style Presets fill:#161b22,stroke:#30363d,color:#e6edf3
  style Gate fill:#161b22,stroke:#30363d,color:#e6edf3
  style Runtime fill:#161b22,stroke:#30363d,color:#e6edf3
  style GS fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style HM fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style RO fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style SS fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style FS fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style CTX fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style POLL fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style PAUSE fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style LIVE fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  linkStyle default stroke:#8b949e
```

---

## First 15 Minutes: Choose Your Launch Path

Launch the stack from the repo root with 3 commands (`docker-compose.yml:1`):

```bash
git clone <your-repo-url> && cd robot_lidar
cp .env.example .env
docker compose up -d --build
```

Open `http://localhost:3000` (Mission Control `/`). By default, TwinScan starts in **`Guided Starter`** (`frontend/src/context/StudioModuleContext.tsx:42`) and boots into **Simulator mode** if no physical robot is reachable on LAN (`src/app/factory.py:131`).

### Path A: Zero-Hardware Maker (Minutes 0–15)

*Goal: Go from a blank board to an ERC-verified circuit, Split-Lid `.STEP`/`.3MF` enclosure, 2-layer Gerber pack, and complete Maker Release `.ZIP`—with no physical hardware plugged in.*

1. **Switch to `Hardware Maker` (Minute 1):** Click **Studio Modules** in the header (`ModuleActivatorDrawer`) and choose **`Hardware Maker`** (`frontend/src/config/studioModules.ts:332`). Notice robot polling stops immediately.
2. **Open Hardware & CAD Lab at `/microbit` (Minute 2):** Pick a target board (`BBC micro:bit v2.2`, `Raspberry Pi 5`, or `PuppyPi Pro`) and add sensors from the catalog, or paste a sensor datasheet into **Datasheet-to-Part** (`POST /api/microbit/catalog/from-datasheet`, `src/api/routes_microbit.py:833`).
3. **Wire & Verify with Schematic ERC (Minutes 3–5):** Advance to Stage 2 (`2. Wire & Verify`, `frontend/src/components/microbit/StudioStageRail.tsx:39`). TwinScan's Electrical Rule Check (`evaluate_interface_connection` in `src/microbit/interface_rules.py:72`) prevents shorted rails (`3.3 V` vs `5 V`), pin collisions, and bus mismatches before you build anything.
4. **Generate Split-Lid `.STEP` / `.3MF` Enclosure (Minutes 6–10):** Advance to Stage 4 (`4. 3D CAD & Fit`), click **Build Pro Hardware Case** (`POST /api/microbit/projects/{project_id}/cad/pro-case`, `src/api/routes_microbit.py:409`), enable **Split-Lid** (`1.6 mm` stepped tongue-and-groove base + lid), run **AI Visual Review** (`POST /api/microbit/projects/{project_id}/copilot/visual-review`, `src/api/routes_microbit.py:807`), and export `.STEP` or `.3MF` (`src/api/routes_microbit.py:574`).
5. **Auto-Route 2-Layer PCB & Export Maker Release `.ZIP` (Minutes 11–15):** Scroll to `PcbFabricationPanel` (`frontend/src/components/microbit/PcbFabricationPanel.tsx:22`) to inspect the Manhattan-routed `F.Cu`/`B.Cu` layout and JLCPCB DRC checks, download **Gerbers .ZIP** (`src/microbit/pcb_exporter.py:443`) or `.kicad_pcb`, and click **Export Maker Release .ZIP** (`src/microbit/prototype_pack.py:705`) to bundle BOM, `wire_cut_list.csv`, `1:1 .SVG` drill template, firmware, `.STEP`/`.3MF`, and PCB Gerbers in one archive.

### Path B: Robot Operator & Spatial Explorer (Minutes 0–15)

*Goal: Replay a real-style `.mcap` mission, inspect a 3D room twin, run autonomous patrol in simulator or on PuppyPi Pro, and verify E-STOP + PolicyGate JIT approvals.*

1. **Replay a Demo Mission & Export `.mcap` at `/playback` (Minutes 1–4):** Open `/playback` (`frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:63`), click **`Load 15s Demo Mission`** (`POST /api/telemetry/recordings/sample`, `src/api/routes_telemetry.py:60`), scrub the `10 Hz` timeline (`150` frames with LiDAR points, battery sparkline `8.22 V -> 7.04 V`, and `PolicyGate`/RTH markers), and click **`Export .mcap (Foxglove)`** (`src/api/routes_telemetry.py:102`).
2. **Switch to `Robot Operator` & Inspect `/twin` (Minutes 5–8):** Open **Studio Modules** and select **`Robot Operator`** (`frontend/src/config/studioModules.ts:349`). Visit `/twin` to inspect the 2D radar, verify the `90°` forward orientation lock (`src/api/state.py:361`), and capture a test 3D wall panel or `.glb` export (`src/api/routes_twin.py:709`, `src/api/routes_twin.py:1038`).
3. **Run Waypoint Patrol & Verify E-STOP Safety (Minutes 9–12):** Open `/patrol`, place waypoints with `>= 0.45 m` clearance, start Patrol (`src/robot/patrol_engine.py:61`), and test the red header **E-STOP** button (`POST /api/robots/{robot_id}/estop`, `src/api/routes_robots.py:1013`) to confirm immediate velocity zeroing and autonomous loop preemption.
4. **Verify `PolicyGate` JIT Approvals (Minutes 13–15):** Invoke a privileged action (such as AI copilot hardware deployment or robot motion) to inspect the `StepUpApprovalModal` JIT lease prompt (`src/security/policy_gate.py:68`) and confirm the SHA-256 chain is intact via `GET /api/policy/audit/verify` (`src/api/routes_policy.py:129`).

```mermaid
sequenceDiagram
  autonumber
  participant User as First-Time User
  participant MakerLab as /microbit (Path A)
  participant Playback as /playback & /patrol (Path B)
  participant Gate as PolicyGate + AuditStore

  alt Zero-Hardware Maker Path
    User->>MakerLab: Select Hardware Maker preset
    MakerLab->>MakerLab: Wire parts -> ERC check -> Pro Case Split-Lid
    MakerLab->>MakerLab: Auto-route 2-Layer PCB + DRC check
    MakerLab-->>User: Download .STEP/.3MF + Gerbers + Release .ZIP
  else Operator & Explorer Path
    User->>Playback: Load 15s Demo Mission at /playback
    Playback-->>User: Scrub LiDAR + Export Foxglove .mcap
    User->>Playback: Run /patrol + test red header E-STOP
    User->>Gate: Approve JIT lease & verify SHA-256 audit chain
  end
```

---

## Hardware Ecosystem: Device Envelopes & 7 Lab Hardware Bases

When you connect real hardware, TwinScan models bench devices through `DEVICE_PROFILES` (`src/devices/envelope.py:52`) and the **7 Hardware Basis Profiles** in `BOARD_PROFILES` (`src/microbit/catalog.py:73`)—including direct USB telemetry & `.ino` / PlatformIO export for **Seeed Studio XIAO MG24 Sense** (`VID 0x2886 / PID 0x0062`) via WebSerial or `src/bridge/mac_xiao_bridge.py`—anchored on our live **Hiwonder PuppyPi Pro** reference rig (`2.16 cm` 3D room fusion RMSE, `5.0–6.9 Hz` live LD19 stream, `8.30 V` full 2S LiPo / `7.10 V` RTH):

| `profile_id` | Display Name | Rail / Max GPIO | Power Budget | Dimensions (mm) | Source Line |
| --- | --- | --- | --- | --- | --- |
| `puppypi_pi5_ros2` | Hiwonder PuppyPi Pro (Pi 5 + ROS 2 Humble) | `7.4 V` / `3.3 V` | `5000 mA` | `226 × 149 × 190` | `src/devices/envelope.py:53` |
| `raspberry_pi_5_node` | Raspberry Pi 5 Model B (8 GB) | `5.0 V` / `3.3 V` | `5000 mA` | `85 × 56 × 17` | `src/devices/envelope.py:96` |
| `raspberry_pi_zero_2w` | Raspberry Pi Zero 2 W | `5.0 V` / `3.3 V` | `1200 mA` | `65 × 30 × 5` | `src/devices/envelope.py:138` |
| `microbit_v2_21` | BBC micro:bit v2.21 (nRF52833) | `3.3 V` / `3.3 V` | `200 mA` | `52 × 42 × 12` | `src/devices/envelope.py:178` |
| `local_camera_array` | Local LAN / RTSP / Sync-USB Cams | `5.0 V` / `3.3 V` | `500 mA` | `70 × 70 × 42` | `src/devices/envelope.py:210` |
| `generic_sensor_module` | Modular Sensor / Actuator Breakout | `5.0 V` / `3.3 V` | `350 mA` | `45 × 38 × 25` | `src/devices/envelope.py:246` |

## References

- FastAPI application bootstrap and simulator auto-attach (`src/app/factory.py:131`)
- Activatable Studio Modules & 5 Presets API (`src/api/routes_modules.py:15`)
- Frontend `StudioModuleContext` and `needsRobotPolling` gate (`frontend/src/context/StudioModuleContext.tsx:233`)
- `TelemetryPlaybackStudio` and `/api/telemetry` REST endpoints (`src/api/routes_telemetry.py:11`)
- Electrical interface compatibility rules (`src/microbit/interface_rules.py:72`)
- Maker Release `.ZIP` packager (`src/microbit/prototype_pack.py:705`)
- 2-Layer Carrier PCB & RS-274X Gerber exporter (`src/microbit/pcb_exporter.py:443`)
- `PolicyGate` airlock and `wrap_untrusted_text` (`src/security/policy_gate.py:22`)
- 6 Universal Hardware Profiles (`src/devices/envelope.py:52`)
