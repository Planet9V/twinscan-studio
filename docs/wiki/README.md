---
title: "TwinScan Studio v2.5.0 Master Wiki"
description: "Master documentation index and role-based reading paths for TwinScan Studio v2.5.0 — 5 activatable modules, 22 submodules, 5 presets, 19 routes, and 28 PolicyGate tools."
category: "Overview"
audience: "All Users, Makers, Robot Operators, Fleet Admins, Contributors"
---

# TwinScan Studio v2.5.0 — Master Wiki Index

**TwinScan Studio v2.5.0** is a local-first Docker workbench (`docker-compose.yml:1`) that replaces fragmented SSH terminals, RViz windows, cloud telemetry SaaS, and separate CAD/EDA tools with one browser studio (`src/app/factory.py:179`). You get live ROS 2 robot control, Foxglove-compatible `.mcap` playback (`src/api/routes_telemetry.py:11`), `2.16 cm` RMSE 3D room reconstruction (`src/lidar/scene_reconstructor.py:1043`), and an end-to-end 3D Hardware/CAD + 2-layer Carrier PCB workbench (`src/microbit/pcb_exporter.py:52`)—all running locally with zero cloud dependency.

## v2.5.0 Platform Snapshot

| Metric | Verified v2.5.0 Value | Code & Test Anchor |
| --- | --- | --- |
| **Activatable Workspace** | `5` Modules · `22` Submodules · `5` Presets · `19` Routes | `src/api/routes_modules.py:15`, `frontend/src/config/studioModules.ts:45` |
| **Policy-Gated AI Tools** | `28` Unified Tools (`12` Hardware/CAD + `16` Robot MCP) | `src/ai/tool_registry.py:76`, `src/agent/robot_tools.py:68` |
| **Telemetry & Fabrication** | Pure-Python `.mcap` v0 + RS-274X Gerbers & `.kicad_pcb` | `src/telemetry/mcap_writer.py:67`, `src/microbit/pcb_exporter.py:443` |
| **Verified PuppyPi Pro Rig** | `2.16 cm` 3D RMSE · `5.0–6.9 Hz` LD19 · `8.30 V` full / `7.10 V` RTH | `src/lidar/composite_enhancer.py:61`, `src/robot/explorer_engine.py:40` |
| **Automated Quality Gate** | `302` Passing (`272` `pytest` unit/API + `30` AI/security evals) | `.agents/product-marketing-context.md:106` |

## Documentation Map & Role-Based Reading Paths

Choose the path that matches your job today. You do not need physical robot hardware to start; TwinScan boots into simulator and zero-hardware CAD modes automatically (`src/app/factory.py:131`).

| Guide | File | Best For | What You Will Accomplish |
| --- | --- | --- | --- |
| **1. First-Time Introduction** | [00-introduction.md](./00-introduction.md) | First-Time Users | Learn the 5 Modules + 5 Presets, pause unneeded polling, and finish your First 15 Minutes (Maker or Operator) |
| **2. Principal Architecture** | [01-onboarding-principal.md](./01-onboarding-principal.md) | Principal Engineers | Inspect offloading architecture, ER/system boundaries, and engineering tradeoffs |
| **3. Zero-to-Hero Path** | [02-onboarding-zero-to-hero.md](./02-onboarding-zero-to-hero.md) | Newcomers & Students | Build Python, TypeScript, ROS 2, Three.js, and React Flow foundations with a 45+ term glossary |
| **4. v2.5.0 Capabilities Guide** | [03-capabilities-guide.md](./03-capabilities-guide.md) | Makers, Architects, Ops | Trace every capability across all 5 Modules, 28 PolicyGate tools, Hybrid RAG, and 2-Layer PCB fab |
| **5. Daily Playbooks** | [04-user-directions.md](./04-user-directions.md) | Daily Makers & Operators | Follow step-by-step checklists for CAD/PCB release packs, `.mcap` playback, room scans, patrol, and E-STOP |
| **6. Fleet & Lab Admin** | [05-admin-guide.md](./05-admin-guide.md) | Fleet & Lab Admins | Deploy Docker Compose, PostgreSQL 18 `pgvector`, Neo4j 5, ROS 2 `systemd` auto-boot, and log cleanup |
| **7. Developer Guide** | [06-developer-guide.md](./06-developer-guide.md) | Contributors | Navigate FastAPI routers, `src/` services, `frontend/src/` state, and `pytest` conventions |
| **8. Field Troubleshooting** | [07-support-troubleshooting.md](./07-support-troubleshooting.md) | On-Call & Support | Resolve LD19 charge-only cables, WonderEcho USB `1-2` flaps, ROSBridge drops, and udev rules |
| **9. Complete Site Tree** | [08-site-tree.md](./08-site-tree.md) | QA, UX, Developers | Map all 19 Next.js routes, `Cmd+K` palette commands, and REST/WebSocket prefixes |

```mermaid
flowchart LR
  Start["Start Here<br>00-introduction.md"] --> FirstTime["First-Time User<br>First 15 Minutes Path"]
  Start --> Maker["Maker / Hardware Engineer<br>04-user-directions.md (CAD & PCB)"]
  Start --> Operator["Robot Operator<br>04-user-directions.md (Patrol & MCAP)"]
  Start --> Admin["Fleet Admin<br>05-admin-guide.md"]
  Start --> Dev["Developer<br>01-onboarding-principal.md"]

  FirstTime --> Caps["03-capabilities-guide.md<br>(All 5 Modules)"]
  Maker --> Caps
  Operator --> Caps
  Operator --> Support["07-support-troubleshooting.md"]
  Admin --> Support
  Dev --> Zero["02-onboarding-zero-to-hero.md"]
  Dev --> DevGuide["06-developer-guide.md"]
  DevGuide --> Tree["08-site-tree.md"]

  style Start fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style FirstTime fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Maker fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Operator fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Admin fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Dev fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Caps fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Support fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Zero fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style DevGuide fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style Tree fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  linkStyle default stroke:#8b949e
```

## Runtime & PolicyGate Architecture At A Glance

Every user action and AI copilot tool call flows through a clean local stack (`frontend/src/components/layout/EigeniaShell.tsx:100`) backed by FastAPI (`src/app/factory.py:179`), deterministic `PolicyGate` airlock checks (`src/security/policy_gate.py:31`), and SHA-256 hash-chained audit logging (`src/db/audit_store.py:27`):

```mermaid
sequenceDiagram
  autonumber
  participant User as Browser Studio (:3000)
  participant Modules as StudioModuleProvider
  participant API as FastAPI Backend (:8000)
  participant Gate as PolicyGate + AuditStore
  participant Store as PG18 pgvector + Neo4j 5
  participant HW as PuppyPi / micro:bit / Sim

  User->>Modules: Pick Preset (Guided Starter .. Full Studio)
  Modules->>API: POST /api/studio/modules/preset
  API-->>Modules: Active modules + polling gate flag
  User->>API: Trigger CAD, PCB, Playback, or Copilot action
  API->>Gate: evaluate(tool_name, risk_tier, estop_active)
  Gate->>Store: Append SHA-256 hash-chained event
  Gate-->>API: permit / warn / step_up (JIT lease) / deny
  API->>HW: Execute bounded ROS 2, USB, or Simulator action
  HW-->>User: Stream MCAP frames, 3D meshes, or Gerber ZIP
```

## The 5 Activatable Studio Modules

Workspace visibility and robot background polling are governed by `MODULE_CATALOG` (`src/api/routes_modules.py:15`) and `STUDIO_MODULES` (`frontend/src/config/studioModules.ts:45`):

| Module ID | Title | Submodules | Hardware Needed | Polling Gate |
| --- | --- | --- | --- | --- |
| `robot_ops` | Robot Ops & Telemetry | `/control`, `/patrol`, `/explore`, `/playback`, `telemetry_recorder` | Simulator Built-In · Robot LAN Optional | Polls when active |
| `spatial_twin` | 3D Spatial Twin & SLAM | `/twin`, `/slam`, `/room-studio`, `/overwatch` | LiDAR / Webcam / Simulator | Polls when active |
| `hardware_cad` | Hardware, EDA & Fabrication | `/microbit`, `pcb_fabrication`, `/architect`, `/flash` | Zero Hardware Required · USB Optional | Paused when Robot/Spatial off |
| `ai_cognition` | AI Vision, Voice & Knowledge | `/vision`, `/voice`, `/graph` | Webcam / Audio / Local Docker AI | On-demand |
| `core_system` | Core System & Governance | `/`, `/catalog`, `policy_audit`, `/config`, `/wiki`, `/welcome` | Always Active (`locked: true`) | Metadata only |

## Verified PuppyPi Pro Hardware Reference

| Subsystem | Hardware Component | Interface / Port | Source Anchor |
| --- | --- | --- | --- |
| Compute Host | Raspberry Pi 5 Model B Rev 1.1 (8 GB) | `wlan0` 5 GHz Wi-Fi (`192.168.1.119`) | `src/robot/pi5_diagnostics.py:1117` |
| 360° LiDAR | LDROBOT LD19 ToF (`5.0–6.9 Hz` verified live) | USB-UART `/dev/ldlidar` @ 230400 baud | `src/api/routes_lidar.py:62` |
| FPV Camera | icSpring 640×480 UVC (`32e6:9005`) | Pi 5 USB 2.0 Port `1-1` (`/dev/video0`) | `src/vision/robot_ai_vision.py:274` |
| Voice I/O | WonderEcho Pro (`1a86:8091` Hub + Audio) | Pi 5 USB 2.0 Port `1-2` (ALSA Card 2/3) | `src/robot/voice_manager.py:781` |
| Power | 2S LiPo (`8.30 V` full · `7.10 V` / `<=25%` RTH) | DA9091 PMIC (`EXT5V ~5.0 V`) | `src/robot/explorer_engine.py:40` |

## References

- FastAPI application factory and router mounting (`src/app/factory.py:179`)
- Activatable modules, 22 submodules, and 5 presets API (`src/api/routes_modules.py:15`)
- Frontend module catalog and preset definitions (`frontend/src/config/studioModules.ts:45`)
- Unified 28-tool `TwinScanToolRegistry` (`src/ai/tool_registry.py:76`)
- `PolicyGate` airlock and risk-tier evaluator (`src/security/policy_gate.py:31`)
- Tamper-evident SHA-256 `AuditStoreProtocol` (`src/db/audit_store.py:27`)
- Telemetry recording & Foxglove `.mcap` REST API (`src/api/routes_telemetry.py:11`)
- 2-Layer Carrier PCB & RS-274X Gerber exporter (`src/microbit/pcb_exporter.py:52`)
