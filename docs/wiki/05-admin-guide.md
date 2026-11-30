---
title: "Admin & Fleet Operations Guide"
description: "Production operations handbook for TwinScan Studio v2.5.0 covering the 4-container Docker Compose stack, PostgreSQL 18 partitioned audit + RLS + pgvector, PolicyGate SHA-256 verification, Fernet encryption, ROS 1/2 auto-boot, Pi 5 PMIC/USB power diagnostics, and Docker build-cache hygiene."
category: "Administration"
audience: "Fleet Admins & DevOps"
---

# Admin & Fleet Operations Guide (v2.5.0)

This guide covers everything lab administrators and fleet operators need to run **TwinScan Studio v2.5.0**, its **PostgreSQL 18 + pgvector** and **Neo4j 5** stores, its tamper-evident **PolicyGate** security layer, and its **Raspberry Pi 5** robot fleet reliably across reboots with zero required cloud dependencies (`docker-compose.yml:1`, `src/app/factory.py:179`).

## 1. Docker Compose 4-Container Production Stack

TwinScan Studio v2.5.0 deploys as **4 core containers** (plus an optional `openclaw-gateway` sidecar under `--profile openclaw`) defined in `docker-compose.yml:1`:

```mermaid
flowchart TB
  subgraph Host["Workstation Docker Engine (docker-compose.yml)"]
    FE["eigenia-twinscan-frontend<br>Next.js 16 (:3000)"]
    BE["eigenia-twinscan-backend<br>FastAPI v2.5.0 + ONNX (:8000)"]
    PG["eigenia-twinscan-pg18<br>pgvector/pgvector:pg18 (:5438 to 5432)"]
    N4J["eigenia-twinscan-neo4j<br>neo4j:5-community (:7474 / :7687)"]
    OC["eigenia-twinscan-openclaw<br>Optional --profile openclaw (:18789)"]
  end

  subgraph Volumes["Named Persistent Volumes"]
    V1["pg18_data (/var/lib/postgresql)"]
    V2["neo4j_data (/data)"]
    V3["backend_data (/app/data)"]
    V4["twinscan_models (/app/data/models)"]
  end

  FE --> BE
  OC -.->|"/api/agent/mcp"| BE
  BE --> PG
  BE --> N4J
  PG --- V1
  N4J --- V2
  BE --- V3
  BE --- V4

  style Host fill:#161b22,stroke:#30363d,color:#e6edf3
  style Volumes fill:#161b22,stroke:#30363d,color:#e6edf3
  style FE fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style BE fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style PG fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style N4J fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style OC fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style V1 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style V2 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style V3 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  style V4 fill:#2d333b,stroke:#6d5dfc,color:#e6edf3
  linkStyle default stroke:#8b949e
```

### Container Lifecycle & Verification Commands

| Task | Command | Architectural Anchor |
| --- | --- | --- |
| Build & start core 4-container stack | `docker compose up -d --build` | `postgres` (`pg_isready`) and `neo4j` (`wget :7474`) healthchecks gate `backend` startup (`docker-compose.yml:65`) |
| Start with optional OpenClaw sidecar | `docker compose --profile openclaw up -d --build` | Binds gateway to `127.0.0.1:18789` pointing at `http://backend:8000/api/agent/mcp` (`docker-compose.yml:88`) |
| Check health & DB backends | `curl -s http://localhost:8000/health \| python3 -m json.tool` | Reports `database_backend`, `neo4j`, `openrouter_configured`, `lidar_source_mode`, `storage` (`src/app/factory.py:339`) |
| Inspect backend `stderr` logs | `docker logs -f --tail 100 eigenia-twinscan-backend` | Captures PostgreSQL fallbacks, SSH PTY diagnostics, ONNX warm-up (`src/app/factory.py:234`) |
| Full database backup | `docker exec eigenia-twinscan-pg18 pg_dump -U twinscan eigenia_twinscan > backup.sql` | Captures spaces, `stored_files`, `studio_audit_events`, `pam_jit_leases`, `studio_knowledge_chunks`, and encrypted secrets |
| Verify cached ONNX/TTS models | `docker exec eigenia-twinscan-backend ls -lh /app/data/models/` | Persisted across rebuilds in `twinscan_models` (`Dockerfile.backend:31`, `docker-compose.yml:64`) |
| Clean rebuild frontend only | `docker compose build --no-cache frontend && docker compose up -d frontend` | Clears stale Next.js `.next` artifacts inside `Dockerfile.frontend:6` |

> **Note on `Dockerfile.backend` & `Dockerfile.frontend`:** `Dockerfile.backend` runs `python:3.13-slim` with `uvicorn src.app.factory:create_app --factory` (`Dockerfile.backend:35`), installing `small-gicp` opportunistically (`Dockerfile.backend:24`). `Dockerfile.frontend` runs a multi-stage `node:22-alpine` build baking `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_WS_URL` at build time (`Dockerfile.frontend:8`).

## 2. PostgreSQL 18 Partitioned Audit, RLS, JIT Leases & pgvector RAG

When `DATABASE_URL` is reachable during `create_app()` (`src/app/factory.py:194`), TwinScan initializes both `PostgresAuditStore` (`src/db/audit_store.py:278`) and `PostgresKnowledgeStore` (`src/data/knowledge_pipeline.py:248`). If PostgreSQL is offline during local unit tests or degraded startup, both stores fall back transparently to thread-safe `InMemoryAuditStore` / `InMemoryKnowledgeStore` (`src/app/factory.py:89`).

### Schema & Governance Tables

| Table / Index | Structure & Constraints | Purpose | Source |
| --- | --- | --- | --- |
| `studio_audit_events` | `PARTITION BY RANGE (created_at)` with monthly partition (`studio_audit_events_YYYY_MM`) + `studio_audit_events_default` | Append-only SHA-256 hash-chained audit log (`prev_hash`, `event_hash`, `payload_json`) | `src/db/audit_store.py:291` |
| `studio_audit_events` RLS | `ALTER TABLE studio_audit_events ENABLE ROW LEVEL SECURITY` + policy `studio_audit_local_all` | Enforces row-level policy boundary on audit partitions (`idx_studio_audit_proj_time`) | `src/db/audit_store.py:324` |
| `pam_jit_leases` | `lease_id` PK, `actor`, `scope`, `resource_id`, `granted_at`, `expires_at`, `revoked` | Zero-Standing-Privilege (ZSP) ephemeral leases clamped `60..3600` seconds | `src/db/audit_store.py:336` |
| `studio_knowledge_chunks` | `doc_id` PK, `embedding vector(64)`, HNSW cosine index `idx_knowledge_hnsw_cos` (`m=16, ef_construction=64`) + RLS | Bronze -> Silver -> Gold hardware/DFM/enclosure hybrid RAG chunks (`studio_knowledge_local_all`) | `src/data/knowledge_pipeline.py:262` |

### Verifying the `PolicyGate` SHA-256 Audit Chain

Every tool call across Human CLI, OpenRouter AI Copilot, and OpenClaw MCP passes through `PolicyGate.evaluate()` (`src/security/policy_gate.py:37`), which enforces E-STOP precedence (`stop_robot_estop`), electrical ERC checks, and `privileged_hw` JIT lease checks before writing an immutable hash-chained row via `_compute_event_hash()` (`src/db/audit_store.py:27`):

```
event_hash = SHA256(f"{prev_hash}|{event_id}|{actor}|{tool_name}|{decision}|{summary}")
```

The first event anchors to `GENESIS_HASH = "0" * 64` (`src/db/audit_store.py:24`). Administrators should verify chain continuity periodically and after any maintenance window:

```bash
# 1. Cryptographically verify the entire SHA-256 audit chain
curl -s http://localhost:8000/api/policy/audit/verify | python3 -m json.tool
# Healthy output: {"ok": true, "checked": <N>, "broken_id": null}

# 2. Inspect recent audit events and active JIT leases
curl -s "http://localhost:8000/api/policy/audit?limit=25" | python3 -m json.tool
curl -s "http://localhost:8000/api/policy/leases?active_only=true" | python3 -m json.tool

# 3. Grant or revoke an emergency JIT lease via API
curl -s -X POST http://localhost:8000/api/policy/leases \
  -H "Content-Type: application/json" \
  -d '{"actor":"admin","scope":"deploy_micropython","reason":"Bench firmware update","ttl_seconds":600}'

# 4. Reindex Bronze -> Silver -> Gold pgvector chunks + Neo4j compatibility edges
curl -s -X POST http://localhost:8000/api/policy/knowledge/reindex | python3 -m json.tool
```

All policy endpoints live in `src/api/routes_policy.py:60` (`/api/policy/tools`, `/leases`, `/audit`, `/audit/verify`, `/knowledge/search`, `/knowledge/reindex`).

## 3. Fernet Secret Encryption & Admin Guards

- **Fernet AES-128-CBC + HMAC (`src/db/crypto.py:35`):** `SecretCipher` derives a 32-byte URL-safe key via `derive_fernet_key()` (`src/db/crypto.py:15`) from `TWINSCAN_ENCRYPTION_KEY` (`src/app/config.py:29`). Secrets stored in PostgreSQL carry the versioned prefix `enc:v1:` (`src/db/crypto.py:12`) and are masked by `mask_secret_value()` (`src/db/crypto.py:65`) before leaving `/api/admin/settings`.
- **Migration Invariant:** When moving a `pg_dump` backup to another host, preserve the exact `TWINSCAN_ENCRYPTION_KEY` in the destination `.env` so `SecretCipher.decrypt()` (`src/db/crypto.py:51`) can read existing `enc:v1:` rows without `InvalidToken` errors.
- **Admin Token Guard (`src/api/routes_admin.py:56`):** When `TWINSCAN_ADMIN_TOKEN` (`src/app/config.py:30`) is non-empty, `_verify_admin_guard()` rejects `PUT /api/admin/settings` unless the request supplies a matching `X-Admin-Token` header.
- **Zero Shell Injection on SSH (`src/robot/ssh_manager.py:49`):** `validate_ssh_target()` enforces `SAFE_HOST_RE` and `SAFE_USER_RE`, while `run_remote_python()` (`src/robot/ssh_manager.py:787`) ships payloads strictly as base64-encoded Python scripts.

## 4. Persistent ROS 1 <-> ROS 2 Auto-Boot on PuppyPi Pro

By default, Hiwonder's factory `start_node.service` boots the ROS 1 Noetic container (`puppypi`). TwinScan installs an unattended ROS 2 Humble bringup script (`render_ros2_boot_script()` at `src/robot/ssh_manager.py:536`) and systemd unit (`render_ros2_systemd_unit()` at `src/robot/ssh_manager.py:607`) so PuppyPi boots straight into **ROS 2 Humble** (`puppypi_ros2`) after every battery swap:

```mermaid
sequenceDiagram
  autonumber
  participant Boot as "Pi 5 systemd Boot"
  participant Udev as "99-puppypi-serial.rules"
  participant Svc as "start_node_ros2.service"
  participant Ros2 as "puppypi_ros2 (ROS 2 Humble)"
  participant Twin as "TwinScan Backend (:8000)"

  Boot->>Udev: Enumerate USB-A ports to /dev/ldlidar and /dev/wonderecho
  Boot->>Svc: Run /home/pi/puppypi/start_node_ros2.sh (stop ROS 1 puppypi)
  Svc->>Ros2: chmod 0666 /dev/video0 /dev/video1 /dev/ldlidar and launch 5 ROS 2 nodes
  Svc->>Ros2: Deduplicate via awk and launch 1 direct ldlidar_stl_ros2_node
  Twin->>Ros2: Startup _auto_attach_live_robot_lidar() probes :9090
  Ros2-->>Twin: Stream /scan, /image_raw, /imu_raw, and /battery online
```

- **Persistent Wi-Fi Hardening:** Keep stock `wifi.service` disabled on PuppyPi Pro so `wifi.py` cannot overwrite `/etc/NetworkManager/system-connections/*` on reboot. Use a persistent NetworkManager STA profile (`autoconnect=yes`, `802-11-wireless.powersave=2`) and set `cfg80211.ieee80211_regdom=US` in `/boot/firmware/cmdline.txt`.
- **Single-Instance LD19 Rule:** `start_robot_lidar_node()` (`src/robot/ssh_manager.py:2431`) and `render_ros2_boot_script()` (`src/robot/ssh_manager.py:594`) terminate old processes with `awk '/ldlidar_stl_ros2/ && !/awk/'` (avoiding Linux's 15-character `pkill -x` truncation bug) and launch one direct C++ `ldlidar_stl_ros2_node` under `ubuntu`.
- **Startup Auto-Attach:** `create_app()` launches `_auto_attach_live_robot_lidar()` (`src/app/factory.py:131`) and `_robot_liveness_loop()` (`src/app/factory.py:209`), automatically switching from `simulator` to `robot_ros2` when ROSBridge `:9090` responds and applying default PuppyPi RGB dark mode unless `robot_led_dark_mode` is set to `"false"` (`src/app/factory.py:163`).

## 5. Raspberry Pi 5 PMIC / USB Power Diagnostics & MicroSD Hygiene

Live hardware telemetry is exposed at `GET /api/robots/{robot_id}/hardware-diagnostics` (`src/api/routes_robots.py:1670`) and parsed in `src/robot/pi5_diagnostics.py:192`:

| Check | Healthy Value (PuppyPi Pro) | Action If Out of Bounds | Source |
| --- | --- | --- | --- |
| `EXT5V_V` (DA9091 PMIC) | `4.95–5.05 V` (observed `5.033 V`) | `<4.80 V`: Inspect 2S LiPo / 5 V buck regulator cable | `src/robot/pi5_diagnostics.py:249` |
| `vcgencmd get_throttled` | `0x0` (empty flag list) | Any non-zero bit: check power supply, heatsink, or fan | `src/robot/pi5_diagnostics.py:257` |
| `usb_max_current_enable` | `1` (`1600 mA` budget; `PSU_MAX_CURRENT=5000`) | If `0` (`600 mA` cap): update Pi 5 EEPROM config | `src/robot/pi5_diagnostics.py:357` |
| Declared USB Draw (`bMaxPower`) | `752 / 1600 mA` (`848 mA` headroom) | `>1400 mA`: move high-draw peripherals to powered hub | `src/robot/pi5_diagnostics.py:137` |
| MicroSD Root `/` Usage | `<85%` (warn `>=85%`, fault `>=92%`) | Run **Clean Stale Logs** (`clean_robot_stale_logs()`) | `src/robot/ssh_manager.py:2556` |

`clean_robot_stale_logs()` (`src/robot/ssh_manager.py:2556`) strictly removes **only** rotated `*.log` files older than `86400` seconds (24 hours) under `/home/ubuntu/.ros/log` and `/tmp/*lidar*.log` inside `puppypi_ros2` / `puppypi` and the host `/tmp` directory, preserving active ROS 2 log handles and all source/config files.

## 6. Docker Desktop Build-Cache & Host Disk Hygiene

Repeated `--build` runs on macOS or Windows 11 WSL 2 accumulate dangling BuildKit cache layers inside Docker Desktop's virtual disk (`Docker.raw` / `ext4.vhdx`). If host builds slow down or report `no space left on device` / read-only overlayfs errors, prune **only** unused build cache while keeping your named database and model volumes (`pg18_data`, `neo4j_data`, `backend_data`, `twinscan_models` in `docker-compose.yml:107`) intact:

```bash
# Inspect disk usage across images, containers, volumes, and build cache
docker system df

# Reclaim unused BuildKit cache layers safely (preserves all named volumes)
docker builder prune -f

# Optional: also remove dangling untagged images left by multi-stage frontend/backend builds
docker image prune -f
```

> **Never run `docker volume prune` or `docker compose down -v` in production** unless you intend to wipe `pg18_data` (all rooms, `.glb` meshes, audit logs, and encrypted secrets) and `twinscan_models`.

## 7. Onboarding a 2nd Raspberry Pi 5 Workbench Node

To add a stationary **Raspberry Pi 5 8 GB Workbench** (for overhead 4K Overwatch cameras, BBC micro:bit v2.21 USB passthrough, or Device Flasher staging):

1. Flash Raspberry Pi OS 64-bit (Bookworm) using **`/flash`** or Raspberry Pi Imager, enable SSH, join your lab Wi-Fi, and set `PSU_MAX_CURRENT=5000` via `sudo rpi-eeprom-config --edit`.
2. Register the node via **`/architect`** (`POST /api/devices` at `src/api/routes_devices.py:177`) or **`/catalog`** (`POST /api/robots/register` at `src/api/routes_robots.py:478`).
3. Confirm DA9091 PMIC voltages and USB current headroom at `GET /api/robots/{robot_id}/hardware-diagnostics` (`src/api/routes_robots.py:1670`).

## References

- 4-container Docker Compose stack and named volumes (`docker-compose.yml:1`)
- FastAPI v2.5.0 application factory, health endpoint, and auto-attach (`src/app/factory.py:179`)
- PostgreSQL 18 partitioned `studio_audit_events`, RLS, and `pam_jit_leases` (`src/db/audit_store.py:278`)
- PolicyGate airlock and `/api/policy/*` endpoints (`src/security/policy_gate.py:31`, `src/api/routes_policy.py:19`)
- Bronze -> Silver -> Gold `pgvector` RAG + Neo4j compatibility sync (`src/data/knowledge_pipeline.py:248`)
- Fernet secret encryption and Admin token guard (`src/db/crypto.py:35`, `src/api/routes_admin.py:56`)
- Persistent ROS 2 boot script, `awk` LD19 launcher, and 24h stale log cleaner (`src/robot/ssh_manager.py:536`)
- Live Raspberry Pi 5 PMIC and USB current diagnostics (`src/robot/pi5_diagnostics.py:192`)
