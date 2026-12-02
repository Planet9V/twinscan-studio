<div align="center">

# Eigenia // TwinScan Studio

**One local Docker workspace to drive real robots, scan rooms into exportable 3D models, and prototype Raspberry Pi hardware without cloud lock-in.**

[![Version 2.6.0](https://img.shields.io/badge/version-2.6.0-E05A10?style=flat-square)](CHANGELOG.md)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)](requirements.txt)
[![Next.js 16](https://img.shields.io/badge/Next.js-16.4-000000?style=flat-square&logo=nextdotjs&logoColor=white)](frontend/package.json)
[![ROS 2 Humble](https://img.shields.io/badge/ROS%202-Humble%20%2B%20Noetic-E05A10?style=flat-square&logo=ros&logoColor=white)](src/robot/ros_profiles.py)
[![Three.js & Babylon.js](https://img.shields.io/badge/3D%20Engines-Three.js%20%2B%20Babylon.js-38BDF8?style=flat-square)](frontend/src/components/twin3d)
[![PostgreSQL 18 + pgvector](https://img.shields.io/badge/PostgreSQL-18%20%2B%20pgvector-336791?style=flat-square&logo=postgresql&logoColor=white)](docker-compose.yml)
[![Neo4j 5](https://img.shields.io/badge/Neo4j-5%20Graph-008CC1?style=flat-square&logo=neo4j&logoColor=white)](src/graph/neo4j_store.py)
[![Tests](https://img.shields.io/badge/pytest-277%20%2B%2030%20eval%20passing-10B981?style=flat-square)](tests)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue?style=flat-square)](LICENSE)

[Quick Start](#quick-start-3-commands) · [Live Screenshots](#inside-the-studio) · [Flagship PuppyPi Pro Example](#flagship-example-hiwonder-puppypi-pro) · [Architecture](#system-architecture) · [Full Wiki (`docs/wiki/`)](docs/wiki/README.md) · [Early Bird Founders](#early-bird-maker-founders-50-spots)

<br>

<img src="docs/assets/screenshots/hero-welcome-and-topology.jpg" alt="Eigenia TwinScan Studio Maker Showcase with 10,022-triangle PuppyPi Pro Three.js 3D Digital Twin and Interactive React Flow Cyber-Physical Pipeline" width="100%" />

</div>

---

## Why This Exists

Building a real robot or sensor lab usually turns into a pile of disconnected tools. You keep one terminal open for SSH, another for ROS launch files, a flaky RViz window for LiDAR, a separate script for camera snapshots, and a cloud app just to check a room camera. When the robot reboots or drops Wi-Fi, you start over.

**TwinScan Studio** replaces that scatter with a single local stack that runs in Docker on your laptop or workstation. You connect a robot over LAN (or start in the built-in simulator with zero hardware), scan real rooms into metric 3D meshes, run autonomous patrol and dark-zone exploration with battery-safe return-to-home, and design new Raspberry Pi 5 or micro:bit builds in the same browser window.

Everything runs on your own network. Camera feeds, voice synthesis, wake-word detection, object tracking, and spatial memory stay local.

---

## Verified Numbers From Live Hardware

Every capability below was built and tested against a real **Hiwonder PuppyPi Pro** (Raspberry Pi 5 8 GB, LD19 360° LiDAR, USB FPV camera, WonderEcho Pro audio, 2S LiPo pack) running ROS 2 Humble over Wi-Fi:

| Metric | Measured Result | Where It Runs |
| :--- | :--- | :--- |
| **3D Room Fusion Accuracy** | `2.16 cm` RMSE (129 live LD19 rays + Depth Anything V2) | `src/lidar/scene_reconstructor.py` |
| **Texture & Surface Output** | `1280×960` upscaled diffuse + baked PBR normal map + `.glb` | `src/lidar/composite_enhancer.py` |
| **Live LD19 LiDAR Rate** | `5.0–6.9 Hz`, single-instance deduplicated (`0` timeouts) | `src/robot/ssh_manager.py` |
| **Battery & RTH Telemetry** | Live 2S LiPo voltage (`8.30 V` / `95%`), auto-RTH at `7.10 V` | `src/robot/explorer_engine.py` |
| **Cloud Dependency** | `0` required cloud accounts for video, voice, or LiDAR | `src/devices/local_camera_bridge.py` |
| **Automated Verification** | `277` unit/API + `30` AI/security eval tests (`0` failures), `19` Next.js 16 routes | `tests/` + `frontend/` |

---

## What's New in `v2.6.0`

- **Unified `hardware-engine` SaaS Backend, Postgres-Only Secrets & Merged Shipwright Planner:**
  - **PostgreSQL-First Credential Reader (`src/db/shipwright_credentials.py`):** Resolves `openrouter.apiKey`, `perplexity.apiKey`, and `twinscan.sharedSecret` directly from Shipwright's PostgreSQL `credentials` table (with 30s TTL cache + automatic invalidation on JWT auth miss / secret rotation), eliminating duplicate secret environment variables.
  - **Multi-Tenant Workspace Isolation:** Extracts verified `workspace_id` from HS256 JWT claims across `/api/integrations/shipwright/*` and `/api/microbit/projects*`, stamping tenant ownership onto created/synced projects and blocking cross-tenant reads, updates, syncs, deletions, and jobs (`403`).
  - **Merged Shipwright Planner (`src/planner/`, `src/api/routes_planner.py`):** Serves `POST /plan`, `POST /route`, `POST /impact`, `POST /harness`, `GET /enclosure/health`, `POST /enclosure/yapp`, and `GET /planner/health` directly from `hardware-engine` so `PLANNER_URL` points straight to the unified backend.
  - **Merged Planner Dependencies (`src/planner/requirements.lock`, `Dockerfile.backend`):** Installs `networkx==3.4.2`, `graphviz==0.21`, `PyYAML==6.0.3`, `wireviz==0.4.1`, and OS packages `graphviz` + `openscad` (with vendored MIT `YAPP_Box v3.3.8` in `src/planner/vendor/yapp_box/`). Both `wireviz` (GPL-3.0) and `openscad` remain strictly isolated subprocesses and are never imported or linked into Python.
- **7 Hardware Lab Starting Bases (`/microbit`):**
  - Build and save independent projects around **Seeed Studio XIAO MG24 Sense** (`VID 0x2886 / PID 0x0062`, `21×17.8 mm` EFR32MG24, Arduino C++ / Matter / BLE 5.3), **BBC micro:bit v2.2**, **Raspberry Pi 5 (16 GB)**, **Raspberry Pi 4 Model B (8 GB)**, **PuppyPi Pro + LD19 LiDAR**, **Raspberry Pi Zero 2 W**, and **Universal 40-Pin Linux Pi SBC**.
  - Interactive `+ New` Hardware Basis Picker, `[board]` tags in project selector, board-accurate 1:1 mm Three.js PBR meshes, automatic pin-mapping across all Hiwonder & custom accessories, ERC (`D4`/`D5` I2C, `D10` PWM), Arduino `.ino` + PlatformIO `.zip` generation, and 2-layer RS-274X Carrier PCB export (`DRC: PASS`).
- **Multi-Target Hardware Deploy & Mac USB Bridge (`src/bridge/mac_xiao_bridge.py`):**
  - Routes `POST /api/microbit/hardware/deploy` (protected by `PolicyGate` & E-STOP) to `usb_arduino` (PlatformIO `.zip` + WebSerial @ 115200 baud), `usb_micropython`, `ssh_python`, or `ssh_ros2`, with live macOS XIAO MG24 USB heartbeat streaming (`/api/microbit/hardware/{xiao-heartbeat,xiao-live}`).

## What's New in `v2.5.0`

- **Activatable Modular Studio Shell (5 Modules, 22 Submodules, 5 One-Click Profiles):**
  - Turn on only what your workflow needs via the top-bar **Modules (`N/5`)** drawer, Mission Control preset cards (`Guided Starter`, `Hardware Maker`, `Robot Operator`, `Spatial Scanner`, `Full Studio`), and `/api/studio/modules`.
  - Sidebar menus, `⌘K` Command Palette, lazy-loaded dynamic bundles, `ModuleGate` direct-URL activation cards, and background robot/LiDAR polling (`StudioContext`) adapt automatically so **Hardware Maker** sessions run with zero wasted robotics polling. Renamed `/microbit` to **Hardware & CAD Lab**.
- **Foxglove-Compatible `.mcap` Telemetry Recorder & Playback (`/playback`):**
  - Pure-Python MCAP v0 binary writer & reader (`src/telemetry/mcap_writer.py`, zero extra dependencies) + session recorder (`src/telemetry/recorder.py`) capturing `lidar.scan`, `robot.pose`, `robot.battery`, `robot.cardinals`, `lidar.clusters`, and `policy.audit` pins.
  - Synchronized **2D LiDAR & trajectory replay canvas**, multi-channel battery/clearance SVG sparklines, clickable event pins, `0.25x–4x` scrubbing, 15s demo patrol generator, `.mcap` import, and **Foxglove `.mcap` export** (`/api/telemetry/*`).
- **2-Layer Carrier PCB Auto-Router, RS-274X Gerbers & KiCad `.kicad_pcb` Export:**
  - Automatically routes a custom 2-layer `FR-4` carrier PCB aligned to your Hardware Lab project & enclosure (`src/microbit/pcb_exporter.py`), runs deterministic JLCPCB DRC (`PASS/WARN/FAIL`), previews copper/silk/drill layers interactively (`PcbFabricationPanel.tsx`, gated by `pcb_fabrication`), and exports JLCPCB Gerbers + Excellon `.drl` + BOM/CPL `.zip`, editable `.kicad_pcb`, and bundles `PCB_Fabrication/` inside Maker Release `.ZIP`.

## What's New in `v2.4.0`

- **4 Reusable AI & Security Pillars (Architecture Upgrade Across Backend & Studio UI):**
  - **Pillar 1 — Unified `TwinScanToolRegistry` (`src/ai/tool_registry.py`):** Exposes 12 typed Hardware/CAD OpenRouter function-calling tools alongside metadata bridges for all 16 `ROBOT_TOOL_SPECS`, eliminating single-turn JSON regex brittleness with a bounded 6-step tool-calling loop, rolling 6-turn chat memory, and full live canvas/CAD/ERC/RAG grounding (`src/microbit/ai_copilot.py`).
  - **Pillar 2 — `PolicyGate` Airlock, JIT Leases & Hash-Chained `AuditStore` (`src/security/policy_gate.py`, `src/db/audit_store.py`, `src/api/routes_policy.py`):** Every tool call (chat or CLI), JIT lease, and AI verdict passes through centralized `read` / `mutate_sim` / `privileged_hw` risk classification (`permit` | `warn` | `step_up` | `deny`), E-STOP & ERC checks, `<untrusted_*>` prompt-injection wrappers, and a tamper-evident SHA-256 hash-chained `AuditStore` (monthly range-partitioned + Postgres RLS) exposed at `/api/policy/{tools,leases,audit,audit/verify}`.
  - **Pillar 3 — Shared UI Primitives, Multimodal Vision Critic & Datasheet-to-Part:** Added reusable React flow/copilot primitives (`useCopilotAgent`, `AgentTraceCard`, `StepUpApprovalModal`, `ProactiveFixBanner`, `StudioFlowShell`), one-click **AI Visual Review** of Three.js viewport captures (`POST /api/microbit/projects/{id}/copilot/visual-review` via `src/microbit/multimodal_critic.py`), and sandboxed **Datasheet-to-Part** extraction (`POST /api/microbit/catalog/from-datasheet`).
  - **Pillar 4 — Hybrid `pgvector` + Neo4j RAG & 40-Scenario Eval Harness (`src/data/knowledge_pipeline.py`, `tests/eval_twinscan_pillars.py`):** Bronze->Silver->Gold knowledge pipeline indexing boards, 26+ hardware modules, 7 3D-print filament materials, and printer profiles with `GET /api/policy/knowledge/search`, `POST /api/policy/knowledge/reindex`, and Neo4j 5 compatibility graph sync (`sync_compatibility_graph`), verified by a 30-test (40-scenario) golden + red-team evaluation harness.

## What's New in `v2.3.0`

- **Kaizen Engineering Studio & Manufacturing CAD Upgrades (`/microbit`):**
  - **5-Stage Guided Pipeline Rail & Unified 4-Tab Workbench:** `StudioStageRail` (`Concept & Parts` → `Wire & Verify` → `Simulate & Code` → `3D CAD & Fit` → `Print & Build Pack`) with live readiness indicators synchronized to Viewport Modes and the 4-Tab Bottom Workbench Drawer, plus inline 3D HUD pills for collision `Auto-Clear` and stale-enclosure `Rebuild Case`.
  - **3D Point-to-Point Caliper (`I`) & Parametric Port Auto-Tracking:** Click any two points in the Three.js viewport to measure `Dist / ΔX / ΔY / ΔZ` in mm; moving a linked sensor/module automatically shifts its CAD port cutout (`linked_attachment_id`).
  - **Manufacturing-Grade `.STEP`, Split-Lid & 1:1 `.SVG` Exports:** ISO-10303-21 `.STEP` BREP export via `build123d`, 1.6 mm stepped tongue-and-groove split-lid with M3 countersunk bores exported as separate `enclosure_base.stl` + `enclosure_lid.stl` (lid flipped flat), and a true 1:1 printable `.SVG` mounting & drill template (`mounting_template_1to1.svg`) bundled into the Maker Release `.ZIP`.
  - **Power & Battery Catalog + Multi-Board Rule Compiler:** 4 power/battery modules (`2S LiPo 1000mAh`, `18650 Holder`, `2x AAA Pack`, `USB-C PD 5V`) with live typical/peak runtime estimation, plus rule compilation to MicroPython (`microbit_v2`), Python 3 `gpiozero` (`rpi5_16gb`), and ROS 2 Humble `rclpy` (`puppypi_pro`).
  - **Dependencies:** Added `build123d>=0.8.0,<1.0.0` (parametric BREP `.STEP` export) alongside `manifold3d>=3.0.0,<4.0.0` in `requirements.txt`.
- **Full-Bleed 4-Mode Engineering CAD, EDA Schematic & 3D-Printing Studio (`v2.2.0`):**
  - **4 Synchronized Views:** `1. Physical 3D`, `2. Schematic` (layered KiCad-style draggable React Flow EDA schematic with `PERMIT/WARN/DENY` electrical rules), `3. CAD Solid` (`manifold3d` watertight CSG Boolean Feature Tree with `JOIN`/`CUT`/`INTERSECT`, M2/M2.5/M3 brass heat-set insert bosses, Photo → 3D Emboss/Deboss, and `.STL`/`.OBJ`/`.GLB` mesh import), and `4. Print Plate` (real selected 3D printer build bed & cage).
  - **Pro CAD Engineering Tools:** Split-Body Base + Mating Lid (exploded or laid flat side-by-side on the Print Plate), Overhang Heatmap, interactive 3D Section-Cut Plane (`X | Y | Z`), CAD ViewCube, Undo/Redo (`Cmd+Z`), real 3D Boolean Collision Check (`hardware ^ enclosure`) + 1-Click Auto-Clear, direct 3D dragging of CAD `CUT`/`JOIN` features, and Custom Component Builder (`+ Custom Part`).
  - **Concept → 3D-Printed Prototype Pipeline (`Tab 4: Prototype Pack`):** Live Power Budget + 125% PSU headroom, unified Electronics + Hardware + Filament BOM (`.csv`), 3D Wire Cut List (mm + AWG), 4-Gate Readiness & Stale-Enclosure Alerts, and 1-Click Maker Release `.ZIP` (`.3mf`, `.stl`, `bom.csv`, `wire_cut_list.csv`, firmware, `ASSEMBLY_AND_BRINGUP.md`).
  - **Virtual Sensor Workbench & AI Co-Pilot CSG CLI:** Interactive Temp/Humidity/Ultrasonic/Light/Servo sliders, Pin-State Logic Analyzer, live 3-channel SVG Telemetry Plotter + USB `/dev/ttyACM0` Serial Console, and CSG CLI commands (`/procase`, `/split-lid`, `/material`, `/check-collisions`, `/pack`).
  - **Dependencies:** Added `manifold3d>=3.0.0,<4.0.0` in `requirements.txt` for watertight solid CSG boolean geometry.
- **Standalone Compositional Room Twin Studio (`/room-studio`):** Full-bleed Three.js `r187` Photo-to-3D PBR `.glb` + 3DGS room builder with OpenRouter Vision scene-graph object boxing, multi-provider image-to-3D (`local_depth3d`, `fal-ai/trellis-2`, `hunyuan-3d`, `tripo3d`), `TransformControls`, `.glb` export, and an AI Next-Best-View Ghost Camera Capture Coach.
- **Dedicated SLAM Mapping Studio (`/slam`):** Live ROS 2 Humble Occupancy-Grid SLAM (`slam_toolbox` / `hiwonder_slam`) on PuppyPi Pro's LD19 360° LiDAR with live mapped-area (`m²`) & wall-cell telemetry and 1-click **Export → 3D Digital Twin `.glb`**.
- **Overwatch Multi-Camera Stage & Self-Calibration (`/overwatch`):** Spotlight Main+Mini stage layouts, Camera Manager Drawer with automatic **Raspberry Pi 5 4K webcam** (`:8090/stream.mjpg`) discovery & puller, and a 4-tab Guided Self-Calibration Wizard.
- **Universal Device Flasher (`/flash`) & Auto Fleet Sync (`/architect`):** Multi-platform flashing (Raspberry Pi OS, ROS 2, MicroPython, ESP32/ESPHome, BBC micro:bit) plus automatic fleet & USB peripheral synchronization into Lab Architect.

---

## Inside the Studio

### 1. Universal 3D Hardware Lab, EDA Schematic & Manufacturing CAD Studio (`/microbit`)

Design and prototype real multi-board electronics enclosures end-to-end inside a **5-Stage Guided Pipeline** (`Concept & Parts` → `Wire & Verify` → `Simulate & Code` → `3D CAD & Fit` → `Print & Build Pack`) paired with a **Unified 4-Tab Bottom Workbench Drawer** (`CAD Studio`, `Sim & Serial`, `Code, Pins & Deploy`, `Prototype Pack`). Switch seamlessly between **BBC micro:bit v2.2**, **Raspberry Pi 5 16 GB**, and **Hiwonder PuppyPi Pro**, wire components on a KiCad-style draggable **EDA Schematic** with electrical/protocol `PERMIT/WARN/DENY` guardrails, measure any 3D point-to-point distance with the **3D Caliper (`I`)**, and inspect cross-sections with the **Section-Cut Plane (`X/Y/Z`)**.

Every enclosure is generated by our **`manifold3d` CSG Boolean CAD Kernel** with parametric port cutouts that auto-track dragged components (`linked_attachment_id`), M2/M2.5/M3 brass heat-set insert bosses, ventilation grilles, 3D boolean interference checking with **1-click Auto-Clear**, Photo → 3D Emboss/Deboss, and a **1.6 mm Stepped Tongue-and-Groove Split-Lid** with countersunk M3 lid bores. Add real battery packs (`2S LiPo 1000mAh`, `18650 Holder`, `2x AAA Pack`, `USB-C PD 5V`) for live runtime estimation, and export `.3MF`, `.STL` (including separate `enclosure_base.stl` + `enclosure_lid.stl`), **ISO-10303-21 `.STEP` BREP** via `build123d`, a true **`1:1 mounting_template_1to1.svg` drill guide**, or the 1-click **Maker Release `.ZIP`** (`bom.csv`, `wire_cut_list.csv`, firmware, CAD files, and `ASSEMBLY_AND_BRINGUP.md`).

Inside the same `/microbit` workspace, the `v2.4.0` **28-Tool `PolicyGate` Copilot** pairs a bounded 6-step OpenRouter tool loop (`AgentTraceCard`), **JIT `StepUpApprovalModal` leases** for privileged hardware actions, `ProactiveFixBanner` 1-click remediations, **AI Visual Review** of live Three.js renders, sandboxed **Datasheet-to-Part** extraction, and hybrid `pgvector` + Neo4j RAG grounding.

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/screenshots/hardware-lab-3d-cad-v23.jpg" alt="Universal 3D Hardware Lab v2.3 with 5-Stage Pipeline Rail, Translucent Split-Lid Enclosure, 2S LiPo Battery, and Sticky AI Co-Pilot" width="100%" />
      <br><sub><b>1. Physical 3D + Translucent Split-Lid CAD (`/microbit`):</b> 5-Stage Pipeline Rail, PBR hardware + jumper wires, ViewCube, 3D Caliper, and live AI Co-Pilot CLI.</sub>
    </td>
    <td width="50%">
      <img src="docs/assets/screenshots/hardware-lab-eda-schematic-v23.jpg" alt="KiCad-style interactive draggable EDA Schematic with ERC PASS and Orthogonal Bus Routing" width="100%" />
      <br><sub><b>2. Layered EDA Schematic (`ERC PASS`):</b> Draggable React Flow nodes, toggleable Signals / Power / Net Labels, and real-time `PERMIT / WARN / DENY` electrical rules.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/screenshots/hardware-lab-print-plate-v23.jpg" alt="4. Print Plate view showing Bambu X1C build bed with stepped tongue-and-groove base, M3 standoffs, and vent grilles" width="100%" />
      <br><sub><b>3. 3D Print Plate &amp; CSG Feature Tree:</b> Bambu X1C build bed with 1.6 mm tongue-and-groove mating rim, M3 heat-set bosses, side vents, and Overhang Heatmap.</sub>
    </td>
    <td width="50%">
      <img src="docs/assets/screenshots/hardware-lab-prototype-pack-v23.jpg" alt="Prototype Pack Readiness Gates, 125% PSU headroom, BOM cost, 1:1 Fit Template SVG, and Maker Release ZIP" width="100%" />
      <br><sub><b>4. Concept-to-Prototype Build Pack:</b> 4-Gate Readiness scoring, 125% Power Budget + Battery Runtime, BOM (`.csv`), 1:1 `.SVG` drill template, and `.ZIP` release.</sub>
    </td>
  </tr>
</table>

### 2. Tactical Multi-Camera Overwatch & Unified BEV Sensor Fusion (`/overwatch`)

Combine your external **4K USB webcam**, **built-in laptop camera**, and **PuppyPi Pro mobile FPV + LD19 LiDAR** in one split-screen command center with **zero terminal scripts required** (browser-native WebRTC multi-camera capture with per-slot device selector, 1-click camera swap, and 4K/1080p resolution presets). TwinScan computes exact **Shapely frustum overlap & 0/1/2/3+ dead-zone polygons**, scores your camera placement angle with a live **GDOP Placement Advisor**, calibrates 6-DOF extrinsics via **1-click AprilTag `solvePnP`** or **4-Point Floor Click Homography** (no printed tags needed), tracks cross-view targets (`TRK-01`) with **2σ GDOP uncertainty ellipses**, lets you **click any floor spot to task PuppyPi**, and inspects distant targets via a **Tiered ROI Upscale Loupe** (instant local Lanczos+CLAHE or optional `fal.ai` super-resolution with Fernet-encrypted `fal_api_key` in `/config`).

### 3. Real-Room 3D Reconstruction & Dual WebGL Digital Twins (`/twin`)

Point the robot's camera at a wall or run an automated 360° sweep. TwinScan stacks camera frames, runs **Depth Anything V2 Small (ONNX)** with flip test-time augmentation, anchors the depth map to denoised LD19 LiDAR rays, bakes a tangent-space normal map, and writes the mesh to PostgreSQL 18. You can inspect the same room in **Three.js 0.187** or **Babylon.js 9 PBR** in `Solid`, `Translucent`, or `Wireframe` mode and download the entire room as a single binary `.glb` file.

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/screenshots/08-twin-threejs-3d.png" alt="Real-room 3D Three.js reconstruction captured live from PuppyPi camera and LD19 LiDAR" width="100%" />
      <br><sub><b>3D Three.js Twin:</b> Real room wall fused from PuppyPi camera + LD19 LiDAR + Depth Anything V2.</sub>
    </td>
    <td width="50%">
      <img src="docs/assets/screenshots/03-twin-spatial-3d.png" alt="2D Tactical LiDAR Radar showing cardinal clearances, dark zones, and tracked objects" width="100%" />
      <br><sub><b>2D Tactical Radar:</b> Live cardinal distances, 65° camera FOV cone, dark-zone wedges, and Kalman motion tracking.</sub>
    </td>
  </tr>
</table>

### 4. Autonomous Waypoint Patrol, Frontier Explorer & Low-Battery RTH (`/patrol`)

Drop waypoints on the 2D radar or launch **Autonomous Explore & Map**. The explorer identifies unmapped dark zones, walks toward the highest-priority frontier while guarding 5 LiDAR sectors and front-camera obstacle checks, tilts the chassis (`-10° / 0° / +10°`) to scan high and low surfaces, tags recognized objects into Spatial Memory, and triggers **Return-to-Home** (with AprilTag `#0` dock homing) when the 2S LiPo pack drops below your voltage threshold. A global **E-STOP** in the top bar halts both Patrol and Explorer immediately.

<img src="docs/assets/screenshots/04-patrol-explorer.png" alt="Autonomous Explore and Map cockpit with dark-zone frontier map, 2S LiPo gauge, and live FPV PiP" width="100%" />

### 5. Human-AI Hardware Co-Design & Universal Hardware Envelope (`/architect`)

TwinScan is not locked to one robot. `/architect` tracks the boards and sensors you own across **6 local hardware profiles** (`PuppyPi Pro`, `Raspberry Pi 5`, `Raspberry Pi Zero 2 W`, `BBC micro:bit v2.21`, `Local LAN Camera Array`, and `Generic Sensor Module`). Pick a creativity tier from `T1 Steady` to `T5 Extreme`, lock the parts you want to use, and generate a wired 2D React Flow schematic, a 3D Three.js assembly preview, electrical power guardrails (`85 / 100` feasibility checks), and a Markdown build spec.

<img src="docs/assets/screenshots/architect-codesign-full.jpg" alt="Lab Architect Hardware Co-Design studio with owned parts, 2D wiring topology, 3D hardware assembly, 5-tier creativity dial, and electrical guardrails" width="100%" />

### 6. Live Teleop, Fleet PMIC Diagnostics & 9-Point Readiness Matrix (`/control`, `/catalog`)

Drive PuppyPi over ROS 2 Humble with a server-side `0.5 s` dead-man's switch, 7 stance presets, and 28 verified action groups, while `/catalog` tracks live Raspberry Pi 5 DA9091 PMIC power (`5.03 V` EXT5V, `2.34 W` board power, `850 / 1600 mA` USB draw), hardware readiness across all 9 subsystems, and safe Python/ROS package updates.

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/screenshots/control-teleop-actions.jpg" alt="Robot Control and FPV cockpit with dead-man directional pad, stance presets, and 28 verified action groups" width="100%" />
      <br><sub><b>Robot Control & FPV (`/control`):</b> Dead-man directional pad, quick stance presets, and 28 body + 2-DOF arm action groups.</sub>
    </td>
    <td width="50%">
      <img src="docs/assets/screenshots/catalog-readiness-and-pmic.jpg" alt="Fleet BOM and SBOM cockpit with live Pi 5 PMIC telemetry, 9-point readiness matrix, and package updater" width="100%" />
      <br><sub><b>Fleet BOM & Readiness (`/catalog`):</b> Live Pi 5 PMIC/USB telemetry, 9-point hardware matrix, and safe library updater.</sub>
    </td>
  </tr>
</table>

### 7. Complete Maker Stack, 4-Step PuppyPi Workflow & Onboarding Wizard (`/welcome`, `/wiki`)

New makers do not have to read 200 files to get started. The `/wiki` workspace opens with a **4-step Onboarding Wizard** that picks your role and hardware, probes live `/health`, LiDAR, and battery endpoints in real time, and generates a tailored checklist alongside 11 VitePress-ready Markdown guides in `docs/wiki/`.

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/screenshots/showcase-puppypi-workflow.jpg" alt="4-step Hiwonder PuppyPi Pro workflow, six integrated cockpits bento grid, and end-to-end hardware prototyping loop" width="100%" />
      <br><sub><b>PuppyPi Pro Workflow & Maker Stack:</b> From unboxing to 3D scanning, autonomous patrol, and Pi 5 / micro:bit expansion.</sub>
    </td>
    <td width="50%">
      <img src="docs/assets/screenshots/07-wiki-wizard.png" alt="4-Step Interactive Onboarding Wizard inside the Wiki workspace" width="100%" />
      <br><sub><b>4-Step Onboarding Wizard:</b> Role selection, hardware profile, live system readiness probe, and quick-start blueprint.</sub>
    </td>
  </tr>
</table>

---

## Flagship Example: Hiwonder PuppyPi Pro

Everything in this repository ships with **Hiwonder PuppyPi Pro** as the end-to-end worked example, including a 10,022-triangle `.glb` and `.stl` CAD model in `frontend/public/models/`:

1. **Zero-Pain ROS 2 Humble Auto-Boot (`/config`):** Switch between ROS 1 Noetic (`puppypi`) and ROS 2 Humble (`puppypi_ros2`) in one click. Switching to ROS 2 installs a reversible `start_node_ros2.service` on the Pi 5, sets Docker restart policies, fixes `/dev/video*` permissions, and launches a single deduplicated `ldlidar_stl_ros2_node` after every power-cycle.
2. **Live Pi 5 Hardware Diagnostics (`/catalog`):** Reads real DA9091 PMIC voltage/current rails, total board watts, `1600 mA` USB port headroom, and microSD usage into a 22-part Three.js 3D hardware twin and React Flow bus graph, with one-click stale ROS log cleanup and CycloneDX 1.6 SBOM export.
3. **Offline Vision, Spatial Memory & Voice (`/vision`, `/voice`):** Runs local YOLO11n object detection, YuNet + SFace face recognition, AprilTag tracking, armable Sentry Guard rules, offline `piper-tts` voice synthesis, and `faster-whisper` wake-word chat (`"Hey OX"`) over the WonderEcho Pro speaker.
4. **Live FPV Drive with Server-Side Safety (`/control`):** Streams low-latency MJPEG video through FastAPI with clean socket teardown, enforces a `0.5 s` server-side dead-man's switch on velocity commands, and lets manual drive or E-STOP preempt any autonomous loop.

---

## Complete Workspace Map (19 Routes)

| Route | Workspace | What You Do Here |
| :--- | :--- | :--- |
| `/welcome` | **Maker Showcase** | Interactive 10k-tri PuppyPi 3D hero, React Flow architecture explorer, and 50-spot Early Bird Founder signup |
| `/` | **Mission Control** | 1-click Workspace Profile & Module Switcher, LAN auto-discovery, fleet KPIs, and IP switcher |
| `/playback` | **Telemetry Playback (`.mcap`)** | Record live/sim missions, scrub 2D LiDAR + multi-channel sparklines + event pins, import/export Foxglove `.mcap` |
| `/microbit` | **Hardware & CAD Lab** | Multi-board (`micro:bit` / `Pi 5` / `PuppyPi`) 5-stage prototyping, EDA schematic, `manifold3d` + `build123d` CAD, Carrier PCB Gerbers/KiCad, `.STEP`/`.3MF`/`.ZIP` pack |
| `/room-studio` | **Room Twin Studio** | Full-bleed Photo-to-3D PBR `.glb` + 3DGS room builder, OpenRouter Vision boxing, AI Ghost Camera Coach |
| `/slam` | **SLAM Mapping Studio** | Live ROS 2 Humble Occupancy-Grid SLAM on LD19 360° LiDAR and 1-click **Export → 3D Digital Twin `.glb`** |
| `/overwatch` | **Overwatch & Calibration** | Multi-camera WebRTC + Pi 5 4K Puller stage, GDOP advisor, 4-tab Guided Self-Calibration Wizard |
| `/flash` | **Device Flasher** | Unified OS & firmware flasher for Raspberry Pi OS, ROS 2, MicroPython, ESP32/ESPHome, and micro:bit |
| `/twin` | **Spatial LiDAR Twin** | 2D radar, Three.js + Babylon.js 3D rooms, 5-pass Camera+LD19+Depth fusion, multi-room manager, `.glb` export |
| `/control` | **Robot Control & FPV** | Live FPV stream, velocity pad with `0.5 s` dead-man watchdog, 7 stances, 6 gaits, 38 actions, arm & OLED |
| `/patrol` | **Patrol & Explorer** | Multi-waypoint VFH patrol, autonomous dark-zone frontier explorer, live FPV PiP, 2S LiPo RTH |
| `/explore` | **Autonomous Explore** | Dedicated full-canvas frontier exploration, coverage metrics, and automatic dark-zone mapping loop |
| `/vision` | **AI Vision & Memory** | YOLO11n, YuNet/SFace Face ID, AprilTags, Spatial Memory Pro (Bento/Grid/Line + Archive), Sentry Guard |
| `/voice` | **Voice & OX Assistant** | Offline `piper-tts` + `faster-whisper`, `"Hey OX"` voice tool-calling, OpenClaw MCP bridge, 7-stage audio flow |
| `/catalog` | **Fleet BOM & SBOM** | Live Pi 5 PMIC/USB telemetry, 22-part 3D hardware twin, CycloneDX 1.6 export, safe updater & log cleaner |
| `/architect` | **Lab Architect** | 5-tier AI co-design canvas, 2D wiring + 3D assembly, auto fleet-to-architect sync, cloud-free camera hub |
| `/graph` | **Knowledge Graph** | Interactive React Flow Neo4j 5 (`G_CPDT`) visualizer and PostgreSQL 18 `pgvector` semantic search |
| `/config` | **Robot Config & Admin** | Encrypted OpenRouter key & 500+ model picker, SSH Wi-Fi/ROS 1↔2 auto-boot, storage & DB health |
| `/wiki` | **Wiki & Wizard** | 4-step Onboarding Wizard, searchable Markdown reader, 16-node React Flow Site Tree, Support FAQ |

Press `⌘K` (or `Ctrl+K`) on any page to jump directly to any workspace, room, or tool.

### OpenClaw MCP Bridge, Unified 28-Tool Registry (`PolicyGate` Airlock) & Dual-Camera Overwatch

External agents (OpenClaw, Claude Desktop, or any stdio/HTTP MCP client), the in-app Hardware/CAD Co-Pilot, and the `"Hey OX"` voice assistant share **28 unified tools** across `src/ai/tool_registry.py` (12 Hardware/CAD tools) and `src/agent/robot_tools.py` (16 Robot MCP tools: `get_robot_status`, `speak_aloud`, `run_body_action`, `capture_camera_snapshot`, `recall_spatial_memory`, `start_autonomous_explore`, `return_to_home`, `stop_robot_estop`, `scan_room_wall_3d`, `chat_as_ox`, `search_web_live`, `remember_fact`, `recall_facts`, `walk_distance`, `turn_angle`, and `get_overwatch_view`), all governed by `PolicyGate` (`src/security/policy_gate.py`) and logged to the SHA-256 hash-chained `AuditStore` (`src/db/audit_store.py`).

- **Stdio & Streamable HTTP MCP (`src/agent/mcp_bridge.py`, `POST /api/agent/mcp`):** Run `.venv/bin/python -m src.agent.mcp_bridge` with `TWINSCAN_API_URL=http://localhost:8000` (zero extra dependencies) or use the portable Docker OpenClaw profile (`docker compose --profile openclaw up -d`) with `openclaw/mcp-config.json` and `openclaw/skills/puppypi-twinscan/SKILL.md`.
- **`"Hey OX"` Voice Supercharge (`src/robot/voice_manager.py`, `src/robot/mood_sync.py`):** Sentence-level streaming `piper-tts` over a warm SSH audio pipe, expressive RGB/OLED mood sync, PostgreSQL `agent_episodic_memories`, live web search (`perplexity/sonar` via OpenRouter), and LD19-guarded `walk_distance` / `turn_angle` commands.
- **4K USB & MacBook Pro Dual-Camera Overwatch (`src/vision/overwatch_triangulator.py`, `src/bridge/mac_camera_bridge.py`):** Stream an external 4K USB webcam and/or MacBook Pro camera into the backend for 1080p YOLO11n/YuNet/AprilTag tracking and dual-ray 3D triangulation with PuppyPi's FPV camera:
  ```bash
  .venv/bin/python -m src.bridge.mac_camera_bridge --all-cameras --width 1920 --height 1080
  ```

---

## System Architecture

```mermaid
graph LR
    subgraph Hardware["Physical Hardware (Local LAN)"]
        PP["PuppyPi Pro<br>Pi 5 + LD19 + Camera + IMU"]
        WB["Pi 5 / Pi Zero 2 W<br>Workbench & Clip Harvester"]
        MB["BBC micro:bit v2.21<br>USB Serial / DAPLink"]
        LC["Local LAN Cameras<br>RTSP / MJPEG (Zero Cloud)"]
    end

    subgraph Backend["FastAPI Backend (Python 3.13, src/)"]
        RB["ROSBridge Proxy & Watchdog<br>src/api/state.py"]
        SSH["Stdlib PTY SSH Manager<br>src/robot/ssh_manager.py"]
        REC["3D Fusion & GLB Exporter<br>src/lidar/scene_reconstructor.py"]
        AUTO["Patrol & Frontier Explorer<br>src/robot/explorer_engine.py"]
        MCAP["TelemetryRecorder (.mcap)<br>src/telemetry/recorder.py"]
        PCB["PcbExporter (RS-274X / KiCad)<br>src/microbit/pcb_exporter.py"]
        AIV["YOLO11n / SFace / Piper / Whisper<br>src/vision/ & src/robot/"]
        POL["TwinScanToolRegistry (28 Tools) & PolicyGate<br>src/ai/tool_registry.py & src/security/"]
        CRIT["Multimodal Critic & RAG<br>src/microbit/ & src/data/"]
    end

    subgraph Data["Local Persistence"]
        PG["PostgreSQL 18 + pgvector<br>Rooms, AuditStore (RLS + SHA-256), .mcap & Modules"]
        N4J["Neo4j 5 Community<br>G_CPDT & Compatibility Graph"]
    end

    subgraph UI["Next.js 16 Studio (frontend/, Port 3000)"]
        MOD["StudioModules (5 Modules / 5 Presets)<br>/api/studio/modules"]
        T3D["Three.js 0.187 + Babylon.js 9<br>Dual 3D Digital Twins & CAD"]
        RF["React Flow 13<br>EDA, Audio, Bus & 19-Route Site Tree"]
        WK["Wiki Portal, .mcap Playback & /welcome"]
    end

    PP -- "WS :9090 + MJPEG :8080" --> RB
    PP -- "SSH :22" --> SSH
    WB --> SSH
    MB --> Backend
    LC --> AIV
    RB --> REC
    RB --> AUTO
    RB --> MCAP
    REC --> PG
    AUTO --> PG
    MCAP -- "Foxglove .mcap" --> PG
    PCB -- "Gerber ZIP + .kicad_pcb" --> PG
    AIV --> PG
    POL --> PG
    CRIT --> PG
    CRIT --> N4J
    Backend --> N4J
    POL -- "JIT + Traces :8000" --> UI
    Backend -- "REST + WebSocket :8000" --> UI
    UI --> MOD
    MOD --> T3D
    MOD --> RF
    MOD --> WK
```

### Technical Stack

- **Backend (`src/`, Python 3.13):** FastAPI, Uvicorn, `websockets`, `psycopg 3` + `pgvector`, `neo4j 6`, `cryptography` (Fernet key encryption), `numpy`, `scikit-learn`, `shapely`, `trimesh`, `manifold3d`, `build123d`, `opencv-python-headless`, `onnxruntime`, `zxing-cpp`, `piper-tts`, `edge-tts`, `faster-whisper`, `ffmpeg`, `espeak-ng`, and `openssh-client`. All application logic lives in modular packages under `src/` with zero code in `main.py`.
- **Frontend (`frontend/`, Node 22):** Next.js 16.4 (App Router), React 19, TypeScript 5.9, Tailwind CSS 4, `shadcn/ui` / Radix primitives, Three.js 0.187, Babylon.js 9.37, React Flow (`@xyflow/react` 13), and Lucide icons.
- **Data Layer (`docker-compose.yml`):** PostgreSQL 18 (`pgvector/pgvector:pg18`) with `halfvec(1536)` + `knowledge_chunks` (`vector(64)` HNSW), monthly range-partitioned `studio_audit_events` (RLS + SHA-256 hash chain), `pam_jit_leases`, and Neo4j 5 Community.

---

## Quick Start (3 Commands)

Requires **Docker Desktop** (or Docker Engine with Compose v2). No robot hardware is required to try the platform; it boots into the built-in room simulator automatically if no robot is reachable on LAN.

```bash
git clone https://github.com/Planet9V/twinscan-studio.git
cd twinscan-studio
cp .env.example .env
docker compose up -d --build

# Optional: include the portable OpenClaw gateway sidecar
docker compose --profile openclaw up -d --build
```

Running on **Windows 11 (WSL 2)**, a **Linux server / 2nd Raspberry Pi 5**, or **Railway** (including `pg_dump` migration from MacBook, Tailscale robot bridging, and database-encrypted `/config` secrets)? See the full [Cross-OS Docker, WSL 2 & Railway Deployment Guide](docs/DEPLOYMENT_DOCKER_AND_RAILWAY.md).

Once the four containers (`pg18`, `neo4j`, `backend`, `frontend`) report healthy:

| Service | Local URL | Notes |
| :--- | :--- | :--- |
| **Maker Showcase & Early Bird** | http://localhost:3000/welcome | 3D PuppyPi hero, React Flow pipeline, 50-spot signup |
| **4-Step Onboarding Wizard & Wiki** | http://localhost:3000/wiki | Live readiness check + tailored quick-start |
| **Mission Control Cockpit** | http://localhost:3000 | Fleet overview, live telemetry, global E-STOP |
| **FastAPI Interactive OpenAPI** | http://localhost:8000/docs | Full REST & WebSocket endpoint reference |
| **Neo4j Browser** | http://localhost:7474 | Default dev creds in `.env.example` |

> **Optional OpenRouter Key:** Vision nameplate identification and cloud-backed Lab Architect brainstorming use OpenRouter. Add `OPENROUTER_API_KEY` in `.env` or paste and test your key inside `/config` (encrypted with Fernet in PostgreSQL 18). All local LiDAR, 3D fusion, YOLO11n, Piper TTS, and Whisper STT features work offline without a key.

### First-Time User Step-Through

New to TwinScan Studio? Start at [`/wiki?tab=wizard`](http://localhost:3000/wiki?tab=wizard) (or read [00 — Introduction](docs/wiki/00-introduction.md)) to pick your role, probe your live Docker/LiDAR/robot stack, and activate the **Workspace Profile** that fits your session in one click (or switch profiles anytime from the top-bar **Modules** drawer):

| Workspace Profile | Best For | What Activates |
| :--- | :--- | :--- |
| **`Guided Starter`** | First-time makers & simulator runs | Hardware & CAD Lab (`/microbit`), Carrier PCB Fab, Drive (`/control`), `.mcap` Playback (`/playback`), and Core System |
| **`Hardware Maker`** | Pi 5 / micro:bit / CAD / PCB work (`0` robot polling) | Hardware & CAD Lab, Schematic ERC, CSG CAD, Carrier PCB Gerbers, Lab Architect (`/architect`), and Device Flasher (`/flash`) |
| **`Robot Operator`** | Live PuppyPi Pro field missions | Drive & FPV, Waypoint Patrol (`/patrol`), Autonomous Explore (`/explore`), `.mcap` Playback, Rooms 3D (`/twin`), and SLAM (`/slam`) |
| **`Spatial Scanner`** | Room scanning & multi-camera tracking | Rooms 3D (`/twin`), SLAM (`/slam`), Room Twin Studio (`/room-studio`), Overwatch (`/overwatch`), and `.mcap` Playback |
| **`Full Studio`** | Full-stack engineers & fleet admins | All 5 Studio Modules, all 19 routes, AI Vision (`/vision`), Voice & OX (`/voice`), and Neo4j Knowledge Graph (`/graph`) |

### Optional: Direct LD19 USB Bridge on macOS

Docker Desktop on macOS cannot pass `/dev/cu.usbserial-*` into Linux containers. If you plug an LD19 LiDAR directly into your Mac instead of a Raspberry Pi, run the host serial bridge:

```bash
.venv/bin/python -m src.bridge.mac_serial_bridge --ws-url ws://localhost:8000/api/lidar/ingest
```

---

## Documentation Wiki (`docs/wiki/`)

Every guide in `docs/wiki/` is traced directly to source files with line-number citations and dark-mode Mermaid diagrams, and is also readable inside the app at `/wiki?tab=docs`:

| Guide | Audience | Contents |
| :--- | :--- | :--- |
| [Wiki Index](docs/wiki/README.md) | Everyone | Reading paths by role (Maker, Operator, Admin, Developer) |
| [00 — Introduction](docs/wiki/00-introduction.md) | Newcomers | Local-first design, 6 hardware envelopes, PuppyPi Pro reference build |
| [01 — Principal-Level Guide](docs/wiki/01-onboarding-principal.md) | Senior Engineers | Core architectural insight, domain ER model, tradeoffs, reading order |
| [02 — Zero-to-Hero Path](docs/wiki/02-onboarding-zero-to-hero.md) | Contributors | Stack foundations, local setup, testing, and a 48-term robotics glossary |
| [03 — Capabilities Guide](docs/wiki/03-capabilities-guide.md) | Makers | Deep technical breakdown of all 8 platform subsystems |
| [04 — User Directions](docs/wiki/04-user-directions.md) | Operators | Step-by-step scanning, patrol, autonomous explore, E-STOP, and battery habits |
| [05 — Admin Guide](docs/wiki/05-admin-guide.md) | Fleet Admins | Docker stack, ROS 2 auto-boot, Pi 5 PMIC/USB power, stale log cleanup |
| [06 — Developer Guide](docs/wiki/06-developer-guide.md) | Developers | Backend `src/` layers, REST/WS routers, PTY SSH runner, test patterns |
| [07 — Support & Troubleshooting](docs/wiki/07-support-troubleshooting.md) | Support | Field fixes for LD19 cables, 15-char `pkill`, WonderEcho USB 2.0, `/dev/video0` |
| [08 — Site Tree](docs/wiki/08-site-tree.md) | Everyone | Every frontend route, query tab, slide-over drawer, and backend prefix |
| [Docker, WSL 2 & Railway Deployment](docs/DEPLOYMENT_DOCKER_AND_RAILWAY.md) | Operators / Cloud | macOS, Windows 11 WSL 2, `pg_dump` migration, Pi 5 server, Railway + Tailscale, DB-encrypted secrets |

---

## Local Development & Tests

```bash
# Backend test suite (272 unit/API + 30 AI/security eval tests, 0 failures)
.venv/bin/pytest -v
.venv/bin/pytest -v tests/eval_twinscan_pillars.py

# Frontend TypeScript check & production build (19 Next.js 16 App Router routes)
cd frontend && npm run typecheck && npm run build
```

---

## Early Bird Maker Founders (50 Spots)

TwinScan Studio includes a local **Early Bird Maker Founders** pass limited to the first **50 makers** at `http://localhost:3000/welcome#early-bird` (backed by an atomic PostgreSQL 18 cap in `src/db/robot_ai_store.py`). Founding makers get priority hardware profile support for custom Raspberry Pi, ESP32, and micro:bit rigs, direct access to all 19 workspaces and `.glb`/`.stl`/`.step`/`.mcap`/Gerber/CycloneDX exporters, and founding community recognition.

---

## Frequently Asked Questions

**Can I run TwinScan Studio without owning a PuppyPi or LiDAR?**
Yes. When no robot is reachable on LAN, the backend starts in simulator mode with synthetic room geometry, moving targets, and dark zones so you can explore `/twin`, `/architect`, `/graph`, and `/wiki` right away.

**Does it send my camera feeds or voice recordings to the cloud?**
No. FPV streaming, YOLO11n object detection, Face ID, Spatial Memory, `piper-tts` speech, `faster-whisper` STT, and local RTSP/MJPEG camera ingestion all run inside your local Docker containers. External API calls only happen if you explicitly trigger an OpenRouter model.

**What happens when I power-cycle a PuppyPi after switching to ROS 2?**
Switching to ROS 2 in `/config` installs `/etc/systemd/system/start_node_ros2.service`, updates Docker restart policies (`puppypi_ros2=always`, `puppypi=no`), and leaves the stock ROS 1 service intact for one-click rollback. After a reboot, the backend's ROSBridge client reconnects automatically via its 6-second silence watchdog.

---

## License

Licensed under the [Apache License 2.0](LICENSE).
