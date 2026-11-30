---
title: "Developer Architecture & Extension Reference"
description: "Complete v2.5.0 developer guide covering all backend src/ layers, all 19 FastAPI routers, frontend StudioModuleContext/StudioContext/useCopilotAgent architecture, and step-by-step extension playbooks."
category: "Developer Guide"
audience: "Full-Stack & Robotics Engineers"
---

# Developer Architecture & Extension Reference

This guide is the authoritative `v2.5.0` codebase map for extending Eigenia TwinScan safely — covering every backend `src/` layer, all 19 FastAPI routers, the `frontend/src/` modular cockpit, and step-by-step extension playbooks.

## 1. Full-Stack Layer Map (`v2.5.0`)

```mermaid
flowchart TB
  subgraph Backend["Backend Python 3.13 (src/ · zero main.py)"]
    APP["src/app/factory.py:179<br>create_app() + Lifespan"]
    API["src/api/<br>state.py:77 + 19 FastAPI Routers"]
    AISEC["src/ai/ + src/agent/ + src/security/<br>TwinScanToolRegistry + PolicyGate"]
    CAD["src/microbit/<br>cad_kernel, pcb_exporter, ai_copilot, critic"]
    LIDAR["src/lidar/ + src/slam/ + src/room_studio/<br>LD19, RANSAC, 5-Pass GLB, SLAM"]
    ROBOT["src/robot/ + src/vision/<br>ROSBridge, PTY SSH, Patrol/Explorer, AI Vision"]
    DATA["src/data/ + src/db/ + src/graph/ + src/telemetry/<br>AuditStore, pgvector RAG, Neo4j, MCAP v0"]
  end

  subgraph Frontend["Frontend Next.js 16 + React 19 (frontend/src/)"]
    CFG["config/studioModules.ts:45<br>5 Modules + 5 Presets"]
    MODCTX["context/StudioModuleContext.tsx:73<br>Poller Gate + Persistence"]
    CTX["context/StudioContext.tsx:131<br>Shared WS + Fleet + E-STOP"]
    HOOKS["hooks/useCopilotAgent.ts:22<br>Chat, Traces, JIT Replay"]
    SHARED["components/{layout,shared,telemetry,microbit}/<br>EigeniaShell, ModuleGate, Lab, Playback"]
  end

  APP --> API
  API --> AISEC
  API --> CAD
  API --> LIDAR
  API --> ROBOT
  API --> DATA
  AISEC --> DATA
  CAD --> AISEC
  CFG --> MODCTX
  MODCTX -->|"needsRobotPolling"| CTX
  CTX --> SHARED
  HOOKS --> SHARED
  SHARED <-->|"REST + WS /api/lidar/stream"| API

  style Backend fill:#161b22,stroke:#30363d,color:#e6edf3
  style Frontend fill:#161b22,stroke:#30363d,color:#e6edf3
  classDef nodeStyle fill:#2d333b,stroke:#6d5dfc,color:#e6edf3,stroke-width:1.5px;
  class APP,API,AISEC,CAD,LIDAR,ROBOT,DATA,CFG,MODCTX,CTX,HOOKS,SHARED nodeStyle;
```

## 2. Backend `src/` Layer Reference

### A. Core Runtime & 19 FastAPI Routers (`src/app/` & `src/api/`)

`create_app()` (`src/app/factory.py:179`) wires `TwinScanRuntimeState` (`src/api/state.py:77`), Protocol-backed Postgres/InMemory stores (`_init_robot_store`, `_init_robot_ai_store`, `_init_audit_store`, `_init_knowledge_store`), `PolicyGate`, autonomy managers, and mounts **19** routers (`src/app/factory.py:319-337`):

| Router Module | Prefix | Primary Responsibilities |
| --- | --- | --- |
| `src/api/routes_lidar.py:17` | `/api/lidar` | Live/simulated scan status, filters, RANSAC wall extraction, 2D ICP registration, `/ws` stream & ingest |
| `src/api/routes_twin.py:36` | `/api` | Spaces CRUD/clone, 5-pass 3D wall/360° reconstruction, `.glb` & CycloneDX/DEXPI exports |
| `src/api/routes_robots.py:67` | `/api/robots` | Fleet discovery/registration, E-STOP (`src/api/routes_robots.py:1014`), teleop, video proxy, Pi 5 diagnostics & SSH config |
| `src/api/routes_ai_vision.py:36` | `/api` | YuNet/SFace/YOLO11n HUD stream, people/face enrollment, patrol, autonomous explorer, spatial memory, sentry |
| `src/api/routes_voice.py:45` | `/api` | WonderEcho Pro ALSA status, Piper/Edge TTS speak, chimes, `"Hey OX"` conversation & personalities |
| `src/api/routes_devices.py:30` | `/api` | Device envelopes, micro:bit USB probe/command, Pi Zero clip bridge, inventory & Lab Architect |
| `src/api/routes_enrichment.py:24` | `/api` | Space focus queue, OpenRouter equipment enrichment & snapshot archival |
| `src/api/routes_vision.py:15` | `/api/vision` | OpenRouter model catalog & industrial nameplate/barcode vision analysis |
| `src/api/routes_admin.py:19` | `/api` | Fernet-encrypted settings CRUD, OpenRouter key test, and binary `/api/files/{file_id}` serving |
| `src/api/routes_wiki.py:14` | `/api` | Wiki catalogue, Markdown page retrieval with traversal guard, and Founding 50 Early Bird claims |
| `src/api/routes_agent.py:21` | `/api/agent` | OpenClaw MCP HTTP JSON-RPC 2.0 (`/api/agent/mcp` at `src/api/routes_agent.py:103`) with constant-time Bearer auth |
| `src/api/routes_overwatch.py:24` | `/api/overwatch` | Multi-camera stage calibration, homography, dual-ray triangulation & target upscaling |
| `src/api/routes_flasher.py:17` | `/api/flasher` | Unified OS/firmware provisioning across Pi OS, ROS 2, ESP32, and micro:bit |
| `src/api/routes_room_studio.py:35` | `/api/room-studio` | Multi-camera photo-to-3D PBR room composition and object-to-GLB scene graph |
| `src/api/routes_slam.py:14` | `/api/slam` | Remote ROS 2 `slam_toolbox` lifecycle, PNG OccupancyGrid rendering, and 3D wall `.glb` export |
| `src/api/routes_telemetry.py:11` | `/api/telemetry` | Recording start/stop, sample 15s mission, `.mcap`/`.jsonl.gz` import, frames & `.mcap` export |
| `src/api/routes_microbit.py:62` | `/api/microbit` | Hardware/CAD projects, Co-Pilot chat, CSG Feature Tree, `.stl`/`.3mf`/`.step`/`.glb`, Carrier PCB & Gerbers |
| `src/api/routes_modules.py:11` | `/api/studio/modules` | Activatable module/submodule persistence & preset switching (`guided_starter`, `hardware_maker`, etc.) |
| `src/api/routes_policy.py:19` | `/api/policy` | Unified 28-tool catalog, JIT lease grant/revoke, SHA-256 audit log verify & hybrid RAG search/reindex |

### B. Complete `src/` Subpackage Map

| Subpackage | Core Files & Line Anchors | Responsibilities |
| --- | --- | --- |
| **`ai/`** | `src/ai/tool_registry.py:76`, `src/ai/lab_architect.py:24` | `TwinScanToolRegistry` (12 Hardware/CAD + 16 Robot MCP = 28 tools) with pre-flight ERC & `PolicyGate`; 5-tier Lab Architect co-design |
| **`agent/`** | `src/agent/robot_tools.py:68`, `src/agent/mcp_bridge.py` | 16 validated safe PuppyPi MCP tool specs (`ROBOT_TOOL_SPECS`) with E-STOP & Patrol/Explorer mutexes |
| **`security/`** | `src/security/policy_gate.py:22,31` | `wrap_untrusted_text()` prompt-injection delimiter airlock; `PolicyGate.evaluate()` enforcing `read`/`mutate_sim`/`privileged_hw` |
| **`telemetry/`** | `src/telemetry/mcap_writer.py:67,199`, `src/telemetry/recorder.py:16` | Pure-Python MCAP v0 binary codec (`write_mcap_bytes` / `read_mcap_bytes`); `10 Hz` `.jsonl.gz` session recorder & 15s demo generator |
| **`data/`** | `src/data/knowledge_pipeline.py:34,62,248,387` | Deterministic `64-d` feature hashing, Bronze–Silver–Gold ETL, `pgvector` HNSW index (`studio_knowledge_chunks`), Neo4j compatibility sync |
| **`db/`** | `src/db/repository.py:60`, `src/db/robot_store.py:25`, `src/db/robot_ai_store.py:28`, `src/db/audit_store.py:40,278`, `src/db/crypto.py:35` | Dual `Protocol` + `InMemory*` + `Postgres*` stores; Fernet secret encryption (`SecretCipher`); range-partitioned RLS `PostgresAuditStore` + `pam_jit_leases` |
| **`microbit/`** | `src/microbit/cad_kernel.py:440,761,1051`, `src/microbit/pcb_exporter.py:52,443,484`, `src/microbit/ai_copilot.py:506,1123`, `src/microbit/multimodal_critic.py:125,248`, `src/microbit/interface_rules.py:72`, `src/microbit/print_materials.py:11` | `manifold3d` CSG Feature Tree, collision auto-clear, Split-Lid, `build123d` `.step`; 2-layer Manhattan PCB router, DRC, Gerbers, `.kicad_pcb`; 6-turn Co-Pilot & multi-board code compiler; Visual Critic & sandboxed datasheet extractor |
| **`lidar/`** | `src/lidar/ld19_parser.py:99,228`, `src/lidar/filters.py:58`, `src/lidar/mapping.py:122,212`, `src/lidar/motion_tracker.py:93`, `src/lidar/dark_zones.py:93`, `src/lidar/change_detection.py:50`, `src/lidar/registration.py:24`, `src/lidar/scene_reconstructor.py:1043`, `src/lidar/composite_enhancer.py:61` | LD19 CRC-8 streaming decoder, angle/range filters, RANSAC wall fitting, DBSCAN/cluster segmentation, Kalman+Hungarian motion tracker, Next-Best-View dark zones, log-odds anomaly grid, 2D ICP, 5-pass Studio Ultra Depth Anything V2 + `.glb` fusion |
| **`robot/`** | `src/robot/rosbridge_proxy.py:103,254,541`, `src/robot/ssh_manager.py:746,787`, `src/robot/patrol_engine.py:51,294`, `src/robot/explorer_engine.py:93,238`, `src/robot/pi5_diagnostics.py:501,1117`, `src/robot/voice_manager.py:599,1583`, `src/robot/conversation_engine.py:274` | ROSBridge command clamping + `LaserScan` decoder + E-STOP; zero-injection stdlib PTY SSH + base64 Python runner; VFH patrol; frontier explorer + AprilTag `#0` RTH; Pi 5 PMIC & USB rail diagnostics; Piper TTS, Faster-Whisper STT & WonderEcho wake |
| **`vision/`** | `src/vision/robot_ai_vision.py:274`, `src/vision/overwatch_triangulator.py:214,308` | Non-blocking `asyncio.to_thread()` YuNet/SFace/YOLO11n/TrackerMIL pipeline; multi-camera ray triangulation & GDOP |
| **`graph/`** | `src/graph/neo4j_store.py:36` | Neo4j 5 `G_CPDT` facility/equipment/proximity/cyber-posture knowledge graph & reconciliation |
| **`devices/` `flasher/` `room_studio/` `slam/` `twin/` `enrichment/` `bridge/`** | `src/devices/envelope.py:272`, `src/devices/microbit_bridge.py:113`, `src/slam/slam_controller.py:32`, `src/twin/exporters.py:22,83` | 6 hardware envelopes & DAPLink USB bridge; OS/MCU provisioner; Room Twin Studio object-to-GLB; ROS 2 SLAM controller; CycloneDX & DEXPI exporters |

### C. Core Engineering Pattern: Stdlib PTY SSH & `PolicyGate` Sequence

```mermaid
sequenceDiagram
  autonumber
  participant Caller as Async FastAPI Route
  participant SSH as run_remote_python()<br>ssh_manager.py:787
  participant PTY as _run_ssh_pty_sync()<br>ssh_manager.py:641
  participant Pi as PuppyPi Pro sshd (:22)

  Caller->>SSH: Pass fixed Python source + validated PAYLOAD dict
  SSH->>SSH: Base64-encode source & JSON payload (zero shell metachars)
  SSH->>PTY: asyncio.to_thread() with 3x retry loop
  PTY->>Pi: ssh pi@192.168.1.119 "python3 -c ..."
  Pi-->>PTY: Prompt password -> write Fernet-decrypted pw -> JSON stdout
  PTY-->>SSH: Extract marker output & return parsed dict
  SSH-->>Caller: Typed Python result (or SSHAuthError / SSHCommandError)
```

## 3. Frontend `frontend/src/` Architecture

| Module / Directory | Key File & Symbol | Responsibility |
| --- | --- | --- |
| **Module Registry** | `frontend/src/config/studioModules.ts:45,310` | Declares `5` modules (`robot_ops`, `spatial_twin`, `hardware_cad`, `ai_cognition`, `core_system`), `19` route submodules + `3` feature submodules, `5` presets, and `findRouteModuleMatch()` |
| **Module State & Poller Gate** | `frontend/src/context/StudioModuleContext.tsx:73,233` | Hydrates from `localStorage` + `/api/studio/modules`, computes `needsRobotPolling`, provides `toggleModule`, `toggleSubmodule`, `applyPreset`, `activateRoute` |
| **Shared Telemetry & Fleet State** | `frontend/src/context/StudioContext.tsx:131,374,441` | Holds active space/robot, ROS 1/2 mode, single WebSocket `/api/lidar/stream` gated by `needsRobotPolling`, and `handleGlobalEstop()` |
| **AI Co-Pilot Hook** | `frontend/src/hooks/useCopilotAgent.ts:22,82,104` | Manages chat turns, `toolTrace`, `pendingApproval`, JIT lease granting + automatic command replay (`approvePendingLease`), and canvas snapshot review |
| **Shell & Gating** | `frontend/src/components/layout/EigeniaShell.tsx:100`, `frontend/src/components/layout/ModuleGate.tsx:12` | Collapsible module rail, global E-STOP bar, `Cmd+K` palette (`CommandPalette.tsx:57`), `ModuleActivatorDrawer.tsx:12`, and 1-click activation cards for inactive routes |
| **Shared AI/Flow UI** | `frontend/src/components/shared/StudioFlowShell.tsx:31`, `AgentTraceCard.tsx:25`, `StepUpApprovalModal.tsx:18`, `ProactiveFixBanner.tsx:17` | Memoized `@xyflow/react` 13 wrapper, PolicyGate decision trace badges, ZSP JIT step-up dialog, and 1-click DFM/ERC fix banner |
| **Telemetry Playback** | `frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:63` | `/playback` timeline scrubber, LiDAR frame canvas, battery/clearance sparklines, `policy.audit` markers, and `.mcap`/`.jsonl` import/export |
| **Hardware & CAD Lab** | `frontend/src/components/microbit/MicrobitLabStudio.tsx:1`, `CadStudioPanel.tsx:41`, `PcbFabricationPanel.tsx:22` | 5-stage electronics workbench, Three.js 3D caliper (`Microbit3DCanvas.tsx`), EDA schematic (`ElectronicSchematicView.tsx`), CSG Feature Tree, and 2-layer Carrier PCB viewer |
| **3D & Spatial Twins** | `frontend/src/components/twin3d/DigitalTwin3D.tsx:94`, `BabylonTwinCanvas.tsx:50`, `Lidar2DCanvas.tsx:26`, `Pi5HardwareTwin3D.tsx:314` | Dual Three.js 0.187 / Babylon.js 9 room twins, 2D radar, 22-part Pi 5 hardware twin, Overwatch, SLAM, Room Studio & Wiki |

## 4. Extension Playbooks

### Playbook 1: Adding a Tool to `TwinScanToolRegistry`

1. **Choose the Risk Tier:** Decide whether the tool is `read`, `mutate_sim`, or `privileged_hw` (`src/security/policy_gate.py:18`).
2. **Define the `ToolSpec`:** Add a `ToolSpec(...)` entry inside `TwinScanToolRegistry._register_builtin_tools()` (`src/ai/tool_registry.py:85`) with JSON Schema `parameters_schema` and a pure handler `self._tool_<name>(args, project)`.
3. **Wire Pre-Flight Checks (if electrical/mechanical):** If the tool mutates pins or hardware attachments, run `evaluate_interface_connection()` (`src/microbit/interface_rules.py:72`) before `self.policy_gate.evaluate(...)` (`src/ai/tool_registry.py:379`) and pass `electrical_verdict=...`.
4. **Update Co-Pilot Prompt Exposure:** Ensure `get_openrouter_tools(domains=("hardware", "cad"))` (`src/ai/tool_registry.py:281`) includes the tool's domain and mention the tool name in `system_prompt` (`src/microbit/ai_copilot.py:1178`) if the LLM should prefer calling it.
5. **Add Unit & Red-Team Tests:** Add happy-path assertions in `tests/test_tool_registry_v24.py` and, if privileged or security-sensitive, an adversarial assertion in `tests/eval_twinscan_pillars.py` (`test_eval_redteam_privilege_escalation_and_tamper_36_to_40` at `tests/eval_twinscan_pillars.py:217`).

### Playbook 2: Adding a Submodule or Preset

1. **Declare on Backend:** Add the submodule entry (with `kind: "route"` or `"feature"`) to `MODULE_CATALOG` and update `PRESETS` in `src/api/routes_modules.py:15,89`.
2. **Mirror in Frontend Config:** Add the matching `StudioSubmoduleDef` to `STUDIO_MODULES` and `STUDIO_PRESETS` in `frontend/src/config/studioModules.ts:45,310`.
3. **Wire UI & Navigation:**
   - For a `"route"` submodule, add its page under `frontend/src/app/<route>/page.tsx` and register its `NavItem` in `NAV_ITEMS` (`frontend/src/components/layout/EigeniaShell.tsx:62`). `ModuleGate` (`frontend/src/components/layout/ModuleGate.tsx:12`) automatically gates inactive routes.
   - For a `"feature"` submodule, gate the panel via `isSubmoduleActive("<id>")` and `toggleSubmodule(...)` (see `PcbFabricationPanel.tsx:23-78` for the exact pattern).
4. **Verify:** Update `tests/test_studio_modules.py` and run `cd frontend && npm run typecheck`.

### Playbook 3: Extending Tests & Pillar Evaluations

1. **Inject InMemory Stores:** Never require live PostgreSQL or Neo4j inside `tests/`. Pass `InMemory*` stores or call `create_app()` (`src/app/factory.py:179`), which falls back cleanly when `DATABASE_URL` is unset.
2. **Separate Unit/API Tests from Pillar Evals:**
   - Place feature/router tests in `tests/test_<feature>.py` (counted in the `272` unit/API suite).
   - Add golden end-to-end engineering or adversarial red-team scenarios in `tests/eval_twinscan_pillars.py` (`30` collected tests / `40` scenarios).
3. **Run Full Gate Before Commit:**
   ```bash
   test ! -f main.py && .venv/bin/pytest -v && (cd frontend && npm run typecheck && npm run build)
   ```

## References

- FastAPI App Factory & 19 Mounted Routers (`src/app/factory.py:179,319-337`)
- Runtime State & ROSBridge Loop (`src/api/state.py:77,345`)
- Unified ToolRegistry & PolicyGate (`src/ai/tool_registry.py:76`, `src/security/policy_gate.py:31`)
- Partitioned Audit Store & Hybrid RAG (`src/db/audit_store.py:278`, `src/data/knowledge_pipeline.py:248`)
- CSG CAD, Carrier PCB & MCAP (`src/microbit/cad_kernel.py:440`, `src/microbit/pcb_exporter.py:52`, `src/telemetry/mcap_writer.py:67`)
- Frontend Module Gate, Shared Context & Copilot Hook (`frontend/src/config/studioModules.ts:45`, `frontend/src/context/StudioModuleContext.tsx:73`, `frontend/src/context/StudioContext.tsx:131`, `frontend/src/hooks/useCopilotAgent.ts:22`)
