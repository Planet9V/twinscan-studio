# Product Marketing Context

*Last updated: 2026-11-30 (v2.6.0)*

## Product Overview
**One-liner:** One modular, local-first Docker workbench to drive real robots, replay `.mcap` telemetry, scan rooms into exportable 3D digital twins, and design-to-fab across **7 Hardware Bases** (including Seeed Studio XIAO MG24 Sense, micro:bit v2.2, Raspberry Pi 5/4B/Zero 2 W, PuppyPi Pro, and Universal 40-Pin Pi) with 2-layer Carrier PCBs and a policy-gated AI copilot.
**What it does:** TwinScan Studio unifies ROS 2 robot control, Foxglove-compatible `.mcap` telemetry playback, live LD19 LiDAR + camera 3D room reconstruction, multi-camera overwatch, and an end-to-end 3D Hardware/EDA/CAD + 2-layer RS-274X Gerber/KiCad PCB studio inside 5 activatable workspace modules (`Guided Starter`, `Hardware Maker`, `Robot Operator`, `Spatial Scanner`, `Full Studio`). Its `PolicyGate` airlock, 28-tool copilot, multimodal 3D visual review, and hybrid `pgvector` + Neo4j RAG run locally with zero cloud lock-in.
**Product category:** Local-First Robotics Digital Twin & AI Hardware Prototyping Studio (bridging Robotics Ops/Visualization and AI CAD/EDA).
**Product type:** Self-hosted Open-Source Software (Apache 2.0) deployed locally via Docker Compose (`Python 3.13` / `Next.js 16` / `PostgreSQL 18 + pgvector` / `Neo4j 5`).
**Business model:** Open-source core (Apache 2.0) + 50-spot Early Bird Maker Founders pass; commercial expansion path via Pro/Team self-hosted hardware packs, enterprise PAM/audit compliance packs, and managed team sync.

## Target Audience
**Target companies:** Independent robotics makers, university & STEM robotics laboratories, embedded/hardware R&D prototyping teams (1–25 engineers), and Raspberry Pi / ROS 2 product studios that avoid cloud lock-in or GPU workstation taxes.
**Decision-makers:** Lead Robotics Engineer, Makerspace / University Lab Director, Hardware Prototype Architect, Solo Technical Founder.
**Primary use case:** Go from unboxing a robot or sensor kit to 3D room mapping, autonomous patrol, custom wired electronics, and a 3D-printable `.STEP`/`.3MF` enclosure in one browser tab—with zero required cloud accounts.
**Jobs to be done:**
- Replace fragile SSH, RViz, camera-script, and CAD tool sprawl with a single reboot-resilient local LAN cockpit.
- Turn raw datasheets, dev boards, and sensors into ERC-verified schematics and collision-free 3D-printable enclosures in hours instead of weeks.
- Let an AI copilot accelerate wiring, CAD modeling, and robot execution without risking shorted GPIO pins, prompt-injected hardware commands, or unaudited physical actuation.
**Use cases:**
- Live Hiwonder PuppyPi Pro / ROS 2 Humble room scanning (`2.16 cm` fusion RMSE) and frontier autonomous patrol with low-battery Return-to-Home.
- Multi-camera WebRTC + Raspberry Pi 5 4K Overwatch fusion with live GDOP placement advisor and AprilTag/homography extrinsics.
- Concept-to-prototype hardware lab across **7 Hardware Bases** (`Seeed Studio XIAO MG24 Sense` over Mac USB/WebSerial/PlatformIO `.zip`, `BBC micro:bit v2.2`, `Raspberry Pi 5`, `Raspberry Pi 4 Model B`, `PuppyPi Pro + LD19 LiDAR`, `Raspberry Pi Zero 2 W`, and `Universal 40-Pin Linux Pi`) exporting `.STEP`, stepped split-lid `.STL`/`.3MF`, `1:1 .SVG` drill guides, `bom.csv`, and `wire_cut_list.csv`.
- Policy-gated hardware/robot AI agent workflows via `TwinScanToolRegistry` (28 tools), `AI Visual Review`, `Datasheet-to-Part`, and MCP stdio/HTTP bridges.

## Personas
| Persona | Cares About | Challenge | Value We Promise |
|---------|-------------|-----------|------------------|
| **Maker / Indie Roboticist** | Speed from idea to working hardware, zero cloud fees, running on an existing laptop | Juggling KiCad + Fusion + RViz + SSH + ad-hoc Python scripts; brittle ROS setup after reboots | 3-command Docker stack handling ROS 2 auto-boot, 3D room twins, schematic ERC, and `.STEP`/`.3MF` enclosures in one UI |
| **Robotics / STEM Lab Lead** | Hardware safety, reproducibility across cohorts, no student cloud signups | Students miswire 3.3V/5V pins, lose code/configs, or trigger unsafe robot motion | Simulator-first boot, `PERMIT/WARN/DENY` electrical rules, `0.5 s` server-side dead-man switch, global E-STOP, and JIT step-up approvals |
| **Embedded / R&D Prototyper** | Turnaround time on fixture/enclosure prototypes, BOM accuracy, keeping IP local | Cloud EDA tools lock IP on external servers and meter AI credits per routing action | Self-hosted Postgres/Neo4j RAG, sandboxed Datasheet-to-Part extraction, multimodal 3D Visual Review, and 1-click Maker Release `.ZIP` |

## Problems & Pain Points
**Core problem:** Robotics and hardware engineering remain fractured across two disconnected toolchains: robot observability/fleet tools cannot model enclosures or verify GPIO wiring, while EDA/CAD suites cannot operate a physical robot, read live Pi 5 PMIC rails, or reconstruct a 3D room from LiDAR.
**Why alternatives fall short:**
- Cloud robotics platforms charge per-device/bandwidth overages or keep fleet control planes in proprietary clouds.
- Cloud AI EDA tools leak proprietary hardware specs off-premise and burn metered compute credits on exploratory edits.
- GPU-heavy simulation suites demand RTX 4080+ Linux/Windows workstations and lack maker-friendly enclosure CAD or direct physical hardware brought-up flows.
- Legacy DIY stacks break after Wi-Fi drops, `/dev/video*` permission resets, or multi-instance LD19 serial locks.
**What it costs them:** Days lost debugging ROS bridges and broken enclosures, ruined sensors from unguarded voltage/bus conflicts, unexpected filament/bracket reprints, and recurring SaaS/GPU spend.
**Emotional tension:** Frustration that modern "Physical AI" tools force makers to surrender local privacy, buy expensive GPUs, or hand unchecked hardware authority to an unpredictable LLM.

## Competitive Landscape
- **Direct (Robotics Visualization & Fleet Data): Foxglove (`foxglove.dev`)** — Industry-standard ROS 2/MCAP 3D visualization and playback platform; falls short because open-source Studio was frozen at `v1.87.0` (early 2024), modern data features cost `$20/mo + usage` (Enterprise required for self-hosted storage), and it offers zero EDA wiring or 3D enclosure CAD authoring.
- **Direct (Modular Robotics Infrastructure): Viam (`viam.com`)** — Open-source on-device `viam-server` (AGPL-3.0) great for Raspberry Pi hardware abstraction and cloud OTA fleets; falls short because fleet management/data UIs live in Viam's commercial cloud with usage-based scaling, and it lacks native room 3D mesh reconstruction or interactive schematic/CSG enclosure design.
- **Secondary (AI-Native Hardware EDA/CAD): Flux.ai (`flux.ai`)** — Strongest browser-based AI schematic, datasheet, and PCB layout copilot (`~$20–30+/editor/mo` + metered AI Compute Units); falls short because it is cloud-only SaaS with no local Docker option, no live robot teleop/LiDAR digital twin, and no PAM/E-STOP physical actuation airlock.
- **Indirect (Industrial Sim-to-Real Digital Twin): NVIDIA Isaac Sim / Omniverse** — Gold-standard OpenUSD, RTX ray-tracing, and PhysX/Isaac Lab GPU reinforcement learning; falls short for everyday makers and labs because an NVIDIA RTX GPU with RT Cores (16 GB+ VRAM recommended) and 32–64 GB RAM are mandatory—locking out Apple Silicon laptops, standard mini-PCs, and fast enclosure CAD workflows.

## Differentiation
**Key differentiators:**
- **Activatable Modular Workspace (`5` Modules, `19` Workspaces, `5` Presets):** Live ROS 2 control + Foxglove `.mcap` Telemetry Playback + 2.16 cm LiDAR room fusion + Multi-Cam Overwatch + KiCad-style ERC Schematic + `manifold3d`/`build123d` CAD + 2-Layer Carrier PCB Gerber/KiCad export—toggleable by workflow with lazy loading and robot poller gating.
- **PAM-Grade AI Safety Airlock (`PolicyGate` + Hash-Chained `AuditStore`):** Every AI tool and CLI call runs through risk tiers (`read` / `mutate_sim` / `privileged_hw`), ERC validation, E-STOP overrides, `<untrusted_*>` prompt-injection firewalls, JIT leases, and a SHA-256 hash-chained Postgres audit ledger (`/api/policy/audit/verify`).
- **Multimodal Critic + Sandboxed Datasheet-to-Part:** One-click Three.js **AI Visual Review** paired with 1-click fixes (`ProactiveFixBanner`) plus safe datasheet-to-custom-part + driver synthesis.
- **Local-First on Any Laptop (`$0`, Apache 2.0):** Zero mandatory cloud accounts; runs on Mac, Linux, or Windows WSL2 without an RTX GPU, and falls back to built-in simulator mode with zero physical hardware attached.
**How we do it differently:** v2.5.0 organizes 19 routes and heavy panels into 5 activatable modules + 22 submodules on top of our 28-tool `TwinScanToolRegistry`, centralized `PolicyGate`, shared React copilot primitives (`AgentTraceCard`, `StepUpApprovalModal`, `ProactiveFixBanner`), pure-Python MCAP & Gerber/KiCad engines, and hybrid `pgvector` + Neo4j RAG pipeline.
**Why that's better:** Makers iterate faster than using 5 separate tools, while robotics labs get deterministic engineering checks and cryptographic accountability before an AI touches hardware.
**Why customers choose us:** They own the hardware, the data, the 3D models, and the safety policies—at `$0` license cost and three Docker commands.

## Objections
| Objection | Response |
|-----------|----------|
| "Can it replace KiCad or Altium for complex 6-layer PCBs?" | No—TwinScan specializes in module/board integration, GPIO/I2C/SPI electrical rules, and 3D-printable enclosures (`.STEP`/`.3MF`), complementing PCB fab tools rather than replacing custom copper-trace EDA. |
| "Do I have to own a PuppyPi Pro or RTX GPU?" | No—if no robot is on LAN, TwinScan boots directly into its simulator with synthetic rooms and targets, and supports BBC micro:bit v2.2, Raspberry Pi 5, Pi Zero 2 W, and standard webcams on any modern laptop. |
| "Is letting an AI copilot mutate my hardware/CAD safe?" | Yes—all 28 tools route through `PolicyGate`, ERC checks, `<untrusted_*>` injection wrappers, live E-STOP blocking, `Undo`, and explicit JIT `StepUpApprovalModal` consent for privileged deploy/actuation tools. |

**Anti-persona:** Factory automation buyers managing 500+ cloud OTA industrial robots (better served by Viam) or teams training multi-GPU reinforcement-learning policies in ray-traced factories (better served by NVIDIA Isaac Sim).

## Switching Dynamics
**Push:** Brittle ROS/RViz/SSH multi-terminal setups, cloud telemetry subscriptions, AI assistants that hallucinate pinouts or overwrite clearances without audit trails.
**Pull:** `docker compose up -d --build` simplicity, unified `.STEP`/`.3MF`/`bom.csv`/`1:1 .SVG` manufacturing pack, AI Visual Review + Datasheet-to-Part + JIT safety airlock.
**Habit:** Muscle memory around KiCad + Fusion 360 + RViz + manual Python scripts.
**Anxiety:** Worrying that an all-in-one open-source suite lacks export fidelity (answered by ISO `.STEP` via `build123d` and watertight `.3MF`/`.STL` via `manifold3d`) or acts unsafely on physical hardware (answered by `PolicyGate` + E-STOP + audit verification).

## Customer Language
**How they describe the problem:**
- "I had five terminals open just to see LiDAR, drive the robot, and check a camera."
- "Every time the Pi reboots or drops Wi-Fi, something breaks and I'm grepping logs."
- "I want AI help wiring sensors and sizing an enclosure, not an AI that silently breaks my pinout or flashes blindly."
**How they describe us:**
- "Everything from LiDAR room scanning to a split-lid 3D-printable `.STEP` enclosure in one local browser studio."
- "Like having Foxglove, a hardware CAD workbench, and a PAM safety airlock for AI hardware agents in Docker."
**Words to use:** local-first, zero cloud lock-in, policy-gated, JIT step-up approval, tamper-evident audit chain, hardware-verified, parametric `.STEP`/`.3MF`, hybrid `pgvector` + Neo4j RAG, simulator-ready.
**Words to avoid:** autonomous AGI, zero-effort magic, enterprise cloud synergy, replaces Altium for PCB layout.
**Glossary:**
| Term | Meaning |
|------|---------|
| **TwinScanToolRegistry** | Unified OpenRouter & MCP schema registry covering 12 Hardware/CAD tools and 16 Robot tools |
| **PolicyGate Airlock** | Risk-tier security evaluator (`read` / `mutate_sim` / `privileged_hw`) returning `permit`, `warn`, `step_up`, or `deny` |
| **JIT Lease (`pam_jit_leases`)** | Short-lived operator approval grant required before privileged hardware deployment or actuation |
| **AuditStore** | SHA-256 hash-chained (`prev_hash`/`event_hash`), monthly partitioned + RLS audit log verifiable via API |
| **AI Visual Review** | Multimodal Vision Critic inspecting live Three.js canvas screenshots for fit, DFM, and wiring risks |
| **Datasheet-to-Part** | Prompt-injection-sandboxed (`<untrusted_datasheet>`) extraction of component specs into a custom 3D part + driver |
| **ERC** | Real-time Electrical Rule Check (`PERMIT` / `WARN` / `DENY`) validating voltage rails and bus protocols |
| **G_CPDT** | Neo4j 5 Cyber-Physical Digital Twin compatibility & spatial knowledge graph |

## Brand Voice
**Tone:** Technical, pragmatic, maker-first, transparent about boundaries.
**Style:** Direct engineering prose anchored by concrete measurements, exact file/API behaviors, and honest tradeoffs—zero fluff or hype.
**Personality:** Grounded, safety-conscious, versatile, open-source principled.

## Proof Points
**Metrics:**
- `2.16 cm` 3D room fusion RMSE (129 live LD19 rays + Depth Anything V2)
- `5.0–6.9 Hz` live LD19 LiDAR stream with `0` timeouts via deduplicated SSH/ROS2 launch
- `28` unified policy-gated tools (`12` Hardware/CAD + `16` Robot MCP) across `5` activatable Studio Modules (`22` submodules, `5` presets)
- `272` unit/API `pytest` tests + `30` AI/security eval scenarios passing (`0` failures), plus `0` TypeScript errors across `19` Next.js 16 routes
- Standards-compliant Foxglove `.mcap` recording/playback (`/playback`) and JLCPCB-ready 2-layer RS-274X Gerber + `.kicad_pcb` carrier board fabrication
- `0` mandatory cloud accounts or RTX GPUs required
**Customers:** Built and validated end-to-end on Hiwonder PuppyPi Pro (Raspberry Pi 5), BBC micro:bit v2.2, and multi-camera USB/Mac/Pi5 rigs.
**Value themes:**
| Theme | Proof |
|-------|-------|
| Modular clarity & focus | 5 activatable Modules + 5 presets (`Guided Starter`, `Hardware Maker`, `Robot Operator`, `Spatial Scanner`, `Full Studio`) with lazy bundle loading and polling gate |
| Local-first telemetry & fab | Pure-Python Foxglove `.mcap` playback + 2-layer Carrier PCB RS-274X Gerbers & KiCad export alongside `manifold3d`/`build123d` CAD |
| Governed AI agency | Bounded 6-step tool loop, `<untrusted_*>` wrappers, `StepUpApprovalModal` JIT leases, and live SHA-256 `/api/policy/audit/verify` |

## Goals
**Business goal:** Establish TwinScan Studio as the flagship open-source, policy-gated local workbench for makers, robotics labs, and physical-AI developers—converting GitHub visitors into active Docker self-hosters and Early Bird Maker Founders.
**Conversion action:** Run the 3-command Docker Compose quick-start (`git clone` -> `cp .env.example .env` -> `docker compose up -d --build`) and pick a Studio Profile on `/` (`/microbit`, `/playback`, `/twin`, or `/welcome#early-bird`).
**Current metrics:** `v2.5.0` shipped on `main` and GitHub Releases, 4 Docker services live, `302` passing automated tests/evals (`272` pytest + `30` eval).
