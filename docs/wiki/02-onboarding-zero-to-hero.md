---
title: "Zero-to-Hero Learning Path & 60-Term Glossary"
description: "Full-stack v2.5.0 contributor onboarding covering Python 3.13, FastAPI, psycopg 3 + pgvector, Neo4j, manifold3d, build123d, Next.js 16, React 19, Tailwind 4, shadcn/ui, Three.js 0.187, Babylon.js 9, React Flow 13, 302-test verification, and a 60-term glossary."
category: "Onboarding"
audience: "New Makers & Full-Stack Contributors"
---

# Zero-to-Hero Learning Path & Glossary

Welcome to **Eigenia TwinScan `v2.5.0`**! Whether you are building a micro:bit sensor pod with a custom 3D-printed enclosure and 2-layer carrier PCB, streaming 10 Hz LD19 LiDAR into a dual Three.js/Babylon.js room twin, or hardening Physical AI security guardrails, this guide takes you from zero to verified contributor.

## Part I: Full-Stack Technology Matrix (`v2.5.0`)

Eigenia TwinScan combines a `Python 3.13` FastAPI backend (`Dockerfile.backend:1`, `requirements.txt:1-28`), PostgreSQL 18 + `pgvector` and Neo4j 5 persistence (`docker-compose.yml:2-36`), and a `Next.js 16` + `React 19` cockpit (`frontend/package.json:11-35`):

| Layer | Technology & Version | Key Source File(s) | Role in TwinScan |
| --- | --- | --- | --- |
| **API & Runtime** | `Python 3.13` + `FastAPI >=0.115` + `uvicorn` (`Dockerfile.backend:1`, `requirements.txt:1-2`) | `src/app/factory.py:179`, `src/api/state.py:77` | Modular factory (`zero main.py`), 19 REST/WS routers, ROSBridge & background probes |
| **Relational + Vector DB** | `PostgreSQL 18` + `psycopg 3` (`psycopg-pool`) + `pgvector` (`docker-compose.yml:3`, `requirements.txt:7-9`) | `src/db/repository.py:601`, `src/db/audit_store.py:278`, `src/data/knowledge_pipeline.py:248` | Spaces, panels, 128-D face vectors, partitioned RLS audit log, `64-d` HNSW RAG |
| **Knowledge Graph** | `Neo4j 5` (`neo4j:5-community`, driver `>=6.0.0`) (`docker-compose.yml:21`, `requirements.txt:11`) | `src/graph/neo4j_store.py:36`, `src/data/knowledge_pipeline.py:387` | `G_CPDT` facility/equipment proximity graph & board/component compatibility edges |
| **CSG & BREP CAD** | `manifold3d >=3.0` + `build123d >=0.8` + `trimesh >=5.0` (`requirements.txt:17-19`) | `src/microbit/cad_kernel.py:440,761,1051` | Watertight boolean Feature Tree, collision checks, Split-Lid `.stl`/`.3mf`, `.step` BREP |
| **PCB & Telemetry** | Pure-Python RS-274X Gerber/KiCad + MCAP v0 (`src/microbit/pcb_exporter.py:52`, `src/telemetry/mcap_writer.py:67`) | `src/telemetry/recorder.py:16`, `src/api/routes_telemetry.py:11` | 2-layer Manhattan PCB router, 4-rule DRC, Foxglove `.mcap` recording & playback |
| **Vision & Voice** | `opencv-python-headless >=5.0`, `faster-whisper >=1.1`, `piper-tts >=1.2` (`requirements.txt:21,25-26`) | `src/vision/robot_ai_vision.py:274`, `src/robot/voice_manager.py:599`, `src/robot/conversation_engine.py:274` | Local YOLO11n, YuNet/SFace, Depth Anything V2, offline STT/TTS `"Hey OX"` |
| **Frontend Framework** | `Next.js 16` (`^16.4.6`) + `React 19` (`^19.3.1`) + `TypeScript 5.9` (`frontend/package.json:21-23,34`) | `frontend/src/context/StudioModuleContext.tsx:73`, `frontend/src/context/StudioContext.tsx:131` | App Router workspace, activatable modules, poller gating, shared WS stream |
| **Design System** | `Tailwind 4` (`^4.3.5`) + `shadcn/ui` (Radix + `cva` + `lucide-react`) (`frontend/package.json:13-20,33`) | `frontend/src/components/ui/WorkspaceHeader.tsx:39`, `frontend/src/components/layout/EigeniaShell.tsx:100` | Strict utility-first dark cockpit; zero raw CSS overrides |
| **3D & Flow Canvases** | `Three.js 0.187` + `Babylon.js 9` (`9.37.2`) + `React Flow 13` (`@xyflow/react`) (`frontend/package.json:12,17,25`) | `frontend/src/components/twin3d/DigitalTwin3D.tsx:94`, `frontend/src/components/twin3d/BabylonTwinCanvas.tsx:50`, `frontend/src/components/shared/StudioFlowShell.tsx:31` | Metric 3D rooms, CAD/Pi 5 twins, PBR inspection, and interactive node graphs |

### Understanding ROS 2 Humble & Bounded Physical AI in 60 Seconds

- **ROS 2 Humble (`puppypi_ros2`):** Inside PuppyPi Pro, lightweight nodes publish `/scan` (LD19 ToF LiDAR), `/ros_robot_controller/imu_raw`, `/ros_robot_controller/battery`, and `/image_raw` over `rosbridge_websocket` (`:9090`). The FastAPI backend translates those JSON WebSocket messages via `laserscan_to_lidar_points()` (`src/robot/rosbridge_proxy.py:254`), so contributors need **zero local ROS installation** on macOS or Linux.
- **Zero Hardware Needed:** `TwinScanRuntimeState` starts with `FacilityRoomSimulator` (`src/api/state.py:92,137`), `MicrobitLabStudio` runs full 3D electronics/ERC/CSG/PCB design in the browser (`frontend/src/components/microbit/MicrobitLabStudio.tsx:1`), and `TelemetryRecorder.generate_sample_session()` builds a deterministic 15-second patrol recording for `/playback` (`src/telemetry/recorder.py:185`).
- **Activatable Modules:** The default `guided_starter` preset enables `hardware_cad`, `robot_ops`, and `core_system` (`frontend/src/config/studioModules.ts:311`). Switch to `hardware_maker` to disable robot polling completely, or `full_studio` to unlock all 5 modules (`frontend/src/context/StudioModuleContext.tsx:197,233`).

### Contributor Learning Progression Map

```mermaid
flowchart LR
  S1["Stage 1: Boot Stack<br>docker compose up -d --build"] --> S2["Stage 2: Hardware & CAD Lab<br>cad_kernel.py + pcb_exporter.py"]
  S2 --> S3["Stage 3: PolicyGate & RAG<br>tool_registry.py + knowledge_pipeline.py"]
  S3 --> S4["Stage 4: LiDAR, SLAM & MCAP<br>state.py + mcap_writer.py"]
  S4 --> S5["Stage 5: Vision, Voice & Autonomy<br>explorer_engine.py + robot_ai_vision.py"]

  classDef nodeStyle fill:#2d333b,stroke:#6d5dfc,color:#e6edf3,stroke-width:1.5px;
  class S1,S2,S3,S4,S5 nodeStyle;
```

## Part II: Local Setup, 302-Test Verification & Contributor Rules

### 1. First-Time Full-Stack Setup

```bash
# Start PostgreSQL 18 (pgvector), Neo4j 5, FastAPI backend (:8000), and Next.js frontend (:3000)
docker compose up -d --build

# Verify backend health across Postgres, Neo4j, OpenRouter, and LiDAR source mode
curl -s http://localhost:8000/health | python3 -m json.tool
```

For fast local iteration outside Docker, use the Python `3.13` `.venv` and `frontend/` Node workspace:

```bash
# Run FastAPI locally via the modular factory (NO main.py!)
.venv/bin/uvicorn src.app.factory:create_app --factory --reload --port 8000

# Run Next.js 16 dev server in another terminal
cd frontend && npm run dev
```

### 2. Automated Verification (`302` Total Pytest Tests + TypeScript)

TwinScan splits its Python test suite into **272 unit/API tests** (injecting `InMemory*` stores into `create_app()` at `src/app/factory.py:179`, so zero database is required) and **30 CI evaluation & red-team tests** in `tests/eval_twinscan_pillars.py` covering **40 golden engineering and adversarial security scenarios** — **302 pytest tests total**:

```bash
# 1. Verify zero main.py at repo root
test ! -f main.py

# 2. Run the 272 unit & API integration tests
.venv/bin/pytest --ignore=tests/eval_twinscan_pillars.py -v

# 3. Run the 30 pillar evaluation & PolicyGate red-team tests (40 scenarios)
.venv/bin/pytest tests/eval_twinscan_pillars.py -v

# 4. Or run all 302 tests together
.venv/bin/pytest -v

# 5. Strict TypeScript check and Next.js 16 production build
cd frontend && npm run typecheck && npm run build
```

```mermaid
sequenceDiagram
  autonumber
  participant Dev as Contributor
  participant Unit as "pytest (272 unit/API)"
  participant Eval as "eval_twinscan_pillars.py (30 tests / 40 scenarios)"
  participant TSC as "npm run typecheck & build"
  participant Stack as "docker compose (:3000 / :8000)"

  Dev->>Unit: .venv/bin/pytest --ignore=tests/eval_twinscan_pillars.py -v
  Unit-->>Dev: 272 passed (InMemoryTwinRepository + InMemoryAuditStore)
  Dev->>Eval: .venv/bin/pytest tests/eval_twinscan_pillars.py -v
  Eval-->>Dev: 30 passed (25 golden CAD/PCB/RAG + 15 red-team PolicyGate)
  Dev->>TSC: cd frontend && npm run typecheck && npm run build
  TSC-->>Dev: 0 TypeScript errors, Next.js 16 routes compiled
  Dev->>Stack: docker compose up -d --build
  Stack-->>Dev: Healthy PG18 pgvector, Neo4j 5, FastAPI & Studio UI
```

### 3. Non-Negotiable Engineering Rules

1. **Zero `main.py` Rule:** Never create a root `main.py`. All backend modules live inside `src/` and wire into `create_app()` (`src/app/factory.py:1,179`), with matching `pytest` coverage in `tests/`.
2. **Test-First Mandate:** Every new Python function, tool, or endpoint ships with deterministic `pytest` tests using `InMemory*` stores (`tests/eval_twinscan_pillars.py:50`).
3. **Tailwind 4 + shadcn/ui Only:** Compose `@/components/ui/*` primitives (`frontend/src/components/ui/WorkspaceHeader.tsx:39`); never write raw CSS overrides or invented non-utility classes.
4. **Error & Retry Policy:** Wrap external HTTP, SSH, and serial calls in `try/except`, log diagnostics to `sys.stderr`, and retry up to `3` times (`src/microbit/multimodal_critic.py:26,172`, `src/robot/ssh_manager.py:746`).
5. **No Dependency Hallucination:** Only import packages declared in `requirements.txt` and `frontend/package.json` unless explicitly approved.
6. **Next.js 16 Prerender Safety:** Read URL query parameters inside `useEffect` via `window.location.search` rather than un-suspensed top-level `useSearchParams()`.

## Part III: 60-Term Robotics, Physical AI, PAM/RAG & CAD/PCB Glossary

### Robotics, LiDAR, Vision & Voice (1–20)

| # | Term | Definition in Eigenia TwinScan |
| --- | --- | --- |
| 1 | **2S LiPo** | Two-cell lithium-polymer battery (`6.6 V` empty, `7.4 V` nominal, `8.4 V` full) powering PuppyPi Pro (`src/robot/explorer_engine.py:40`). |
| 2 | **ALSA** | Advanced Linux Sound Architecture exposing WonderEcho Pro USB audio for `aplay`/`arecord` (`src/robot/voice_manager.py:781`). |
| 3 | **AprilTag 36h11** | High-contrast 2D fiducial marker; Tag `#0` anchors PuppyPi's Return-to-Home dock (`src/robot/explorer_engine.py:170`). |
| 4 | **Babylon.js 9** | Secondary PBR 3D WebGL engine (`@babylonjs/core ^9.37.2`) paired alongside Three.js on `/twin` (`frontend/src/components/twin3d/BabylonTwinCanvas.tsx:50`). |
| 5 | **BCM2712** | Broadcom quad-core Cortex-A76 SoC powering Raspberry Pi 5 (`src/robot/pi5_diagnostics.py:501`). |
| 6 | **Burst Stacking** | Aligning 3–5 camera snapshots (`stack_camera_burst`) via phase correlation to cut sensor noise (`src/lidar/composite_enhancer.py:126`). |
| 7 | **CLAHE** | Contrast-Limited Adaptive Histogram Equalization applied during image enhancement (`src/lidar/composite_enhancer.py:197`). |
| 8 | **CRC-8 (LD19)** | 8-bit cyclic redundancy check validating every 47-byte LD19 LiDAR packet (`src/lidar/ld19_parser.py:99`). |
| 9 | **CycloneDX HBOM/SBOM** | Hardware & Software Bill of Materials JSON generated for robot diagnostics (`src/robot/ssh_manager.py:858`, `src/twin/exporters.py:22`). |
| 10 | **Dark Zone** | Unobserved occlusion shadow computed from 2D LiDAR geometry and matched to a Next-Best-View waypoint (`src/lidar/dark_zones.py:22,71`). |
| 11 | **DDS (CycloneDDS)** | ROS 2 Humble middleware (`rmw_cyclonedds_cpp`) backing topic pub/sub (`src/robot/ssh_manager.py:2012`). |
| 12 | **Depth Anything V2** | Monocular ONNX depth model calibrated to true meters via LD19 LiDAR rays (`src/lidar/scene_reconstructor.py:234,304`). |
| 13 | **E-STOP** | Global emergency stop zeroing robot velocity and blocking `privileged_hw` tool calls (`src/api/routes_robots.py:1014`, `src/security/policy_gate.py:58`). |
| 14 | **Faster-Whisper** | Local CTranslate2 speech-to-text engine (`tiny.en`) powering offline `"Hey OX"` transcription (`src/robot/conversation_engine.py:185,274`). |
| 15 | **GDOP (Overwatch)** | Geometric Dilution of Precision advising multi-camera placement on `/overwatch` (`src/vision/overwatch_triangulator.py:214`). |
| 16 | **glTF 2.0 / `.glb`** | Binary 3D mesh + PBR material container exported for rooms and CAD previews (`src/lidar/scene_reconstructor.py:576,744`, `src/microbit/cad_kernel.py:962`). |
| 17 | **Guided Filter** | Edge-preserving He et al. filter aligning depth edges cleanly to RGB boundaries (`src/lidar/composite_enhancer.py:366`). |
| 18 | **Kalman Filter** | 4-state `[x, y, vx, vy]` constant-velocity tracker (`_KalmanTrack`) for moving radar targets (`src/lidar/motion_tracker.py:21,93`). |
| 19 | **LD19 ToF LiDAR** | 360° Time-of-Flight laser scanner streaming 10 Hz range packets (`src/lidar/ld19_parser.py:48,228`). |
| 20 | **Piper TTS & VFH** | Offline neural speech synthesis (`src/robot/voice_manager.py:599`) and Vector Field Histogram 5-sector obstacle avoidance (`src/robot/patrol_engine.py:51`). |

### Physical AI, Agent Orchestration & Telemetry (21–35)

| # | Term | Definition in Eigenia TwinScan |
| --- | --- | --- |
| 21 | **Software 1.0 vs. 2.0** | Split between deterministic code (CAD/ERC/PCB/MCAP/PolicyGate) and bounded LLM orchestration (`src/ai/tool_registry.py:76`). |
| 22 | **TwinScanToolRegistry** | Unified registry of 28 tools (`12` Hardware/CAD + `16` Robot MCP) gated by `PolicyGate` (`src/ai/tool_registry.py:76,267`). |
| 23 | **Co-Pilot Tool Loop** | Bounded 6-step OpenRouter function-calling loop with 6-turn rolling history and offline fallback (`src/microbit/ai_copilot.py:1123,1225`). |
| 24 | **Multimodal Visual Critic** | Analyses live Three.js canvas snapshots alongside deterministic ERC/DFM/collision telemetry (`src/microbit/multimodal_critic.py:125`). |
| 25 | **Datasheet Sandbox** | Isolated text/image extractor wrapping untrusted PDFs/text in `<untrusted_datasheet>` tags (`src/microbit/multimodal_critic.py:248`). |
| 26 | **OpenClaw MCP Server** | Streamable HTTP JSON-RPC 2.0 endpoint (`/api/agent/mcp`) exposing safe robot tools (`src/api/routes_agent.py:103`). |
| 27 | **AgentTraceCard** | Frontend card displaying per-tool `PolicyGate` decisions, latency (`duration_ms`), and 1-click Undo (`frontend/src/components/shared/AgentTraceCard.tsx:25`). |
| 28 | **ProactiveFixBanner** | UI banner surfacing Visual & DFM Critic findings with 1-click remediation actions (`frontend/src/components/shared/ProactiveFixBanner.tsx:17`). |
| 29 | **useCopilotAgent** | Headless React hook coordinating Co-Pilot chat, `pendingApproval` state, JIT lease replay, and visual review (`frontend/src/hooks/useCopilotAgent.ts:22`). |
| 30 | **Lab Architect** | Multi-board co-design engine with a 5-tier creativity dial (`CREATIVITY_TIERS`) and 4 personas (`src/ai/lab_architect.py:24`). |
| 31 | **Activatable Modules** | Modular workspace system (`5` modules, `5` presets) gating UI routes and background polling (`frontend/src/config/studioModules.ts:45`). |
| 32 | **Poller Gating (`needsRobotPolling`)** | Optimization pausing `/api/lidar/stream` WebSocket and robot probes when `robot_ops` and `spatial_twin` are off (`frontend/src/context/StudioModuleContext.tsx:233`, `frontend/src/context/StudioContext.tsx:442`). |
| 33 | **MCAP v0** | Pure-Python binary telemetry container (`\x89MCAP0\r\n`, IEEE CRC32 footer) compatible with Foxglove Studio (`src/telemetry/mcap_writer.py:16,67,199`). |
| 34 | **TelemetryRecorder** | Thread-safe `10 Hz` session recorder writing `.jsonl.gz` + `.meta.json` and exporting `.mcap` (`src/telemetry/recorder.py:16,152,307`). |
| 35 | **TelemetryPlaybackStudio** | `/playback` timeline scrubber rendering recorded LiDAR frames, waveforms, and `policy.audit` pins (`frontend/src/components/telemetry/TelemetryPlaybackStudio.tsx:63`). |

### PAM Security, Audit & Hybrid RAG / Knowledge Graph (36–48)

| # | Term | Definition in Eigenia TwinScan |
| --- | --- | --- |
| 36 | **PolicyGate** | Deterministic security airlock evaluating `read`, `mutate_sim`, and `privileged_hw` tool calls (`src/security/policy_gate.py:31,37`). |
| 37 | **Risk Tiers** | Three privilege levels (`read`, `mutate_sim`, `privileged_hw`) assigned to every `ToolSpec` (`src/security/policy_gate.py:18`, `src/ai/tool_registry.py:41`). |
| 38 | **Prompt-Injection Airlock** | `wrap_untrusted_text()` neutralizing closing-tag spoofing (`</label>`) before prompt interpolation (`src/security/policy_gate.py:22`). |
| 39 | **ZSP JIT Lease** | Zero-Standing-Privilege Just-In-Time approval token (`pam_jit_leases`, `60–3600 s` TTL) for hardware flashing or motion (`src/db/audit_store.py:188,540`). |
| 40 | **StepUpApprovalModal** | Human-in-the-loop dialog triggered on `step_up` decisions to mint a scoped JIT lease (`frontend/src/components/shared/StepUpApprovalModal.tsx:18`). |
| 41 | **SHA-256 Hash-Chained Audit** | Append-only event log chaining `prev_hash|id|actor|tool_name|decision|summary` from `GENESIS_HASH` (`src/db/audit_store.py:24-37`). |
| 42 | **Range Partitioning** | Monthly PostgreSQL `PARTITION BY RANGE (created_at)` layout on `studio_audit_events` (`src/db/audit_store.py:298-319`). |
| 43 | **Row-Level Security (RLS)** | PostgreSQL table isolation enabled on `studio_audit_events` (`src/db/audit_store.py:324`) and `studio_knowledge_chunks` (`src/data/knowledge_pipeline.py:282`). |
| 44 | **Bronze–Silver–Gold Pipeline** | Idempotent ETL normalizing catalogs, DFM specs, and enclosures into vector chunks (`src/data/knowledge_pipeline.py:62,306`). |
| 45 | **Feature Hashing (`64-d`)** | Deterministic `blake2b` word + char-trigram L2-normalized embedding (`compute_feature_embedding`) (`src/data/knowledge_pipeline.py:34`). |
| 46 | **HNSW Index (`pgvector`)** | Hierarchical Navigable Small World cosine index (`m=16, ef_construction=64`) on `studio_knowledge_chunks` (`src/data/knowledge_pipeline.py:278`). |
| 47 | **Hybrid Ranking** | Weighted retrieval combining `0.65 * cosine + 0.35 * lexical + 0.08 * board_boost` (`src/data/knowledge_pipeline.py:226-231`). |
| 48 | **`G_CPDT` Knowledge Graph** | Neo4j 5 cyber-physical digital twin graph linking spaces, equipment, `NEAR` edges, and board compatibility (`src/graph/neo4j_store.py:36`, `src/data/knowledge_pipeline.py:387`). |

### CAD, DFM, Electronics & Carrier PCB Fabrication (49–60)

| # | Term | Definition in Eigenia TwinScan |
| --- | --- | --- |
| 49 | **ERC (Electrical Rule Check)** | Deterministic pin, voltage (`3.3 V` vs `5 V`), and I2C conflict checker (`evaluate_interface_connection`) (`src/microbit/interface_rules.py:72`). |
| 50 | **`manifold3d` CSG Kernel** | Guaranteed-watertight 3D solid boolean engine (`join`, `cut`, `intersect`) evaluating the Feature Tree (`src/microbit/cad_kernel.py:440`). |
| 51 | **`build123d` BREP / `.STEP`** | Boundary-representation kernel exporting ISO 10303-21 `.step` CAD files (`export_cad_step_bytes`) (`src/microbit/cad_kernel.py:761`). |
| 52 | **3D Interference Check** | Exact solid intersection (`enclosure_mf ^ part_mf`) flagging overlaps `>1.5 mm^3` (`check_cad_collisions`) (`src/microbit/cad_kernel.py:1051,1103`). |
| 53 | **Auto-Clear Pockets** | Automated CSG `cut` carving material-tolerance pockets around colliding components (`auto_clear_cad_collisions`) (`src/microbit/cad_kernel.py:1132`). |
| 54 | **Split-Lid Tongue & Groove** | Horizontal `1.6 mm` stepped mating lip + countersunk M3 lid bores (`_split_manifold_parts`) (`src/microbit/cad_kernel.py:565`). |
| 55 | **Heat-Set Boss** | Parametric standoff sized to M2/M2.5/M3 brass threaded inserts (`HEAT_SET_INSERTS`) (`src/microbit/cad_kernel.py:242`). |
| 56 | **3MF Core Spec v1.2.3** | Compressed XML 3D manufacturing archive exported natively by `_export_3mf_bytes()` (`src/microbit/cad_kernel.py:500`). |
| 57 | **DFM Material Profiles** | Seven filament/resin specs (`pla_plus`, `petg`, `abs`, `asa`, `tpu_95a`, `pa_cf`, `sla_tough`) governing wall thickness, shrinkage, and overhang heatmaps (`src/microbit/print_materials.py:11`, `src/microbit/cad_kernel.py:969`). |
| 58 | **Manhattan 2-Layer Router** | Orthogonal carrier PCB router placing horizontal traces on `F.Cu`, vertical traces on `B.Cu`, and `0.6 mm` vias (`src/microbit/pcb_exporter.py:52,193`). |
| 59 | **RS-274X Gerber & Excellon** | Fabrication ZIP bundling `.gtl/.gbl/.gts/.gbs/.gto/.gbo/.gko`, `.drl` drill, and JLCPCB BOM/CPL CSVs (`src/microbit/pcb_exporter.py:443`). |
| 60 | **KiCad `.kicad_pcb` & React Flow 13** | Editable KiCad 8/9 S-expression export (`src/microbit/pcb_exporter.py:484`) paired with `@xyflow/react` 13 diagrams (`frontend/src/components/shared/StudioFlowShell.tsx:31`). |

## References

- Backend Dependency Manifest (`requirements.txt:1-28`) and Container Image (`Dockerfile.backend:1`)
- Frontend Dependency Manifest (`frontend/package.json:1-36`)
- FastAPI Factory & Zero `main.py` Entrypoint (`src/app/factory.py:1,179`)
- 40-Scenario CI Evaluation & Red-Team Suite (`tests/eval_twinscan_pillars.py:1-250`)
- Activatable Modules & Presets (`frontend/src/config/studioModules.ts:45,310`)
- Hardware/CAD & PCB Fabrication Modules (`src/microbit/cad_kernel.py:440`, `src/microbit/pcb_exporter.py:52`)
