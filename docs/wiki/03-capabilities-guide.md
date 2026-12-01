---
title: "TwinScan Studio v2.6.0 Capabilities Guide"
description: "Complete v2.6.0 engineering breakdown across all 5 Studio Modules, 22 submodules, 7 Hardware Lab bases, XIAO MG24 USB/WebSerial deploy, MCAP telemetry, 3D SLAM/Room Studio, 2-layer Carrier PCB fabrication, and 28-tool PolicyGate AI."
category: "Capabilities"
audience: "Makers, Hardware Engineers, Robotics Operators, Architects"
---

# TwinScan Studio v2.6.0 Capabilities Guide

**TwinScan Studio v2.6.0** organizes `19` routes and `22` submodules into **5 Activatable Modules** (`src/api/routes_modules.py:15`, `frontend/src/config/studioModules.ts:45`). Each module solves a concrete engineering bottleneck—and stays cleanly out of your UI and polling loops until activated (`frontend/src/context/StudioModuleContext.tsx:233`).

## 5-Module Capability Matrix

| Module | Submodules & Routes | Core Backend Anchors | Verified Output / Benchmark |
| --- | --- | --- | --- |
| **1. Robot Ops & Telemetry** (`robot_ops`) | `/control`, `/patrol`, `/explore`, `/playback`, `telemetry_recorder` | `src/robot/patrol_engine.py:61`, `src/robot/explorer_engine.py:238`, `src/telemetry/recorder.py:16`, `src/telemetry/mcap_writer.py:67` | `0.5 s` dead-man switch, 5-sector VFH, `7.10 V` RTH, Foxglove `.mcap` v0 export/import |
| **2. 3D Spatial Twin & SLAM** (`spatial_twin`) | `/twin`, `/slam`, `/room-studio`, `/overwatch` | `src/lidar/composite_enhancer.py:61`, `src/lidar/scene_reconstructor.py:1043`, `src/api/routes_slam.py:14`, `src/api/routes_room_studio.py:35`, `src/api/routes_overwatch.py:24` | `2.16 cm` RMSE 5-pass fusion, `5.0–6.9 Hz` live LD19, `.glb` room export, multi-cam BEV |
| **3. Hardware, EDA & Fabrication** (`hardware_cad`) | `/microbit`, `pcb_fabrication`, `/architect`, `/flash` | `src/microbit/interface_rules.py:72`, `src/microbit/cad_kernel.py:1`, `src/microbit/pcb_exporter.py:52`, `src/microbit/prototype_pack.py:705`, `src/api/routes_flasher.py:17` | Real-time ERC, Split-Lid `.STEP`/`.3MF`/`.STL`, 2-layer RS-274X Gerbers + `.kicad_pcb`, Release `.ZIP` |
| **4. AI Vision, Voice & Knowledge** (`ai_cognition`) | `/vision`, `/voice`, `/graph` + 28-Tool Copilot | `src/vision/robot_ai_vision.py:274`, `src/robot/conversation_engine.py:1230`, `src/ai/tool_registry.py:76`, `src/microbit/multimodal_critic.py:125`, `src/data/knowledge_pipeline.py:62` | YOLO11n + YuNet/SFace, "Hey OX" offline voice, AI Visual Review, Datasheet-to-Part, Hybrid RAG |
| **5. Core System & Governance** (`core_system`) | `/`, `/catalog`, `policy_audit`, `/config`, `/wiki`, `/welcome` | `src/security/policy_gate.py:31`, `src/db/audit_store.py:27`, `src/api/routes_policy.py:60`, `src/robot/pi5_diagnostics.py:1117` | 28 PolicyGate tools, ZSP JIT leases, SHA-256 `/api/policy/audit/verify`, 22-part 3D Pi 5 BOM |

```mermaid
flowchart LR
  subgraph Mod1["1. Robot Ops & Telemetry"]
    Drive["/control (Drive & FPV)"]
    Patrol["/patrol & /explore"]
    Play["/playback (MCAP v0)"]
  end

  subgraph Mod2["2. 3D Spatial Twin & SLAM"]
    Twin["/twin (2.16 cm Fusion)"]
    Slam["/slam & /room-studio"]
    Over["/overwatch (Multi-Cam)"]
  end

  subgraph Mod3["3. Hardware, EDA & Fab"]
    Lab["/microbit (5-Stage CAD)"]
    PCB["pcb_fabrication (Gerbers)"]
    Arch["/architect & /flash"]
  end

  subgraph Mod4["4. AI & Knowledge"]
    Vis["/vision & /voice"]
    Copilot["28-Tool Copilot + Critic"]
    RAG["/graph (pgvector + Neo4j)"]
  end

  subgraph Mod5["5. Core System & PolicyGate"]
    Gate["PolicyGate + JIT Leases"]
    Audit["SHA-256 AuditStore"]
    Bom["/catalog (Pi 5 PMIC)"]
  end

  Mod1 --> Mod5
  Mod2 --> Mod5
  Mod3 --> Mod5
  Mod4 --> Mod5

  style Mod1 fill:#161b22,stroke:#30363d,color:#e6edf3
  style Mod2 fill:#161b22,stroke:#30363d,color:#e6edf3
  style Mod3 fill:#161b22,stroke:#30363d,color:#e6edf3
  style Mod4 fill:#161b22,stroke:#30363d,color:#e6edf3
  style Mod5 fill:#161b22,stroke:#30363d,color:#e6edf3
  style Drive fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Patrol fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Play fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Twin fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Slam fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Over fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Lab fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style PCB fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Arch fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Vis fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Copilot fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style RAG fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Gate fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Audit fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Bom fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  linkStyle default stroke:#8b949e
```

---

## Module 1: Robot Ops & MCAP Telemetry (`robot_ops`)

- **Live Teleop & Safety Interlocks (`/control`):** Publishes velocity and body posture commands over ROSBridge `:9090` with a `0.5 s` dead-man switch (`frontend/src/config/studioModules.ts:52`), manual preemption of autonomous loops (`src/api/routes_robots.py:1083`), and global E-STOP (`src/api/routes_robots.py:1013`).
- **5-Sector VFH Patrol & Frontier Explorer (`/patrol`, `/explore`):** `compute_vfh_avoidance` (`src/robot/patrol_engine.py:61`) steers around obstacles using live LD19 sectors (`5.0–6.9 Hz`). `AutonomousExplorerManager` (`src/robot/explorer_engine.py:238`) runs multi-pitch 3D sweeps, pauses at `0 m/s` during `1.5–4.5 s` LiDAR jitter, halts cleanly past `4.5 s`, and auto-triggers Return-to-Home when the 2S LiPo (`8.30 V` fresh) drops to `<= 25%` (`~7.10 V` via `compute_battery_pct_2s`, `src/robot/explorer_engine.py:40`), docking onto AprilTag `36h11` `#0` (`src/robot/explorer_engine.py:170`).
- **Pure-Python Foxglove `.mcap` Telemetry (`/playback`, `telemetry_recorder`):** `TelemetryRecorder` (`src/telemetry/recorder.py:16`) captures `10 Hz` snapshots (`lidar.scan`, `robot.pose`, `robot.battery`, `robot.cardinals`, `lidar.clusters`) plus discrete `PolicyGate`/E-STOP event pins into gzipped `.jsonl.gz` + `.meta.json`. `write_mcap_bytes` (`src/telemetry/mcap_writer.py:67`) writes standards-compliant MCAP v0 binary archives with IEEE CRC32 footers so files open directly in Foxglove Studio or re-import into `TelemetryPlaybackStudio` (`frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:63`) via `POST /api/telemetry/recordings/import` (`src/api/routes_telemetry.py:68`). Includes a deterministic 15-second demo patrol generator (`src/telemetry/recorder.py:185`).

---

## Module 2: 3D Spatial Twin & SLAM (`spatial_twin`)

- **5-Pass 3D Room Fusion (`/twin`):** `reconstruct_enhanced_wall_panel()` (`src/lidar/scene_reconstructor.py:1043`) and `resolve_enhance_preset()` (`src/lidar/composite_enhancer.py:61`) fuse multi-frame camera bursts, LAB CLAHE + NLM photo enhancement, 720-bin LD19 LiDAR refinement (`2.16 cm` RMSE), Flip-TTA guided depth + tangent-space PBR normal maps, and Taubin mesh smoothing. Dual Three.js and Babylon.js viewports render every wall, and `GET /api/spaces/{space_id}/reconstruct/export-room.glb` (`src/api/routes_twin.py:1038`) exports a combined glTF 2.0 room mesh.
- **Live SLAM Mapping (`/slam`):** `SlamSessionManager` (`src/api/routes_slam.py:12`) runs ROS 2 occupancy-grid SLAM, saves floor maps to PostgreSQL 18, and extrudes 2D maps into 3D `.glb` room twins (`src/api/routes_slam.py:42`).
- **Room Twin Studio (`/room-studio`):** Turns multi-angle room photos into PBR 3D rooms with AI object boxing (`parse_room_photo_objects`), local depth-to-`.glb` cropping (`generate_local_depth_glb`), physics placement (`compute_physics_placement`), and Next-Best-View guidance (`src/api/routes_room_studio.py:22`).
- **Multi-Camera Overwatch (`/overwatch`):** `OverwatchCameraManager` (`src/api/routes_overwatch.py:15`) fuses WebRTC/USB and Raspberry Pi 5 4K cameras onto a metric floor bird's-eye view (BEV) stage with homography/AprilTag calibration and live Geometric Dilution of Precision (GDOP) placement guidance.

---

## Module 3: Hardware, EDA, CSG CAD & Carrier PCB Fab (`hardware_cad`)

- **5-Stage Hardware & CAD Lab (`/microbit`) Across 7 Hardware Bases:** `StudioStageRail` (`frontend/src/components/microbit/StudioStageRail.tsx:29`) guides you through **1. Concept & Parts**, **2. Wire & Verify**, **3. Simulate & Code**, **4. 3D CAD & Fit**, and **5. Print & Build Pack** across **Seeed Studio XIAO MG24 Sense** (`21×17.8 mm`, Arduino C++ / PlatformIO `.zip` / WebSerial + `src/bridge/mac_xiao_bridge.py`), **BBC micro:bit v2.2**, **Raspberry Pi 5**, **Raspberry Pi 4 Model B**, **PuppyPi Pro + LD19 LiDAR**, **Raspberry Pi Zero 2 W**, and **Universal 40-Pin Linux Pi SBC**—with multi-target deployment (`usb_arduino`, `usb_micropython`, `ssh_python`, `ssh_ros2`) guarded by `PolicyGate` and E-STOP.
- **Real-Time Electrical Rule Check (ERC):** `evaluate_interface_connection` (`src/microbit/interface_rules.py:72`) validates pin voltage compatibility (`3.3 V` vs `5 V`), bus protocol matching (`I2C`, `PWM`, `UART`, `SPI`), and exclusive pin conflicts before code or CAD generation, returning `permit`, `warn`, or `deny` with pin alternatives.
- **Watertight CSG CAD + Split-Lid `.STEP` / `.3MF` (`src/microbit/cad_kernel.py:1`):** Evaluates chronological `join`/`cut`/`intersect` feature trees with `manifold3d`, `trimesh`, and `build123d` ISO `.STEP` export (`src/api/routes_microbit.py:574`), including `1.6 mm` stepped tongue-and-groove Split-Lid base+lid export, M3 brass heat-set bosses, material shrinkage compensation, and `check_cad_collisions` / `auto_clear_cad_collisions` (`src/api/routes_microbit.py:724`, `src/api/routes_microbit.py:739`).
- **2-Layer Carrier PCB, RS-274X Gerbers & KiCad Export (`pcb_fabrication`):** `generate_carrier_pcb_layout()` (`src/microbit/pcb_exporter.py:52`) places host header `J1`, module JST headers `J2..Jn`, and 4 corner M3 mounting holes aligned to the enclosure footprint, then runs an orthogonal Manhattan 2-layer router (`F.Cu` horizontal, `B.Cu` vertical, `0.6 mm` vias). `export_gerbers_zip()` (`src/microbit/pcb_exporter.py:443`) outputs JLCPCB-ready `.gtl`, `.gbl`, `.gts`, `.gbs`, `.gto`, `.gbo`, `.gko`, Excellon `.drl`, `bom_jlcpcb.csv`, and `cpl_jlcpcb.csv`; `export_kicad_pcb()` (`src/microbit/pcb_exporter.py:484`) outputs an editable KiCad 8/9 `.kicad_pcb` file—all previewed interactively in `PcbFabricationPanel` (`frontend/src/components/microbit/PcbFabricationPanel.tsx:22`).
- **Maker Release `.ZIP`, Lab Architect & Flasher:** `build_prototype_release_zip()` (`src/microbit/prototype_pack.py:705`) bundles `BOM/bom.csv`, `Electronics/wire_cut_list.csv`, `firmware.py`, `ASSEMBLY_AND_BRINGUP.md`, `1:1 .SVG` drill template, `.3MF`/`.STL`/`.STEP` enclosure parts, and `PCB_Fabrication/` Gerbers + `.kicad_pcb`. Lab Architect (`/architect`, `src/ai/lab_architect.py:551`) co-designs multi-board systems, and Device Flasher (`/flash`, `src/api/routes_flasher.py:17`) provisions Pi OS, ROS 2, ESP32, and micro:bit media while blocking internal disks (`is_internal` filter at `src/api/routes_flasher.py:34`).

---

## Module 4: AI Vision, Voice, 28-Tool Copilot & Hybrid RAG (`ai_cognition`)

- **Local AI Vision & Voice (`/vision`, `/voice`):** `RobotAiVisionEngine` (`src/vision/robot_ai_vision.py:274`) runs local ONNX models (`YOLO11n`, `YuNet`, `SFace`, `TrackerMIL`, `AprilTag`) with `pgvector` Spatial Memory Pro; `RobotConversationManager` (`src/robot/conversation_engine.py:1230`) pairs Faster-Whisper `"Hey OX"` wake detection with offline Piper TTS on WonderEcho Pro (`src/robot/voice_manager.py:781`).
- **28-Tool `TwinScanToolRegistry` (`src/ai/tool_registry.py:76`):** Unifies `12` Hardware/CAD tools (`add_part`, `wire_pin`, `move_part`, `remove_part`, `build_pro_case`, `add_cad_feature`, `toggle_split_lid`, `set_material`, `check_collisions`, `auto_clear_collisions`, `create_custom_part`, `request_deploy`) with `16` Robot MCP tools (`src/agent/robot_tools.py:68`).
- **AI Visual Review & Sandboxed Datasheet-to-Part (`src/microbit/multimodal_critic.py:125`):** `run_visual_layout_critic()` inspects live Three.js viewport snapshots alongside deterministic CAD collision, ERC, DFM overhang, and regulator checks—surfacing 1-click fixes in `ProactiveFixBanner` (`frontend/src/components/microbit/MicrobitLabStudio.tsx:2100`). `extract_component_from_datasheet()` (`src/microbit/multimodal_critic.py:248`) wraps untrusted datasheet text inside `<untrusted_datasheet>` delimiters via `wrap_untrusted_text()` (`src/security/policy_gate.py:22`) before synthesizing a custom mm-accurate part and starter driver.
- **Hybrid `pgvector` + Neo4j 5 RAG (`/graph`):** `build_silver_knowledge_records()` (`src/data/knowledge_pipeline.py:62`) indexes boards, accessories, 3D materials, and saved enclosures using deterministic 64-D L2-normalized embeddings (`compute_feature_embedding`, `src/data/knowledge_pipeline.py:34`) alongside `Neo4jKnowledgeGraphStore` (`src/graph/neo4j_store.py:184`) and `sync_compatibility_graph()` (`src/data/knowledge_pipeline.py:387`).

---

## Module 5: Core System & Governance (`core_system`)

- **Always-Active Control Plane (`/`, `/catalog`, `/config`, `/wiki`, `/welcome`):** Provides Mission Control, live 22-component Pi 5 PMIC/USB diagnostics (`collect_pi5_hardware_diagnostics`, `src/robot/pi5_diagnostics.py:1117`), Fernet-encrypted OpenRouter settings, and the onboarding wizard.
- **`PolicyGate` Airlock, JIT Leases & SHA-256 `AuditStore` (`policy_audit`):** Every tool call passes through `PolicyGate.evaluate()` (`src/security/policy_gate.py:37`), which enforces:
  1. Absolute physical `E-STOP` precedence (blocks `privileged_hw` tools when active).
  2. Deterministic electrical ERC blocking (`deny` on voltage/bus violations).
  3. Zero-Standing-Privilege (ZSP) ephemeral JIT leases (`StepUpApprovalModal` -> `POST /api/policy/leases`, `src/api/routes_policy.py:68`) before privileged hardware actuation or deployment.
  4. Tamper-evident SHA-256 hash-chained `AuditStoreProtocol` logging (`_compute_event_hash`, `src/db/audit_store.py:27`) verifiable end-to-end via `GET /api/policy/audit/verify` (`src/api/routes_policy.py:129`).

```mermaid
sequenceDiagram
  autonumber
  participant Agent as AI Copilot / MCP Caller
  participant Reg as TwinScanToolRegistry (28 Tools)
  participant Gate as PolicyGate.evaluate()
  participant Modal as StepUpApprovalModal (Operator)
  participant Ledger as AuditStore (SHA-256 Chain)

  Agent->>Reg: Invoke tool (e.g. request_deploy or build_pro_case)
  Reg->>Gate: evaluate(tool_name, risk_tier, electrical_verdict, estop_active)
  alt estop_active OR ERC conflict
    Gate->>Ledger: append_event(decision="deny", prev_hash -> event_hash)
    Gate-->>Agent: Blocked cleanly with engineering reason
  else risk_tier == "privileged_hw" AND no active JIT lease
    Gate->>Ledger: append_event(decision="step_up")
    Gate-->>Modal: Prompt operator for time-boxed JIT Lease
    Modal->>Ledger: POST /api/policy/leases (60-3600s)
  else permitted (read / mutate_sim / valid lease)
    Gate->>Ledger: append_event(decision="permit" or "warn")
    Gate-->>Reg: Execute handler and return AgentTraceCard trace
  end
```

## References

- Activatable Module & Preset catalog (`src/api/routes_modules.py:15`, `frontend/src/config/studioModules.ts:45`)
- Pure-Python Foxglove MCAP v0 writer/reader (`src/telemetry/mcap_writer.py:67`) and `TelemetryRecorder` (`src/telemetry/recorder.py:16`)
- 5-Pass 3D reconstruction (`src/lidar/scene_reconstructor.py:1043`) and `composite_enhancer` (`src/lidar/composite_enhancer.py:61`)
- CSG CAD kernel (`src/microbit/cad_kernel.py:1`), Carrier PCB exporter (`src/microbit/pcb_exporter.py:52`), and Release ZIP (`src/microbit/prototype_pack.py:705`)
- 28-Tool `TwinScanToolRegistry` (`src/ai/tool_registry.py:76`) and `ROBOT_TOOL_SPECS` (`src/agent/robot_tools.py:68`)
- Multimodal Visual Critic & Datasheet-to-Part (`src/microbit/multimodal_critic.py:125`)
- `PolicyGate` airlock (`src/security/policy_gate.py:31`), `AuditStore` (`src/db/audit_store.py:27`), and Policy API (`src/api/routes_policy.py:60`)
- Hybrid `pgvector` + Neo4j 5 RAG (`src/data/knowledge_pipeline.py:62`, `src/graph/neo4j_store.py:184`)
