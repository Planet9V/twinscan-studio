---
title: "Principal-Level Architecture Guide"
description: "Architectural analysis of Eigenia TwinScan v2.5.0: Software 1.0 deterministic physics/CAD/PCB/MCAP/security vs Software 2.0 bounded LLM tool orchestration, SHA-256 hash-chained AuditStore, Hybrid pgvector + Neo4j G_CPDT, and key design tradeoffs."
category: "Onboarding"
audience: "Principal & Senior Engineers"
---

# Principal-Level Architecture Guide

This guide equips senior and principal engineers to grasp Eigenia TwinScan `v2.5.0`'s mental model, security invariants, storage architecture, and engineering tradeoffs before diving into the codebase.

## The ONE Core Architectural Insight

**Keep all physical reality, safety reflexes, CAD/PCB geometry, and privilege enforcement in deterministic Software 1.0 engines — and constrain Software 2.0 LLMs strictly to proposing bounded, schema-validated tool calls across an airlocked `PolicyGate`.**

Eigenia TwinScan `v2.5.0` fuses two distinct worlds:
1. **Cyber-Physical Robotics Offloading:** The quadruped SBC (Raspberry Pi 5 on PuppyPi Pro) stays a lean real-time ROS 2 Humble I/O and safety reflex bus (`src/robot/ssh_manager.py:2431`), while heavy perception (Depth Anything V2, YOLO11n, YuNet/SFace, Faster-Whisper, Piper TTS, RANSAC/Kalman) runs asynchronously on the workstation Docker host (`src/app/factory.py:179`, `src/api/state.py:77`).
2. **Software 1.0 vs. Software 2.0 Separation:** Every LLM capability — the Hardware/CAD Co-Pilot (`run_microbit_copilot_turn` at `src/microbit/ai_copilot.py:1123`), Multimodal Visual Critic (`run_visual_layout_critic` at `src/microbit/multimodal_critic.py:125`), Datasheet Extractor (`extract_component_from_datasheet` at `src/microbit/multimodal_critic.py:248`), Lab Architect (`src/ai/lab_architect.py:1`), and OpenClaw MCP Bridge (`src/api/routes_agent.py:103`) — can only mutate state or touch hardware through `TwinScanToolRegistry` (`src/ai/tool_registry.py:76`) and `PolicyGate` (`src/security/policy_gate.py:31`).

| Plane | Software 1.0 (Deterministic Invariants) | Software 2.0 (Bounded LLM Orchestration) |
| --- | --- | --- |
| **Electrical & Pins** | `evaluate_interface_connection()` ERC rules (`src/microbit/interface_rules.py:72`) | Proposes `add_part` / `wire_pin` tool calls via `TwinScanToolRegistry` (`src/ai/tool_registry.py:88`) |
| **Mechanical CAD** | `manifold3d` CSG booleans, collision checks, Split-Lid, `build123d` BREP `.step` (`src/microbit/cad_kernel.py:440,761,1051`) | Calls `build_pro_case`, `add_cad_feature`, `auto_clear_collisions` (`src/ai/tool_registry.py:148,217`) |
| **PCB Fabrication** | 2-layer Manhattan router, 4-rule DRC, RS-274X Gerbers, `.kicad_pcb` (`src/microbit/pcb_exporter.py:52,443,484`) | Reads DRC/layout summaries; never emits raw unvalidated Gerber coordinates |
| **Telemetry & Replay** | Pure-Python MCAP v0 framing + IEEE CRC32 (`src/telemetry/mcap_writer.py:67`), `TelemetryRecorder` (`src/telemetry/recorder.py:16`) | Queries session playback or triggers `policy.audit` event annotations |
| **Security & PAM** | `PolicyGate.evaluate()` risk tiers, E-STOP dominance, ZSP JIT leases, `wrap_untrusted_text()` (`src/security/policy_gate.py:22,37`), SHA-256 `AuditStore` (`src/db/audit_store.py:27`) | Never bypasses `step_up`; pauses for human `StepUpApprovalModal` (`frontend/src/components/shared/StepUpApprovalModal.tsx:18`) |
| **Knowledge & Graph** | 64-d deterministic feature hashing + `pgvector` HNSW + Neo4j `G_CPDT` (`src/data/knowledge_pipeline.py:34,248`, `src/graph/neo4j_store.py:36`) | Consumes top-k retrieved context chunks injected into system prompt (`src/microbit/ai_copilot.py:1170`) |

### Bounded Software 2.0 Execution Loop (Python Reference Flow)

The exact runtime boundary enforced in `TwinScanToolRegistry.execute_hardware_tool` (`src/ai/tool_registry.py:296`) and `PolicyGate.evaluate` (`src/security/policy_gate.py:37`):

```python
# Actual execution path in src/ai/tool_registry.py:296 + src/security/policy_gate.py:37
# 1. Pre-flight deterministic electrical ERC for add_part / wire_pin
electrical_verdict = evaluate_interface_connection(
    board_id=board_id,
    accessory_id=part_spec["id"],
    target_pin=target_pin,
    existing_attachments=atts,
)

# 2. Deterministic PolicyGate evaluation (E-STOP -> ERC -> ZSP JIT Lease -> ERC Warn)
gate = self.policy_gate.evaluate(
    name,
    spec.risk_tier,          # "read" | "mutate_sim" | "privileged_hw"
    actor=actor,
    project_id=pid,
    resource_id=pid,
    lease_id=lease_id,
    electrical_verdict=electrical_verdict,
    estop_active=estop_active,
)
# Every evaluation (permit, warn, step_up, deny) is appended to SHA-256 hash-chained AuditStore.
if not gate["allowed"]:
    return {"ok": False, "decision": gate["decision"], "pending_approval": ...}

# 3. Only if permitted/warned does the deterministic handler mutate project state
res = spec.handler(args, proj_copy)
```

## System Architecture Diagram (`v2.5.0`)

```mermaid
flowchart TB
  subgraph Edge["Edge Hardware Bus"]
    PI5["PuppyPi Pro Pi 5<br>ROS 2 Humble + LD19 + WonderEcho<br>src/robot/ssh_manager.py:2431"]
    MCU["micro:bit v2.21 / ESP32 / Pi Zero 2 W<br>DAPLink + USB Gadget<br>src/devices/microbit_bridge.py:113"]
  end

  subgraph Soft2["Software 2.0: Bounded AI & MCP"]
    COPILOT["AI Co-Pilot (6-Turn Tool Loop)<br>src/microbit/ai_copilot.py:1123"]
    CRITIC["Visual Critic & Datasheet Sandbox<br>src/microbit/multimodal_critic.py:125"]
    MCP["OpenClaw MCP JSON-RPC 2.0<br>src/api/routes_agent.py:103"]
  end

  subgraph Soft1["Software 1.0: Deterministic Engines (src/app/factory.py:179)"]
    REG["TwinScanToolRegistry (28 Tools)<br>src/ai/tool_registry.py:76"]
    GATE["PolicyGate & Prompt Airlock<br>src/security/policy_gate.py:31"]
    STATE["TwinScanRuntimeState (LiDAR/ROS2)<br>src/api/state.py:77"]
    CAD["manifold3d + build123d + PCB Fab<br>src/microbit/cad_kernel.py:440<br>src/microbit/pcb_exporter.py:52"]
    MCAP["TelemetryRecorder + MCAP v0<br>src/telemetry/recorder.py:16<br>src/telemetry/mcap_writer.py:67"]
  end

  subgraph Persist["Persistence & Hybrid Knowledge"]
    PG["PostgreSQL 18 + pgvector HNSW<br>Partitioned AuditStore + RLS<br>src/db/audit_store.py:278<br>src/data/knowledge_pipeline.py:248"]
    NEO["Neo4j 5 G_CPDT Graph<br>src/graph/neo4j_store.py:36"]
  end

  subgraph Web["Next.js 16 Studio (:3000)"]
    MODS["StudioModuleContext (Poller Gate)<br>frontend/src/context/StudioModuleContext.tsx:73"]
    CTX["StudioContext (Shared WS + E-STOP)<br>frontend/src/context/StudioContext.tsx:131"]
    UI["Three.js 0.187 + Babylon 9 + React Flow 13"]
  end

  Edge <-->|"ROSBridge :9090 + PTY SSH :22"| STATE
  COPILOT --> REG
  CRITIC --> GATE
  MCP --> REG
  REG --> GATE
  REG --> CAD
  GATE --> PG
  STATE --> MCAP
  CAD --> PG
  PG <--> NEO
  MODS -->|"needsRobotPolling"| CTX
  CTX <-->|"REST + WS /api/lidar/stream"| Soft1
  CTX --> UI

  style Edge fill:#161b22,stroke:#30363d,color:#e6edf3
  style Soft2 fill:#161b22,stroke:#30363d,color:#e6edf3
  style Soft1 fill:#161b22,stroke:#30363d,color:#e6edf3
  style Persist fill:#161b22,stroke:#30363d,color:#e6edf3
  style Web fill:#161b22,stroke:#30363d,color:#e6edf3
  classDef nodeStyle fill:#2d333b,stroke:#6d5dfc,color:#e6edf3,stroke-width:1.5px;
  class PI5,MCU,COPILOT,CRITIC,MCP,REG,GATE,STATE,CAD,MCAP,PG,NEO,MODS,CTX,UI nodeStyle;
```

## Security, PolicyGate & JIT Step-Up Sequence

Every tool call in `TwinScanToolRegistry` (`src/ai/tool_registry.py:76`) classifies into one of three risk tiers defined in `src/security/policy_gate.py:18`:
- **`read`** (e.g., `check_collisions`, `get_robot_status`) — executes immediately and logs to `AuditStore`.
- **`mutate_sim`** (e.g., `add_part`, `build_pro_case`, `auto_clear_collisions`) — runs pre-flight ERC rules (`src/microbit/interface_rules.py:72`) first; an invalid pin (such as wiring an I2C OLED to analog `P0`) returns `deny` before any project mutation (`src/ai/tool_registry.py:330-353`, `src/security/policy_gate.py:63`).
- **`privileged_hw`** (e.g., `request_deploy`, `run_body_action`, `start_autonomous_explore`, `return_to_home`, `walk_distance`, `turn_angle` at `src/ai/tool_registry.py:29-37,244`) — blocked by global E-STOP (`src/security/policy_gate.py:58`), and otherwise requires an unrevoked, unexpired Zero-Standing-Privilege (ZSP) JIT lease in `pam_jit_leases` (`src/db/audit_store.py:540`) scoped to `tool_name` and optional `resource_id`. Without one, `PolicyGate` returns `step_up`, triggering `StepUpApprovalModal` (`frontend/src/components/shared/StepUpApprovalModal.tsx:18`) via `useCopilotAgent` (`frontend/src/hooks/useCopilotAgent.ts:82`).

```mermaid
sequenceDiagram
  autonumber
  participant User as Operator / Browser
  participant Hook as useCopilotAgent.ts:37
  participant Copilot as run_microbit_copilot_turn<br>ai_copilot.py:1123
  participant Reg as TwinScanToolRegistry<br>tool_registry.py:296
  participant Gate as PolicyGate.evaluate<br>policy_gate.py:37
  participant Audit as PostgresAuditStore<br>audit_store.py:278

  User->>Hook: "Deploy firmware to connected micro:bit"
  Hook->>Copilot: POST /api/microbit/projects/{id}/copilot
  Copilot->>Copilot: wrap_untrusted_text("user_input", msg)
  Copilot->>Reg: execute_hardware_tool("request_deploy", args, proj)
  Reg->>Gate: evaluate("request_deploy", "privileged_hw", lease_id=None)
  Gate->>Audit: get_active_lease("request_deploy", resource_id=pid)
  Audit-->>Gate: None (no active JIT lease)
  Gate->>Audit: append_event(decision="step_up", prev_hash -> SHA-256)
  Gate-->>Reg: allowed=False, decision="step_up", requires_approval=True
  Reg-->>Copilot: pending_approval (scope="request_deploy", ttl=600s)
  Copilot-->>Hook: 200 OK with pending_approvals[0]
  Hook-->>User: Render StepUpApprovalModal (Scope + TTL + Justification)
  User->>Hook: Approve & submit justification
  Hook->>Audit: POST /api/policy/leases -> create_lease(ttl=600s)
  Hook->>Copilot: Replay turn with granted lease_id
  Copilot->>Reg: execute_hardware_tool("request_deploy", lease_id=lease_id)
  Reg->>Gate: evaluate(...) -> active lease verified -> "permit"
  Gate->>Audit: append_event(decision="permit", lease_id=lease_id)
  Reg-->>User: client_action="deploy" + AgentTraceCard trace
```

## Persistence: Partitioned Audit, Hybrid `pgvector` & Neo4j `G_CPDT`

1. **Tamper-Evident Audit & ZSP Leases (`src/db/audit_store.py:278`):**
   - `PostgresAuditStore.initialize()` creates `studio_audit_events` as a PostgreSQL 18 `PARTITION BY RANGE (created_at)` table with an active monthly partition (`studio_audit_events_YYYY_MM`) and a `DEFAULT` partition, enables Row-Level Security (`ENABLE ROW LEVEL SECURITY` with `studio_audit_local_all` policy at `src/db/audit_store.py:324-334`), and provisions `pam_jit_leases` (`src/db/audit_store.py:336`).
   - Each event computes `SHA-256(prev_hash|id|actor|tool_name|decision|summary)` chained from `GENESIS_HASH` (`"0" * 64`, `src/db/audit_store.py:24-37`). `verify_chain()` (`src/db/audit_store.py:463`) walks all rows chronologically and flags any broken link or modified field via `GET /api/policy/audit/verify` (`src/api/routes_policy.py:130`).
2. **Bronze -> Silver -> Gold Hybrid Knowledge Pipeline (`src/data/knowledge_pipeline.py:62,248`):**
   - `build_silver_knowledge_records()` transforms `BOARD_PROFILES`, `MICROBIT_ACCESSORIES`, `PRINT_MATERIALS`, `PRINTER_PROFILES`, and saved `cad_document` projects into normalized Silver documents (`src/data/knowledge_pipeline.py:62-157`).
   - `PostgresKnowledgeStore` embeds each record into `vector(64)` inside `studio_knowledge_chunks` indexed by `idx_knowledge_hnsw_cos` (`USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)`) with RLS enabled (`src/data/knowledge_pipeline.py:267-292`).
   - `sync_compatibility_graph()` (`src/data/knowledge_pipeline.py:387`) projects `:HardwareBoard` and `:Component` nodes with `COMPATIBLE_WITH` / `REQUIRES_LEVEL_SHIFTER` relationships into Neo4j 5 alongside the facility/equipment `G_CPDT` ontology in `src/graph/neo4j_store.py:36`.
3. **Activatable Module Poller Gating (`frontend/src/context/StudioModuleContext.tsx:233`):**
   - Five modules (`robot_ops`, `spatial_twin`, `hardware_cad`, `ai_cognition`, `core_system`) and five presets (`guided_starter` default, `hardware_maker`, `robot_operator`, `spatial_scanner`, `full_studio`) are declared in `frontend/src/config/studioModules.ts:45,310` and persisted via `/api/studio/modules` (`src/api/routes_modules.py:244`).
   - `StudioModuleContext` derives `needsRobotPolling = activeModules.includes("robot_ops") || activeModules.includes("spatial_twin")` (`frontend/src/context/StudioModuleContext.tsx:233`). When a maker selects `hardware_maker`, `StudioContext` skips `refreshRobots()`, `fetchLidarSnapshot()`, and opening `WebSocket(/api/lidar/stream)` (`frontend/src/context/StudioContext.tsx:379,442`), eliminating background LAN/WebSocket noise during pure electronics/CAD work.

## Key Architectural Tradeoffs (`v2.5.0`)

| Decision | Chosen Approach | Rejected Alternative | Why & Known Consequence |
| --- | --- | --- | --- |
| **Telemetry Container** | Pure-Python MCAP v0 unchunked writer/reader (`src/telemetry/mcap_writer.py:67,199`) | External `mcap` C++/Zstd bindings | Zero native build wheels in `requirements.txt` and guaranteed Foxglove Studio compatibility (`\x89MCAP0\r\n`, Schema `0x03`, Channel `0x04`, Message `0x05`, DataEnd `0x0F`, Footer `0x02` IEEE CRC32). Trades Zstd chunk compression for simplicity; mitigated by subsampling LiDAR snapshots to `<=180` points at `10 Hz` in `TelemetryRecorder` (`src/telemetry/recorder.py:71`). |
| **Carrier PCB Routing** | Orthogonal 2-layer Manhattan router (`F.Cu` horizontal / `B.Cu` vertical) + `.kicad_pcb` handoff (`src/microbit/pcb_exporter.py:52,484`) | Embedding a full autorouter daemon (Freerouting/Java) | Deterministic `<5 ms` layout, 4-rule DRC (`0.15 mm` min trace, `0.30 mm` min drill, `0.50 mm` edge, unrouted nets), and instant JLCPCB RS-274X Gerber ZIP + Excellon `.drl` (`src/microbit/pcb_exporter.py:287,443`). Fixed single-bend channels are suboptimal for dense high-speed buses; mitigated by exporting an editable KiCad 8/9 S-expression `.kicad_pcb` (`src/microbit/pcb_exporter.py:484`). |
| **Knowledge Embeddings** | Deterministic `64-d` L2-normalized `blake2b` word + char-trigram hashing + lexical hybrid (`src/data/knowledge_pipeline.py:34,226`) | Cloud-only `1536-d` OpenRouter embeddings for catalog RAG | Runs in `<1 ms` completely offline, requires zero model downloads, and gives deterministic `pytest` assertions (`0.65 * cosine + 0.35 * lexical + 0.08 * board_boost`). Trades deep synonym recall for offline determinism; cloud `1536-d` embeddings remain available for equipment enrichment (`src/app/config.py` / `src/api/state.py:190`). |
| **Dual Store Parity** | `Protocol` + `InMemory*` + `Postgres*` stores across Twin, Robot, AI, Audit, and Knowledge (`src/db/audit_store.py:40`, `src/data/knowledge_pipeline.py:160`) | Docker-only Postgres tests or SQLite shims | All `302` pytest tests (`272` unit/API + `30` `eval_twinscan_pillars.py` scenarios) run deterministically in seconds without Postgres/Neo4j; requires keeping DDL and `InMemory*` semantics aligned. |
| **CAD Solid + BREP Split** | `manifold3d` + `trimesh` for interactive CSG/collisions/GLB/STL/3MF + `build123d` for ISO 10303-21 `.step` (`src/microbit/cad_kernel.py:440,761,1051`) | Single OpenCASCADE kernel for every viewport slider | `manifold3d` delivers fast guaranteed-watertight booleans (`join`/`cut`/`intersect`), `^` interference checks (`>1.5 mm^3`), and 1.6 mm stepped Split-Lid export (`src/microbit/cad_kernel.py:565`), while `build123d` handles industrial `.step` BREP export on demand. |
| **SSH & Actuation Safety** | Stdlib `pty` + base64 Python (`src/robot/ssh_manager.py:746`), E-STOP precedence (`src/security/policy_gate.py:58`), live-only LiDAR patrol (`src/robot/patrol_engine.py:153`) | `paramiko` / `asyncssh` or simulator fallback during live patrol | Zero extra SSH deps and zero shell injection; physical robots never trust simulated walls and halt if `/scan` goes stale. |

## Strategic Reading Order for Principal Engineers

Read these files in order to trace the entire `v2.5.0` architecture end-to-end:

1. `src/app/factory.py:179` — `create_app()`, store initialization with graceful `InMemory*` fallback (`_init_audit_store`, `_init_knowledge_store`), lifespan tasks, and all 19 mounted routers.
2. `src/api/state.py:77` — `TwinScanRuntimeState`, `process_scan()`, `TelemetryRecorder` hook (`src/api/state.py:282`), and `start_robot_ros2_bridge()` (`src/api/state.py:345`).
3. `src/security/policy_gate.py:22` & `src/db/audit_store.py:27` — `wrap_untrusted_text()`, `PolicyGate.evaluate()`, SHA-256 hash chaining, partitioned `studio_audit_events` with RLS, and `pam_jit_leases`.
4. `src/ai/tool_registry.py:76` & `src/microbit/ai_copilot.py:1123` — `TwinScanToolRegistry` (28 unified tools), pre-flight ERC checks, and the 6-turn OpenRouter tool loop.
5. `src/microbit/cad_kernel.py:440` & `src/microbit/pcb_exporter.py:52` — Watertight `manifold3d` Feature Tree evaluation, Split-Lid & `build123d` `.step`, plus 2-layer Manhattan PCB routing, DRC, Gerbers, and `.kicad_pcb`.
6. `src/data/knowledge_pipeline.py:62` & `src/graph/neo4j_store.py:36` — Bronze/Silver/Gold `vector(64)` HNSW RAG pipeline and Neo4j `G_CPDT` compatibility projection.
7. `src/telemetry/mcap_writer.py:67` & `src/telemetry/recorder.py:16` — Pure-Python MCAP v0 binary framing/parsing and `.jsonl.gz` session recording.
8. `frontend/src/context/StudioModuleContext.tsx:73`, `frontend/src/context/StudioContext.tsx:131`, & `frontend/src/hooks/useCopilotAgent.ts:22` — Poller-gated modular workspaces, shared WebSocket stream, and JIT step-up approval UX.

## References

- Application Factory & Lifespan (`src/app/factory.py:179`)
- Runtime State & ROS 2 Bridge (`src/api/state.py:77`)
- Unified 28-Tool Registry (`src/ai/tool_registry.py:76`)
- PolicyGate & Delimiter Airlock (`src/security/policy_gate.py:31`)
- Partitioned Audit Store & JIT Leases (`src/db/audit_store.py:278`)
- Hybrid `pgvector` Knowledge Pipeline (`src/data/knowledge_pipeline.py:248`)
- Pure-Python MCAP v0 Codec (`src/telemetry/mcap_writer.py:67`)
- CSG CAD Kernel & PCB Exporter (`src/microbit/cad_kernel.py:440`, `src/microbit/pcb_exporter.py:52`)
- Activatable Modules & Poller Gate (`frontend/src/context/StudioModuleContext.tsx:73`)
