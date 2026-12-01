---
title: "Complete UI & API Site Tree (v2.6.0)"
description: "Exhaustive v2.6.0 map of all 19 Next.js 16 routes, 7 Hardware Lab bases, 5 Activatable Modules, 22 Submodules, 5 Presets, 20 FastAPI backend routers, query tabs, slide-over drawers, and keyboard shortcuts."
category: "Reference"
audience: "All Users & Architects"
---

# Complete UI & API Site Tree (v2.6.0)

This reference maps every screen, module, submodule, preset, URL `?tab=` / `?focus=` parameter, slide-over drawer, keyboard shortcut, and FastAPI router prefix in **TwinScan Studio v2.6.0** across `frontend/src/config/studioModules.ts:45`, `frontend/src/components/layout/EigeniaShell.tsx:62`, and `src/app/factory.py:319`.

## 1. Visual Application Site Map (19 Routes Across 5 Modules)

```mermaid
flowchart TB
  Root["Eigenia TwinScan Studio v2.6.0 (:3000)<br>19 Next.js 16 Routes · 7 Hardware Bases · 5 Modules · 22 Submodules"]

  Root --> M1["Module 1: robot_ops<br>(Robot Ops & Telemetry)"]
  Root --> M2["Module 2: spatial_twin<br>(3D Spatial Twin & SLAM)"]
  Root --> M3["Module 3: hardware_cad<br>(Hardware, EDA & Fabrication)"]
  Root --> M4["Module 4: ai_cognition<br>(AI Vision, Voice & Knowledge)"]
  Root --> M5["Module 5: core_system [Locked]<br>(Core System & Governance)"]

  M1 --> R1["/control (Drive & FPV)"]
  M1 --> R2["/patrol (Waypoint Patrol)"]
  M1 --> R3["/explore (Explore & Map)"]
  M1 --> R4["/playback (Telemetry .mcap)"]

  M2 --> R5["/twin (Rooms & 3D Map)"]
  M2 --> R6["/slam (SLAM Mapping)"]
  M2 --> R7["/room-studio (Room Twin Studio)"]
  M2 --> R8["/overwatch (Overwatch Cameras)"]

  M3 --> R9["/microbit (Hardware & CAD Lab)"]
  M3 --> R10["/architect (Lab Architect)"]
  M3 --> R11["/flash (Device Flasher)"]

  M4 --> R12["/vision (AI Vision & People)"]
  M4 --> R13["/voice (Voice & OX)"]
  M4 --> R14["/graph (Knowledge Graph)"]

  M5 --> R15["/ (Mission Control)"]
  M5 --> R16["/catalog (Fleet & Parts)"]
  M5 --> R17["/config (Settings & Secrets)"]
  M5 --> R18["/wiki (Wiki & Setup)"]
  M5 --> R19["/welcome (Full-Bleed Showcase)"]

  style M1 fill:#161b22,stroke:#30363d,color:#e6edf3
  style M2 fill:#161b22,stroke:#30363d,color:#e6edf3
  style M3 fill:#161b22,stroke:#30363d,color:#e6edf3
  style M4 fill:#161b22,stroke:#30363d,color:#e6edf3
  style M5 fill:#161b22,stroke:#30363d,color:#e6edf3
  classDef nodeStyle fill:#2d333b,stroke:#6d5dfc,color:#e6edf3,stroke-width:1.5px;
  class Root,R1,R2,R3,R4,R5,R6,R7,R8,R9,R10,R11,R12,R13,R14,R15,R16,R17,R18,R19 nodeStyle;
  linkStyle default stroke:#8b949e
```

## 2. Activatable Modules (5), Submodules (22) & Presets (5)

Workspace visibility and robot polling overhead are governed dynamically by `MODULE_CATALOG` and `PRESETS` (`src/api/routes_modules.py:15`, `frontend/src/config/studioModules.ts:45`). `core_system` is locked active and `mission`, `config`, and `wiki` remain mandatory (`src/api/routes_modules.py:199`).

### Module & Submodule Matrix (22 Submodules = 19 Routes + 3 Features)

| Module ID | Title | Hardware / Polling Note | Submodules (`kind`) |
| --- | --- | --- | --- |
| `robot_ops` | Robot Ops & Telemetry | `requiresRobotPolling: true` | `control` (`/control`), `patrol` (`/patrol`), `explore` (`/explore`), `playback` (`/playback`), `telemetry_recorder` (`feature`) |
| `spatial_twin` | 3D Spatial Twin & SLAM | `requiresRobotPolling: true` | `twin` (`/twin`), `slam` (`/slam`), `room_studio` (`/room-studio`), `overwatch` (`/overwatch`) |
| `hardware_cad` | Hardware, EDA & Fabrication | `requiresRobotPolling: false` | `microbit` (`/microbit`), `pcb_fabrication` (`feature`), `architect` (`/architect`), `flash` (`/flash`) |
| `ai_cognition` | AI Vision, Voice & Knowledge | `requiresRobotPolling: false` | `vision` (`/vision`), `voice` (`/voice`), `graph` (`/graph`) |
| `core_system` | Core System & Governance *(Locked)* | Always active (`locked: true`) | `mission` (`/`), `catalog` (`/catalog`), `policy_audit` (`feature`), `config` (`/config`), `wiki` (`/wiki`), `welcome` (`/welcome`) |

### Workspace Presets (`src/api/routes_modules.py:89`, `frontend/src/config/studioModules.ts:310`)

| Preset ID | Label | Enabled Modules | Target Workflow |
| --- | --- | --- | --- |
| `guided_starter` | Guided Starter | `hardware_cad`, `robot_ops`, `core_system` | Default balanced starter: Hardware & CAD Lab, Carrier PCB Fab, Drive/Playback Telemetry & Core System |
| `hardware_maker` | Hardware Maker | `hardware_cad`, `core_system` | Zero robot polling overhead: 3D Hardware Lab, Schematic ERC, CSG CAD, Carrier PCB & Flasher |
| `robot_operator` | Robot Operator | `robot_ops`, `spatial_twin`, `core_system` | Drive, Patrol, Autonomous Explore, `.mcap` Playback, Rooms 3D & SLAM |
| `spatial_scanner` | Spatial Scanner | `spatial_twin`, `robot_ops`, `core_system` | Rooms & 3D Map, SLAM Mapping, Photo-to-3D Room Studio, Overwatch Cameras & Playback |
| `full_studio` | Full Studio | All `5` modules (`22` submodules) | Unlocks all 19 routes and every Robot, Spatial, Hardware/CAD, PCB, Vision, Voice & Knowledge capability |

## 3. Complete 19-Route Frontend & Query-Tab Reference

| Route | Module (`submoduleId`) | Shell / Layout | URL Query Params / Internal Tabs | Primary Component(s) |
| --- | --- | --- | --- | --- |
| `/` | `core_system` (`mission`) | `EigeniaShell` | — | `MissionControlLanding.tsx` |
| `/welcome` | `core_system` (`welcome`) | Full-bleed (`⌘K` active, `frontend/src/components/layout/EigeniaShell.tsx:254`) | Anchor hashes (`#twin`, `#architecture`, `#puppypi`, `#early-bird`) | `MakerLandingPage.tsx`, `LandingHeroTwin3D.tsx`, `EarlyBirdSection.tsx` |
| `/control` | `robot_ops` (`control`) | `EigeniaShell` | `?tab=actions\|motion` (`frontend/src/components/robot/RobotControlPanel.tsx:371`) | `RobotControlPanel.tsx` |
| `/patrol` | `robot_ops` (`patrol`) | `EigeniaShell` | `?tab=patrol\|explore` (`frontend/src/components/robot/PatrolPlannerPanel.tsx:116`) | `PatrolPlannerPanel.tsx`, `AutonomousExplorerPanel.tsx` |
| `/explore` | `robot_ops` (`explore`) | `EigeniaShell` | — | `frontend/src/components/robot/AutonomousExplorerPanel.tsx:119` (`frontend/src/app/explore/page.tsx:10`) |
| `/playback` | `robot_ops` (`playback`) | `EigeniaShell` (`ssr: false` dynamic) | — | `frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:63` (`frontend/src/app/playback/page.tsx:5`) |
| `/twin` | `spatial_twin` (`twin`) | `EigeniaShell` | — | `StudioWorkspace.tsx`, `DigitalTwin3D.tsx`, `BabylonTwinCanvas.tsx`, `SceneReconstructionBar.tsx` |
| `/slam` | `spatial_twin` (`slam`) | `EigeniaShell` | — | `frontend/src/components/slam/SlamStudio.tsx:43` (`frontend/src/app/slam/page.tsx:4`) |
| `/room-studio` | `spatial_twin` (`room_studio`) | `EigeniaShell` | — | `frontend/src/components/room-studio/RoomTwinStudio.tsx:76` (`frontend/src/app/room-studio/page.tsx:4`) |
| `/overwatch` | `spatial_twin` (`overwatch`) | `EigeniaShell` | Calibration modal tabs (`self_cal`, etc., `frontend/src/components/overwatch/CameraCalibrationModal.tsx:63`) | `frontend/src/components/overwatch/OverwatchCockpit.tsx:110` (`frontend/src/app/overwatch/page.tsx:10`) |
| `/microbit` | `hardware_cad` (`microbit`) | `EigeniaShell` | Bottom workbench tabs: `cad`, `sim`, `code`, `pack` (`frontend/src/components/microbit/MicrobitLabStudio.tsx:1718`) | `frontend/src/components/microbit/MicrobitLabStudio.tsx:192`, `frontend/src/components/microbit/CadStudioPanel.tsx:408` |
| `/architect` | `hardware_cad` (`architect`) | `EigeniaShell` | `?tab=studio\|ideas\|inventory\|profiles\|blueprints` (`frontend/src/components/architect/LabArchitectStudio.tsx:367`) | `frontend/src/components/architect/LabArchitectStudio.tsx:364`, `CoDesignAssembly3D.tsx` |
| `/flash` | `hardware_cad` (`flash`) | `EigeniaShell` | — | `frontend/src/components/flasher/DeviceFlasherPanel.tsx:32` (`frontend/src/app/flash/page.tsx:10`) |
| `/vision` | `ai_cognition` (`vision`) | `EigeniaShell` | `?tab=live\|memory\|sentry` (`frontend/src/components/robot/AiVisionStudioPanel.tsx:286`) | `AiVisionStudioPanel.tsx`, `SpatialMemoryGallery.tsx` |
| `/voice` | `ai_cognition` (`voice`) | `EigeniaShell` | `?tab=live\|personas\|diagnostics` (`frontend/src/components/robot/VoiceControlPanel.tsx:497`) | `VoiceControlPanel.tsx`, `VoicePipelineFlow.tsx` |
| `/graph` | `ai_cognition` (`graph`) | `EigeniaShell` | — | `KnowledgeGraphPanel.tsx` |
| `/catalog` | `core_system` (`catalog`) | `EigeniaShell` | `?tab=hardware\|bom\|sbom\|updates\|fleet` + `?focus=<id>` (`frontend/src/components/robot/RobotCatalogPanel.tsx:292`) | `RobotCatalogPanel.tsx`, `Pi5HardwareTwin3D.tsx`, `Pi5TopologyFlow.tsx` |
| `/config` | `core_system` (`config`) | `EigeniaShell` | `?tab=ai\|robot\|databases` (`frontend/src/app/config/page.tsx:42`) | `AdminConfigPanel.tsx`, `RobotRemoteConfigPanel.tsx` |
| `/wiki` | `core_system` (`wiki`) | `EigeniaShell` | `?tab=wizard\|docs\|sitetree\|support` + `&page=<slug>` (`frontend/src/components/wiki/WikiPortalPanel.tsx:104`) | `frontend/src/components/wiki/WikiPortalPanel.tsx:90`, `frontend/src/components/wiki/OnboardingWizard.tsx:316`, `frontend/src/components/wiki/WikiSiteTreeFlow.tsx:17` |

## 4. Slide-Over Drawers, Modals & Keyboard Shortcuts

```mermaid
sequenceDiagram
  autonumber
  participant User as "Operator / Maker"
  participant Palette as "CommandPalette (Cmd+K)"
  participant Drawer as "ModuleActivatorDrawer"
  participant Router as "Next.js App Router"
  participant ModCtx as "StudioModuleContext"

  User->>Palette: Press Cmd+K or Ctrl+K (EigeniaShell / welcome)
  User->>Palette: Search page, deep tab, room, robot, or action
  Palette->>ModCtx: If target route inactive, call activateRoute(href)
  ModCtx-->>Router: Persist via PUT /api/studio/modules then router.push(href)
  User->>Drawer: Click Modules (N/5) button or Run "Configure Studio Modules"
  Drawer->>ModCtx: Toggle module/submodule or apply 1-click preset
```

### Slide-Over Drawers & Modals

| Drawer / Modal | Host / Scope | Purpose | Source Citation |
| --- | --- | --- | --- |
| **Module Activator Drawer** | Global (`EigeniaShell`) | Toggle 5 modules / 22 submodules or apply 5 presets (`PUT /api/studio/modules`) | `frontend/src/components/layout/ModuleActivatorDrawer.tsx:12` |
| **Global Command Palette** | All 19 routes (incl. `/welcome`) | Fuzzy jump to pages, deep `?tab=` links, rooms, robots, presets & Global E-STOP | `frontend/src/components/layout/CommandPalette.tsx:57` |
| **AI Hardware & CAD Co-Pilot Drawer** | `/microbit` (right collapsible) | Natural-language / CLI CAD & schematic assistant with `StepUpApprovalModal` for `privileged_hw` JIT leases | `frontend/src/components/microbit/MicrobitLabStudio.tsx:1321`, `frontend/src/components/microbit/MicrobitLabStudio.tsx:2262` |
| **Unified 4-Tab Workbench Drawer** | `/microbit` (bottom drawer) | Switch between `CAD Studio`, `Sim & Serial`, `Code, Pins & Deploy`, and `Prototype Pack` | `frontend/src/components/microbit/MicrobitLabStudio.tsx:1714` |
| **Camera Manager Drawer & Calibration Modal** | `/overwatch` | Manage RTSP/WebRTC/local cameras, floor homography & self-calibration | `frontend/src/components/overwatch/OverwatchCockpit.tsx:882`, `frontend/src/components/overwatch/OverwatchCockpit.tsx:906` |
| **Spatial Memory Detail Inspector** | `/vision?tab=memory` | Full-res JPEG inspection, tags, archive/retrieve, delete | `frontend/src/components/vision/SpatialMemoryGallery.tsx:107` |
| **Tuning & Panels Drawer** | `/twin` | 6 composite enhancement pass switches, captured panel thumbnails, `.glb` export | `frontend/src/components/twin3d/SceneReconstructionBar.tsx` |

### Verified Keyboard Shortcuts

| Shortcut | Scope | Action | Source Citation |
| --- | --- | --- | --- |
| `⌘K` / `Ctrl+K` (`Esc` to close) | Global (all 19 routes) | Toggle `CommandPalette` | `frontend/src/components/layout/CommandPalette.tsx:79` |
| `I` | `/microbit` (outside inputs) | Toggle 3D Point-to-Point Caliper measurement mode | `frontend/src/components/microbit/MicrobitLabStudio.tsx:499` |
| `Cmd+Z` / `Ctrl+Z` (`Shift` to Redo) | `/microbit` (outside inputs) | Undo / Redo hardware attachments and CSG CAD edits | `frontend/src/components/microbit/MicrobitLabStudio.tsx:493` |
| `Space` | `/playback` (outside inputs) | Play / Pause synchronized telemetry playback | `frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:151` |
| `←` / `→` (`ArrowLeft` / `ArrowRight`) | `/playback` (outside inputs) | Pause and step backward / forward 1 telemetry frame | `frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:154` |

## 5. Complete FastAPI Router Registry (`20` Routers/App Groups · `247` OpenAPI Paths)

Registered in `create_app()` (`src/app/factory.py:319-339`):

| # | Router Prefix(es) | Source Module | Primary Frontend Consumers |
| --- | --- | --- | --- |
| **1** | `/health` | `src/app/factory.py:339` | Docker healthcheck, `/config`, `/wiki?tab=wizard` |
| **2** | `/api/lidar/*` (incl. WS ingest) | `src/api/routes_lidar.py:17` | `/twin`, `/patrol`, `/explore`, `StudioContext` |
| **3** | `/api/vision/*` | `src/api/routes_vision.py:15` | `/twin`, `/control` |
| **4** | `/api/spaces/*`, `/api/equipment/*` | `src/api/routes_twin.py:36` | `/twin`, `/graph`, `/` |
| **5** | `/api/spaces/*`, `/api/equipment/*` | `src/api/routes_enrichment.py:24` | `/twin`, `/catalog`, `/graph` |
| **6** | `/api/admin/*`, `/api/files/*` | `src/api/routes_admin.py:19` | `/config`, `/twin`, `/vision` |
| **7** | `/api/robots/*` | `src/api/routes_robots.py:67` | `/control`, `/catalog`, `/config`, global E-STOP |
| **8** | `/api/robots/*/voice/*`, `/api/voice/*` | `src/api/routes_voice.py:45` | `/voice` |
| **9** | `/api/robots/*/ai-vision/*`, `/api/people/*`, `/api/spatial-memory*`, `/api/robots/*/patrol/*`, `/api/robots/*/explorer/*`, `/api/robots/*/sentry/*` | `src/api/routes_ai_vision.py:36` | `/vision`, `/patrol`, `/explore` |
| **10** | `/api/devices/*`, `/api/inventory/*`, `/api/architect/*` | `src/api/routes_devices.py:30` | `/architect`, `/catalog` |
| **11** | `/api/wiki/*`, `/api/early-bird/*` | `src/api/routes_wiki.py:14` | `/wiki`, `/welcome` |
| **12** | `/api/agent/*` (`/mcp`, `/execute`, `/tools`, `/openclaw-bundle`) | `src/api/routes_agent.py:21` | OpenClaw sidecar, `/voice`, external MCP clients |
| **13** | `/api/overwatch/*` | `src/api/routes_overwatch.py:24` | `/overwatch` |
| **14** | `/api/flasher/*` | `src/api/routes_flasher.py:17` | `/flash` |
| **15** | `/api/room-studio/*` | `src/api/routes_room_studio.py:35` | `/room-studio` |
| **16** | `/api/slam/*` | `src/api/routes_slam.py:14` | `/slam` |
| **17** | `/api/telemetry/*` | `src/api/routes_telemetry.py:11` | `/playback`, live Telemetry Recorder |
| **18** | `/api/microbit/*` (incl. `/projects/{id}/firmware/platformio.zip`, `/hardware/xiao-heartbeat`, `/hardware/xiao-live`) | `src/api/routes_microbit.py:62` | `/microbit` (7 Hardware Bases, CAD Studio, Carrier PCB Gerbers, KiCad, Multi-Target Deploy) |
| **19** | `/api/studio/modules*` | `src/api/routes_modules.py:11` | `ModuleActivatorDrawer`, `StudioModuleContext` |
| **20** | `/api/policy/*` | `src/api/routes_policy.py:19` | `StepUpApprovalModal`, `/microbit`, PolicyGate Audit & Hybrid RAG |

## References

- FastAPI application factory and all 20 router/app registrations (`src/app/factory.py:319`)
- Studio module catalog, 22 submodules, and 5 presets (`src/api/routes_modules.py:15`, `frontend/src/config/studioModules.ts:45`)
- Navigation shell, Favorites, and ROS 1/2 mode overlay (`frontend/src/components/layout/EigeniaShell.tsx:62`)
- Global Command Palette and deep-tab jump actions (`frontend/src/components/layout/CommandPalette.tsx:57`)
- Module Activator Drawer (`frontend/src/components/layout/ModuleActivatorDrawer.tsx:12`)
- Hardware & CAD Lab shortcuts and workbench drawers (`frontend/src/components/microbit/MicrobitLabStudio.tsx:488`)
- Telemetry Playback keyboard shortcuts (`frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:146`)
