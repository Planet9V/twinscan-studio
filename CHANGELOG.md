# Changelog

All notable changes to **Eigenia // TwinScan Studio** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
