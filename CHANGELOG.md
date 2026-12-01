# Changelog

All notable changes to **Eigenia // TwinScan Studio** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.6.0] - 2026-11-30

### Added
- **7 Hardware Lab Starting Bases (`src/microbit/catalog.py`, `interface_rules.py`, `prototype_pack.py`, `ai_copilot.py`):**
  - Added full hardware, ERC, mechanical STL/CAD/PCB specs, and AI rule compilation for **Seeed Studio XIAO MG24 Sense** (`xiao_mg24_sense`, `21×17.8 mm`, `VID 0x2886 / PID 0x0062`, Arduino C++ `.ino`, `D4`/`D5` I2C + `D10` PWM), **Raspberry Pi 4 Model B** (`rpi4_8gb`), **Raspberry Pi Zero 2 W** (`rpi_zero2w`), and **Universal 40-Pin Linux Pi SBC** (`universal_pi`) alongside `microbit_v2`, `rpi5_16gb`, and `puppypi_pro`.
  - Removed the 3-board restriction in `src/microbit/project_store.py` so users can create, save, and reload separate projects per hardware basis while attaching any catalog or custom components.
- **Multi-Target Deploy & macOS XIAO MG24 USB Bridge (`src/microbit/bridge.py`, `src/bridge/mac_xiao_bridge.py`, `src/api/routes_microbit.py`):**
  - Replaced single micro:bit-only deploy with board-aware dispatch across `usb_arduino`, `usb_micropython`, `ssh_python`, and `ssh_ros2` guarded by `PolicyGate` and global E-STOP (HTTP `423`).
  - Added `GET /api/microbit/projects/{id}/firmware/platformio.zip`, `POST /api/microbit/hardware/xiao-heartbeat`, `GET /api/microbit/hardware/xiao-live`, and `src/bridge/mac_xiao_bridge.py` for auto-detecting `/dev/cu.usbmodem*` (`0x2886:0x0062`) on macOS.
- **3D PBR Boards, Project Basis Picker & WebSerial UI (`frontend/src/components/microbit/`):**
  - Expanded `PbrHardwareFactory.ts` and `Microbit3DCanvas.tsx` with 1:1 mm 3D meshes and pin alignment for XIAO MG24 Sense, Pi Zero 2 W, Pi 4B, and Universal 40-Pin Pi.
  - Upgraded `MicrobitLabStudio.tsx` with a 7-board top switcher, Hardware Basis Picker modal, inline WebSerial monitor (`0x2886:0x0062` @ 115200 baud), `PlatformIO .zip` download, and board-specific deploy labels.

## [2.5.0] - 2026-11-29

### Added
- **Pillar 1 — Activatable Modular Shell (`GET/PUT /api/studio/modules`, `POST /api/studio/modules/preset`):**
  - Grouped all 19 routes and feature panels into **5 toggleable Modules + 22 Submodules** (`Robot Ops & Telemetry`, `3D Spatial Twin & SLAM`, `Hardware, EDA & Fabrication`, `AI Vision, Voice & Knowledge`, `Core System & Governance`) in `src/api/routes_modules.py` and `frontend/src/config/studioModules.ts`.
  - Added 5 one-click Workspace Profiles (`Guided Starter` default, `Hardware Maker`, `Robot Operator`, `Spatial Scanner`, `Full Studio`), `ModuleActivatorDrawer`, `ModuleGate`, dynamic `CommandPalette`, and `StudioContext` background robotics poller gating when `Robot Ops` / `Spatial` are inactive.
  - Renamed `/microbit` menu label to **"Hardware & CAD Lab"**.
- **Pillar 2 — Telemetry Session Recorder & Pure-Python Foxglove `.mcap` Playback (`/playback`):**
  - Built zero-dependency MCAP v0 writer/reader (`src/telemetry/mcap_writer.py`) and session recorder (`src/telemetry/recorder.py`) wired into `TwinScanRuntimeState.process_scan` (`src/api/state.py`).
  - Added `/api/telemetry/*` REST API (`src/api/routes_telemetry.py`) with live start/stop recording, 15s deterministic demo mission generator, `.mcap` export/import, and synchronized 2D LiDAR + multi-channel sparkline + `PolicyGate` event playback cockpit at `/playback`.
- **Pillar 3 — 2-Layer Carrier PCB Auto-Router, RS-274X Gerbers & KiCad Export:**
  - Built `src/microbit/pcb_exporter.py` with automatic carrier footprint placement, 2-layer orthogonal Manhattan router (`F.Cu`/`B.Cu` + vias), deterministic JLCPCB DRC, RS-274X Gerber + Excellon NC drill `.zip` (`bom_jlcpcb.csv`, `cpl_jlcpcb.csv`), and editable KiCad `.kicad_pcb` export.
  - Added `/api/microbit/projects/{id}/pcb/{layout,gerbers.zip,kicad}`, bundled `PCB_Fabrication/` into the Maker Release `.ZIP`, and added interactive 2D layer viewer `PcbFabricationPanel.tsx` gated by the `pcb_fabrication` submodule.

## [2.4.0] - 2026-11-29

### Added
- **Pillar 1 — Unified AI `TwinScanToolRegistry` (`src/ai/tool_registry.py`):**
  - 12 Hardware/CAD OpenRouter tools plus metadata bridges for all 16 `ROBOT_TOOL_SPECS`.
  - Upgraded `src/microbit/ai_copilot.py` with a bounded 6-step tool-calling loop, 6-turn rolling `chat_history`, live `position_mm`/`rotation_deg` preservation, and CAD/power/collision/RAG context injection.
- **Pillar 2 — `PolicyGate` Airlock, JIT Leases & Hash-Chained `AuditStore`:**
  - Added `src/security/policy_gate.py` (`read` | `mutate_sim` | `privileged_hw`, verdicts `permit` | `warn` | `step_up` | `deny`, E-STOP override, ERC validation, `wrap_untrusted_text` prompt-injection firewall).
  - Added `src/db/audit_store.py` (`InMemoryAuditStore` and `PostgresAuditStore` with monthly range-partitioned `studio_audit_events`, Postgres RLS, `prev_hash`/`event_hash` SHA-256 chain, and `pam_jit_leases`).
  - Mounted `/api/policy/{tools,leases,audit,audit/verify}` in `src/api/routes_policy.py` and wired `tool_trace`/`pending_approvals` on `POST /api/microbit/projects/{id}/chat`.
- **Pillar 3 — Shared Copilot UI, Multimodal Vision Critic & Datasheet-to-Part:**
  - Added `src/microbit/multimodal_critic.py` (`POST /api/microbit/projects/{id}/copilot/visual-review`) and `POST /api/microbit/catalog/from-datasheet`.
  - Added `frontend/src/lib/policyApi.ts`, `frontend/src/hooks/useCopilotAgent.ts`, and shared UI components (`AgentTraceCard`, `StepUpApprovalModal`, `ProactiveFixBanner`, `StudioFlowShell`) integrated into `MicrobitLabStudio.tsx`, `TopologyFlowCanvas.tsx`, and `ComponentToolbar.tsx`.
- **Pillar 4 — Hybrid `pgvector` + Neo4j RAG & Eval Harness:**
  - Added `src/data/knowledge_pipeline.py` (Bronze->Silver->Gold pipeline, `InMemoryKnowledgeStore`, `PostgresKnowledgeStore` HNSW `vector(64)` + RLS, `sync_compatibility_graph`) and `/api/policy/knowledge/{search,reindex}`.
  - Added `tests/eval_twinscan_pillars.py` (30 tests covering 40 golden and red-team security/ERC/CAD/RAG scenarios).

### Fixed
- Preserved `rotation_deg` on oriented components in `check_cad_collisions` and `auto_clear_cad_collisions` pockets (`src/microbit/cad_kernel.py`).
- Permitted `power` category modules on power rails (`3V`/`5V`) and dual USB/I2C modules on `USB_AI`/`USB0` in `src/microbit/interface_rules.py`.
- Safe `default_nozzle_mm` lookup in printer profile indexing (`src/data/knowledge_pipeline.py`).

## [2.3.0] - 2026-11-28

### Added
- **5-Stage Guided Pipeline Rail & Unified 4-Tab Workbench (`/microbit`):**
  - Glassmorphic `StudioStageRail` (`1. Concept & Parts` → `2. Wire & Verify` → `3. Simulate & Code` → `4. 3D CAD & Fit` → `5. Print & Build Pack`) with live readiness status dots that synchronizes both the 3D Viewport Mode and the 4-Tab Bottom Workbench (`CAD Studio`, `Sim & Serial`, `Code, Pins & Deploy`, `Prototype Pack`).
  - Floating viewport HUD alert pills for 3D collisions (`Auto-Clear`) and stale enclosures (`Rebuild Case`).
- **Interactive 3D Point-to-Point Caliper (`I`) & Parametric Port Auto-Tracking:**
  - Click-to-measure 3D caliper inside `Microbit3DCanvas` (`Dist`, `ΔX`, `ΔY`, `ΔZ` in mm) with glowing endpoint markers and keyboard shortcut `I`.
  - Moving an attached sensor/module automatically shifts any CAD cutout feature tagged with `linked_attachment_id`.
- **Manufacturing-Grade CAD & Export Upgrades:**
  - **ISO-10303-21 `.STEP` BREP Export** via `build123d` (`POST /api/microbit/projects/{id}/cad/export/step` and bundled `3D_Printing/enclosure.step` in Release `.ZIP`).
  - **Stepped Tongue-and-Groove Split-Lid + M3 Countersunk Holes:** 1.6 mm interlocking mating registration lip with material-aware clearance and countersunk M3 fastener bores above `heat_set_boss` features, exported as separate `3D_Printing/enclosure_base.stl` and `3D_Printing/enclosure_lid.stl` (lid flipped flat).
  - **True 1:1 Printable `.SVG` Mounting & Drill Template** (`GET /api/microbit/projects/{id}/prototype/template.svg` and bundled `Documentation/mounting_template_1to1.svg`) with board/module outlines, hole crosshairs, and 50 mm calibration scale bar.
- **Power & Battery Catalog + Runtime Estimator:**
  - Added 4 power modules (`lipo_2s_1000`, `battery_18650_holder`, `aaa_2x_pack`, `usbc_pd_5v_breakout`) under the `Power & Battery` category with live typical/peak battery runtime estimation (85% usable capacity) in Tab 4 and `ASSEMBLY_AND_BRINGUP.md`.
- **Multi-Board Rule Compiler:**
  - `compile_rules_to_board_code` compiles simulation rules to MicroPython (`microbit_v2`), Python 3 `gpiozero` + `smbus2` (`rpi5_16gb`), or ROS 2 Humble `rclpy` Node (`puppypi_pro`).

### Changed
- Added `build123d>=0.8.0,<1.0.0` to `requirements.txt` for parametric BREP `.STEP` export.
- Bumped backend FastAPI and frontend Next.js package versions from `2.2.0` to `2.3.0`.
- Expanded automated test suite to `255` passing `pytest` tests (`0` failures).

## [2.2.0] - 2026-11-28

### Added
- **Full-Bleed 4-Mode Engineering CAD & 3D-Printing Studio (`/microbit`):**
  - Collapsible Left & Right docks (`PanelLeftClose`/`PanelRightClose`) expanding the Three.js `r187` viewport to full width (`h-[540px]`), plus an interactive **CAD ViewCube (`ViewHelper`)**, **Undo / Redo stack (`Cmd+Z` / `Cmd+Shift+Z`, 40 snapshots)**, and **3D Section-Cut Plane (`OFF | X | Y | Z` + mm slider)**.
  - **4th Viewport Mode: `4. Print Plate`** rendering the real selected 3D printer build bed (`Bambu X1C`, `A1 Mini`, `Prusa MK4S`, `Voron 2.4`, `Formlabs Form 4`) and build-volume wireframe cage.
  - **Split-Body Base + Mating Lid** (`split_lid_enabled`, `split_z_mm`, `lid_explode_mm`) that automatically lays the base and flipped lid flat side-by-side on the Print Plate for support-free 3D printing.
  - **Overhang Heatmap** painting faces steeper than the selected material's `max_overhang_deg` directly in crimson on the live `.GLB` solid.
  - **Real 3D Boolean Collision / Interference Detection (`hardware ^ enclosure`)** via `manifold3d` with crimson wireframe alerts and **1-Click Auto-Clear** carving material-tolerance clearance pockets.
  - **Direct 3D Dragging of CAD `CUT` / `JOIN` / `INTERSECT` Tool Features** on the workbench plane with magnetic grid snap.
  - **Photo → 3D Emboss (`JOIN`) / Deboss (`CUT`)** relief generator directly inside the CSG Feature Tree.
  - **Custom Component Builder (`+ Custom Part`)** persisting user-defined sensors, actuators, displays, and PCBs (mm dimensions, voltage, peak mA, cost, protocol, color) to `data/custom_components.json`.
  - **Engineering Concept → 3D-Printed Prototype Pipeline (`Tab 4: Prototype Pack`):** Live Power Budget + 125% PSU headroom + regulator overload guard, unified Electronics + Brass Inserts + SHCS Screws + Filament BOM (`.csv`), 3D Wire Cut List (mm + AWG), 4-Gate Readiness & Stale-Enclosure Impact Alerts, and 1-Click Maker Release `.ZIP` Package.
  - **AI Co-Pilot CSG CLI:** Added `/procase`, `/split-lid`, `/material <id>`, `/check-collisions`, and `/pack`.
  - **Virtual Sensor Workbench, Pin-State Logic Analyzer & Live USB Serial Telemetry Plotter:** Interactive Temp, Humidity, Ultrasonic cm, Light, and Servo PWM sliders driving live 3D actuators, real-time pin logic badges, 3-channel SVG telemetry sparklines, and `/dev/ttyACM0` serial console.

### Changed
- Added `manifold3d>=3.0.0,<4.0.0` to `requirements.txt` for guaranteed-watertight solid CSG boolean operations and pure-stdlib 3MF Core Spec v1.2.3 export.
- Removed unused legacy `EnclosureModelingPanel.tsx` in favor of the unified `CadStudioPanel.tsx`.

## [2.1.0] - 2026-11-28

### Added
- **Universal Multi-Board 3D Hardware Lab & AI Co-Pilot (`/microbit`)**
  - Switchable Three.js `r187` 3D digital twin workbench supporting **BBC micro:bit v2.2**, **Raspberry Pi 5 16 GB**, and **Hiwonder PuppyPi Pro (+ LD19 LiDAR & WonderEcho AI Box)**.
  - Drag-and-drop **Hiwonder Sensor & Component Library**: Temp & Humidity v1.1 (`AHT10` I2C `0x38`), Touch Sensor (`TTP223`), Glowing Ultrasonic v5.6 (`I2C 0x77`), 8×16 LED Matrix (`TM1640`), LD19 360° LiDAR, WonderEcho Pro AI Box, and 3.3V↔5V I2C Level Shifter with live electrical safety notices.
  - Interactive 3D browser simulator with clickable buttons, touch logo, sensor controls, Web Audio speaker synthesis, and Web Speech TTS.
  - Built-in **OpenRouter AI Co-Pilot** chat that builds/updates 3D wiring & behavior code in real time before 1-click deployment to physical hardware over USB/SSH.
- **Standalone Compositional Room Twin Studio (`/room-studio`)**
  - Full-bleed Three.js `r187` glassmorphic viewport for multi-photo wall stitching, OpenRouter Vision scene-graph object detection & interactive boxing, Photo-to-3D `.glb` synthesis (`local_depth3d`, `fal-ai/trellis-2`, `fal-ai/hunyuan-3d/v3.1/pro/image-to-3d`, `tripo3d`), `TransformControls`, 3DGS/PLY/GLB import/export, and AI Next-Best-View Ghost Camera Capture Coach.
- **Dedicated SLAM Mapping Studio (`/slam`)**
  - Live ROS 2 Humble Occupancy-Grid SLAM controller (`hiwonder_slam` / `slam_toolbox`) for PuppyPi Pro's LD19 360° LiDAR with live occupancy canvas, mapped area (`m²`) telemetry, and 1-click **Export → 3D Digital Twin** (extruded 3D `.glb` walls + Room Studio project).
- **Overwatch Multi-Camera Stage, Pi 5 4K Puller & Self-Calibration (`/overwatch`)**
  - Spotlight Main+Mini, Grid, and Map Focus stage modes with `localStorage`-persisted collapse/hide controls.
  - `RemoteOverwatchPullerManager` and `FleetCameraDiscovery` for automatic Raspberry Pi 5 4K USB webcam (`eigenia-pi5-cam.service`) ingestion.
  - 4-tab Guided Self-Calibration Wizard with built-in Calibration Guide.
- **Universal Multi-Platform Device Flasher (`/flash`) & Auto Fleet-to-Architect Sync (`/architect`)**
  - Unified flashing workflows for Raspberry Pi OS, ROS 2, MicroPython, ESP32/ESPHome, and BBC micro:bit.
  - Automatic synchronization of discovered LAN fleet devices and USB peripherals into Lab Architect.
- **Mission Control Landing Page (`/`)**
  - Added `v2.1.0` release badge, **What's New in v2.1 — Featured Studios** 4-card spotlight strip, and expanded 10-tile Core Operations grid covering all 18 studio routes.

### Changed
- Upgraded sidebar navigation with grouped sections, favorites pinning, and DNN concurrency locking.
- Persisted cleared patrol waypoints and added dedicated `/explore` route alias.
- Bumped backend FastAPI and frontend Next.js package versions from `2.0.0` to `2.1.0`.
- Expanded automated test suite from `199` to `220` passing `pytest` tests.

## [2.0.0] - 2026-11-26

### Added
- Initial public release of **Eigenia // TwinScan Studio** with Tactical Multi-Camera Overwatch, Real-Room 3D Reconstruction (Three.js + Babylon.js 9 PBR), Autonomous Waypoint Patrol & Frontier Explorer with low-battery RTH, Lab Architect Hardware Co-Design, Live ROS 1 / ROS 2 Teleop, Fleet BOM/SBOM, Knowledge Graph, Voice/OX Assistant, and 4-Step Onboarding Wizard.
