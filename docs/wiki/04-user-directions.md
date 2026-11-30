---
title: "Daily Playbooks & Operator Directions (v2.5.0)"
description: "Step-by-step daily playbooks for TwinScan Studio v2.5.0: Module/Preset switching, 5-Stage CAD & Carrier PCB Gerbers, MCAP Playback, Room Scanning, Patrol, and E-STOP safety."
category: "Playbooks"
audience: "Makers, Hardware Engineers, Robot Operators"
---

# Daily Playbooks & Operator Directions (v2.5.0)

Use these daily checklists to run **TwinScan Studio v2.5.0** smoothly—whether you are prototyping electronics with zero attached hardware or operating a live **Hiwonder PuppyPi Pro** (`2.16 cm` 3D fusion RMSE, `5.0–6.9 Hz` LD19 stream, `8.30 V` full 2S LiPo / `7.10 V` RTH, zero cloud dependency).

---

## Playbook 1: Module & Preset Switching

Switch workspaces before starting a session so unused routes stay hidden and background polling only runs when needed (`frontend/src/context/StudioModuleContext.tsx:233`).

1. Click **Studio Modules** in the top bar to open `ModuleActivatorDrawer` (`frontend/src/components/layout/ModuleActivatorDrawer.tsx:12`).
2. Pick one of the **5 One-Click Presets** (`src/api/routes_modules.py:89`, `frontend/src/config/studioModules.ts:310`):
   - **`Guided Starter` (Default):** CAD Lab, Carrier PCB Fab, Drive, Playback, and Core System.
   - **`Hardware Maker`:** Pauses all robot polling (`needsRobotPolling === false` at `frontend/src/context/StudioContext.tsx:379`) for pure `/microbit`, PCB, `/architect`, and `/flash` work.
   - **`Robot Operator`:** Enables `/control`, `/patrol`, `/explore`, `/playback`, `/twin`, and `/slam`.
   - **`Spatial Scanner`:** Focuses on `/twin`, `/slam`, `/room-studio`, `/overwatch`, and `/playback`.
   - **`Full Studio`:** Unlocks all `5` Modules, `22` Submodules, and `19` routes.
3. Need one extra tool without changing presets? Toggle any individual submodule switch (for example, `pcb_fabrication` inside `hardware_cad`)—changes persist automatically via `PUT /api/studio/modules` (`src/api/routes_modules.py:254`).

---

## Playbook 2: Hardware & CAD Lab 5-Stage Workflow -> PCB & Release `.ZIP`

Follow the `StudioStageRail` pipeline (`frontend/src/components/microbit/StudioStageRail.tsx:29`) at `/microbit` (`frontend/src/components/microbit/MicrobitLabStudio.tsx:1145`):

```mermaid
flowchart LR
  S1["1. Concept & Parts<br>Board + Catalog / Datasheet-to-Part"] --> S2["2. Wire & Verify<br>Schematic ERC (PERMIT / WARN / DENY)"]
  S2 --> S3["3. Simulate & Code<br>Rules + MicroPython / Pi 5 / ROS 2"]
  S3 --> S4["4. 3D CAD & Fit<br>Pro Case + Split-Lid + AI Visual Review"]
  S4 --> S5["5. Print & Build Pack<br>Carrier PCB Gerbers + Release .ZIP"]

  style S1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style S2 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style S3 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style S4 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style S5 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  linkStyle default stroke:#8b949e
```

1. **Stage 1 — Concept & Parts (plus Datasheet-to-Part):**
   - Select your controller (`microbit_v2`, `rpi5_16gb`, or `puppypi_pro`) and add catalog modules.
   - For an unlisted sensor, open **Datasheet-to-Part** (`handleExtractDatasheet`, `frontend/src/components/microbit/MicrobitLabStudio.tsx:737`), paste datasheet text or upload an image (`POST /api/microbit/catalog/from-datasheet`, `src/api/routes_microbit.py:833`). Untrusted text is wrapped in `<untrusted_datasheet>` delimiters (`src/microbit/multimodal_critic.py:261`), creating a mm-accurate custom part and starter driver.
2. **Stage 2 — Wire & Verify (Schematic ERC):**
   - Inspect pin assignments in `ElectronicSchematicView`. Any `3.3 V` vs `5 V` mismatch, shared exclusive pin, or I2C conflict is flagged immediately by `evaluate_interface_connection()` (`src/microbit/interface_rules.py:72`). Fix all `DENY` conflicts until Stage 2's readiness dot turns green.
3. **Stage 3 — Simulate & Code:**
   - Test trigger-action rules in the virtual workbench and generate MicroPython, Raspberry Pi 5 Python, or PuppyPi ROS 2 code (`compile_rules_to_board_code`, `src/microbit/ai_copilot.py:506`). If deploying live over USB/SSH, authorize the `PolicyGate` JIT lease in `StepUpApprovalModal` (`frontend/src/components/microbit/MicrobitLabStudio.tsx:2262`).
4. **Stage 4 — 3D CAD & Fit + AI Visual Review:**
   - Click **Build Pro Hardware Case** (`POST /api/microbit/projects/{project_id}/cad/pro-case`, `src/api/routes_microbit.py:409`) to generate a watertight shell with linked cutouts, vent grilles, and M3 brass heat-set bosses.
   - Enable **Split-Lid** (`1.6 mm` stepped tongue-and-groove base + lid) and choose your filament (`petg`, `pla_plus`, `asa`, etc.).
   - Click **AI Visual Review** (`frontend/src/components/microbit/MicrobitLabStudio.tsx:2065`, `POST /api/microbit/projects/{project_id}/copilot/visual-review`, `src/api/routes_microbit.py:807`). Apply any `ProactiveFixBanner` 1-click fixes (`auto_clear_collisions`, `enable_split_lid`, or `add_level_shifter` from `src/microbit/multimodal_critic.py:64`).
   - Export `.STEP` (`build123d` ISO CAD) or `.3MF`/`.STL` (`POST /api/microbit/projects/{project_id}/cad/export/{fmt}`, `src/api/routes_microbit.py:574`).
5. **Stage 5 — Carrier PCB, Gerbers & Maker Release `.ZIP`:**
   - In `PcbFabricationPanel` (`frontend/src/components/microbit/PcbFabricationPanel.tsx:22`), toggle `F.Cu Top`, `B.Cu Bottom`, `Silkscreen`, `Drills & Vias`, and `Edge.Cuts`, verify all JLCPCB DRC rules read `PASS`, and download **Gerbers .ZIP** (`src/microbit/pcb_exporter.py:443`) or `.kicad_pcb` (`src/microbit/pcb_exporter.py:484`).
   - Click **Export Maker Release .ZIP** (`POST /api/microbit/projects/{project_id}/prototype/export.zip`, `src/api/routes_microbit.py:659`, `src/microbit/prototype_pack.py:705`) to bundle `BOM/bom.csv`, `wire_cut_list.csv`, `firmware.py`, `ASSEMBLY_AND_BRINGUP.md`, `mounting_template_1to1.svg`, `.3MF`/`.STL`/`.STEP`, and `PCB_Fabrication/` into one archive.

---

## Playbook 3: Recording & `.mcap` Telemetry Playback (`/playback`)

1. Open `/playback` (`frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:63`).
2. **Quick verification without a robot:** Click **`Load 15s Demo Mission`** (`POST /api/telemetry/recordings/sample`, `src/api/routes_telemetry.py:60`) to generate a 150-frame (`10 Hz`) patrol recording with LiDAR points, VFH obstacle avoidance, battery curve, and `PolicyGate` audit markers (`src/telemetry/recorder.py:185`).
3. **Record a live or simulator run:** Enter an optional session name and click **`Record Live`** (`POST /api/telemetry/recordings/start`, `src/api/routes_telemetry.py:36`). Drive in `/control` or run `/patrol`, then return and click **`Stop & Save`** (`src/api/routes_telemetry.py:43`).
4. **Scrub, Inspect & Export:**
   - Use **Space** (Play/Pause) and **Left/Right Arrow** keys (`frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:147`) to step frame-by-frame across the 2D LiDAR + trajectory canvas, battery/front-clearance sparklines, and event pins.
   - Click **`Export .mcap (Foxglove)`** (`GET /api/telemetry/recordings/{session_id}/export.mcap`, `src/api/routes_telemetry.py:102`) to open in Foxglove Studio, or **`Import .mcap`** (`src/api/routes_telemetry.py:68`) to replay external `.mcap`/`.jsonl.gz` logs locally.

---

## Playbook 4: Room Scanning (`/twin`, `/slam`, `/room-studio`, `/overwatch`)

1. **Pre-Flight Check (`/catalog`):** On live PuppyPi Pro, open `/catalog` and click **`Refresh Live Pi 5 Diagnostics`** (`GET /api/robots/{id}/hardware-diagnostics`, `src/api/routes_robots.py:1670`). Confirm `EXT5V ~4.95–5.05 V`, `Throttled: 0x0`, `LD19 LiDAR: ok` (`5.0–6.9 Hz`), and `WonderEcho Pro: 0 flaps`.
2. **Orient & Capture (`/twin`):** Verify the LiDAR source bar shows `PuppyPi ROS 2` (or `Simulator`) and confirm **Rotation Offset** is `90°` (`src/api/state.py:361`) so **Front** aligns with the camera. Pick **`Balanced`** (3-frame burst) or **`Studio Ultra`** (5-frame burst + `2×` Lanczos `1280×960`, `src/lidar/composite_enhancer.py:61`), then click **`Capture Wall`** (`src/api/routes_twin.py:709`) or **`Capture 360° Room`** (`src/api/routes_twin.py:865`).
3. **Export Full Room `.glb`:** Inspect panels in Three.js or Babylon.js (`Solid`, `Translucent`, `Wireframe`) and click **`Download Full Room .glb`** (`src/api/routes_twin.py:1038`).
4. **SLAM, Photo-to-3D & Overwatch:**
   - Use `/slam` (`src/api/routes_slam.py:14`) for live ROS 2 occupancy-grid mapping and 1-click extrusion into a 3D Twin.
   - Use `/room-studio` (`src/api/routes_room_studio.py:35`) to turn photos into PBR 3D rooms and crop objects to `.glb`.
   - Use `/overwatch` (`src/api/routes_overwatch.py:24`) to calibrate multi-camera floor homographies and check GDOP triangulation coverage.

---

## Playbook 5: Patrol, Autonomous Exploration & E-STOP Safety

Before starting live motion on PuppyPi Pro, confirm at least `1.5 m × 1.5 m` of clear flat floor and verify the 2S LiPo is charged (`~8.30 V` full; start autonomous missions at `>= 7.40 V`).

1. **Waypoint Patrol (`/patrol`):** Confirm the green `LD19 LIVE` badge and 5 sector distances (`src/robot/patrol_engine.py:153`). Click waypoints on the 2D radar, set `Obstacle Clearance >= 0.45 m`, and click **`Start Patrol`**.
2. **Autonomous Explorer (`/explore` / `/patrol` Explorer tab):** Choose **`Multi-Pitch`**, set `Target Coverage %` (e.g., `80%`) and `Low-Battery RTH %` (`25%`), and place AprilTag `36h11` `#0` at the home mat (`src/robot/explorer_engine.py:170`).
3. **Emergency Stop (E-STOP):** Click the red header **E-STOP** button at any time (`POST /api/robots/{robot_id}/estop`, `src/api/routes_robots.py:1013`)—or issue any manual drive command (`src/api/routes_robots.py:1083`)—to immediately preempt active autonomy and publish zero velocity.

```mermaid
sequenceDiagram
  autonumber
  participant Op as Operator
  participant Header as EigeniaShell E-STOP Button
  participant API as POST /api/robots/{id}/estop
  participant Loops as Patrol + Explorer + Vision + Voice
  participant Gate as PolicyGate + AuditStore
  participant Pi as PuppyPi Pro (/puppy_control/velocity)

  Op->>Header: Click red E-STOP (any route)
  Header->>API: Immediate global E-STOP request
  API->>Loops: Halt Explorer, Patrol, Follow, Voice, Sentry
  API->>Gate: Set estop_active=true (blocks privileged_hw)
  Gate->>Gate: Append SHA-256 audit event
  API->>Pi: Publish (0, 0, 0) velocity + go_home neutral stance
  Pi-->>Op: Robot stops immediately
```

| Safety Rule | Verified Threshold / Behavior | Source Anchor |
| --- | --- | --- |
| **Global E-STOP** | Stops Explorer, Patrol, Vision follow, Voice, and Sentry; blocks `privileged_hw` tools in `PolicyGate` | `src/api/routes_robots.py:1013`, `src/security/policy_gate.py:58` |
| **Manual Teleop Preemption** | Manual velocity commands preempt active autonomous Patrol or Explorer before publishing | `src/api/routes_robots.py:1083` |
| **Mid-Transit LiDAR Loss** | `1.5–4.5 s` stale `/scan` holds `0 m/s` (`paused_lidar_wait`); `>4.5 s` halts safely | `src/robot/patrol_engine.py:577`, `src/robot/explorer_engine.py:584` |
| **2S LiPo Voltage & RTH** | `8.30 V` fresh (`6.4–8.4 V` scale); auto Return-to-Home at `<= 25%` (`~7.10 V`); never discharge `< 6.6 V` | `src/robot/explorer_engine.py:40` |

## References

- Module presets and `needsRobotPolling` gating (`src/api/routes_modules.py:89`, `frontend/src/context/StudioModuleContext.tsx:233`, `frontend/src/context/StudioContext.tsx:379`)
- Hardware & CAD Lab 5-stage pipeline (`frontend/src/components/microbit/StudioStageRail.tsx:29`, `frontend/src/components/microbit/MicrobitLabStudio.tsx:1145`)
- Schematic ERC (`src/microbit/interface_rules.py:72`), Visual Review & Datasheet-to-Part (`src/microbit/multimodal_critic.py:125`)
- Carrier PCB layout, RS-274X Gerbers, and Maker Release `.ZIP` (`src/microbit/pcb_exporter.py:443`, `src/microbit/prototype_pack.py:705`)
- Telemetry Playback Studio & MCAP endpoints (`frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:63`, `src/api/routes_telemetry.py:11`)
- Room reconstruction & `.glb` export (`src/api/routes_twin.py:709`, `src/api/routes_twin.py:1038`)
- E-STOP, Patrol VFH, and 2S LiPo RTH (`src/api/routes_robots.py:1013`, `src/robot/patrol_engine.py:61`, `src/robot/explorer_engine.py:40`)
