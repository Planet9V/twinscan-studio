"""Tests for unified hardware-engine: Postgres-only secrets, multi-tenant isolation, merged planner, and field tests."""

from __future__ import annotations

import contextlib
import json
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_microbit as routes_microbit
import src.api.routes_planner as routes_planner
import src.api.routes_shipwright as routes_shipwright
from src.app.factory import create_app
from src.db.audit_store import InMemoryAuditStore
from src.db.repository import InMemoryTwinRepository
from src.db.shipwright_credentials import (
    ShipwrightCredentialReader,
    attach_credential_repository,
    get_shipwright_credential,
    invalidate_shipwright_credentials_cache,
)
from src.integrations.shipwright_auth import (
    get_shipwright_shared_secret,
    mint_shipwright_jwt,
    verify_shipwright_jwt,
)
from src.microbit.project_store import MicrobitProjectStore
from src.security.policy_gate import PolicyGate


class _FakePgRepo(InMemoryTwinRepository):
    """In-memory repository exposing a fake psycopg ``_ensure_pool()`` for ``credentials`` queries."""

    def __init__(self, pg_rows: Optional[List[Dict[str, str]]] = None) -> None:
        super().__init__()
        self.pg_rows: List[Dict[str, str]] = list(pg_rows or [])
        self.query_count: int = 0

    def _ensure_pool(self) -> Any:
        repo = self

        class _FakeCursor:
            def __enter__(self) -> "_FakeCursor":
                return self

            def __exit__(self, *_args: Any) -> None:
                return None

            def execute(self, sql: str) -> None:
                assert "FROM credentials" in sql
                repo.query_count += 1

            def fetchall(self) -> List[Dict[str, str]]:
                return [dict(r) for r in repo.pg_rows]

        class _FakeConn:
            def cursor(self, **_kwargs: Any) -> _FakeCursor:
                return _FakeCursor()

        class _FakePool:
            @contextlib.contextmanager
            def connection(self) -> Any:
                yield _FakeConn()

        return _FakePool()


def _make_scoped_client(
    pg_rows: Optional[List[Dict[str, str]]] = None,
) -> Tuple[TestClient, FastAPI, MicrobitProjectStore, _FakePgRepo]:
    app = FastAPI()
    repo = _FakePgRepo(pg_rows=pg_rows)
    store = MicrobitProjectStore()
    store.attach_repository(repo)
    audit = InMemoryAuditStore()
    app.state.twin_repo = repo
    app.state.microbit_store = store
    app.state.policy_gate = PolicyGate(audit_store=audit)
    app.state.runtime = SimpleNamespace(estop_active=False, repo=repo)
    app.include_router(routes_microbit.router)
    app.include_router(routes_shipwright.router)
    app.include_router(routes_planner.router)
    return TestClient(app), app, store, repo


def test_postgres_credentials_precedence_ttl_and_secret_rotation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Postgres credentials table wins over app_settings/env, caches for 30s, and invalidates on rotation."""
    monkeypatch.delenv("SHIPWRIGHT_SHARED_SECRET", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("PERPLEXITY_API_KEY", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_DATABASE_URL", raising=False)

    now = [100.0]
    repo = _FakePgRepo(
        pg_rows=[
            {"provider": "openrouter", "field": "apiKey", "value": "sk-or-pg-primary"},
            {"provider": "perplexity", "field": "apiKey", "value": "pplx-pg-primary"},
            {"provider": "twinscan", "field": "sharedSecret", "value": "pg_secret_v1"},
        ]
    )
    repo.upsert_settings(
        {
            "openrouter_api_key": "sk-or-app-settings",
            "perplexity_api_key": "pplx-app-settings",
        }
    )

    reader = ShipwrightCredentialReader(ttl_seconds=30.0, clock_fn=lambda: now[0])

    # 1. Postgres credentials take precedence over app_settings and env
    assert reader.get("openrouter", "apiKey", repo=repo) == "sk-or-pg-primary"
    assert reader.get("perplexity", "apiKey", repo=repo) == "pplx-pg-primary"
    assert reader.get("twinscan", "sharedSecret", repo=repo) == "pg_secret_v1"
    assert repo.query_count == 1  # single cached batch query

    # 2. Cached within 30s TTL
    now[0] = 125.0
    assert reader.get("twinscan", "sharedSecret", repo=repo) == "pg_secret_v1"
    assert repo.query_count == 1

    # 3. After 30s TTL expires, re-queries Postgres
    repo.pg_rows = [
        {"provider": "openrouter", "field": "apiKey", "value": "sk-or-pg-rotated"},
        {"provider": "twinscan", "field": "sharedSecret", "value": "pg_secret_v2"},
    ]
    now[0] = 131.0
    assert reader.get("openrouter", "apiKey", repo=repo) == "sk-or-pg-rotated"
    assert reader.get("twinscan", "sharedSecret", repo=repo) == "pg_secret_v2"
    # Perplexity removed from Postgres -> falls back cleanly to app_settings
    assert reader.get("perplexity", "apiKey", repo=repo) == "pplx-app-settings"
    assert repo.query_count == 2

    # 4. Env fallback when absent from both Postgres and app_settings
    repo.pg_rows = []
    reader.invalidate()
    monkeypatch.setenv("SHIPWRIGHT_SHARED_SECRET", "env_fallback_secret")
    assert reader.get("twinscan", "sharedSecret", repo=repo) == "env_fallback_secret"

    # 5. Live JWT verification cache invalidation & retry on secret rotation
    monkeypatch.delenv("SHIPWRIGHT_SHARED_SECRET", raising=False)
    repo.pg_rows = [{"provider": "twinscan", "field": "sharedSecret", "value": "rot_secret_v1"}]
    attach_credential_repository(repo)
    try:
        assert get_shipwright_shared_secret(repo=repo) == "rot_secret_v1"
        tok_v1 = mint_shipwright_jwt("ws_rot", "mb_1", "rot_secret_v1", now_ts=1000)
        assert verify_shipwright_jwt(f"Bearer {tok_v1}", now_ts=1010, repo=repo)["workspace_id"] == "ws_rot"

        # Rotate secret in Postgres while old secret is still cached in default reader
        repo.pg_rows = [{"provider": "twinscan", "field": "sharedSecret", "value": "rot_secret_v2"}]
        tok_v2 = mint_shipwright_jwt("ws_rot", "mb_1", "rot_secret_v2", now_ts=1000)
        claims = verify_shipwright_jwt(f"Bearer {tok_v2}", now_ts=1010, repo=repo)
        assert claims["verified"] is True
        assert claims["workspace_id"] == "ws_rot"

        # Old token now rejected after rotation
        with pytest.raises(ValueError, match="signature"):
            verify_shipwright_jwt(f"Bearer {tok_v1}", now_ts=1010, repo=repo)
    finally:
        attach_credential_repository(None)
        invalidate_shipwright_credentials_cache()


def test_research_endpoints_resolve_postgres_credentials_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Shipwright verify-claims and Microbit research routes resolve keys from Postgres credentials table."""
    monkeypatch.delenv("SHIPWRIGHT_SHARED_SECRET", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("PERPLEXITY_API_KEY", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_DATABASE_URL", raising=False)

    client, _app, store, repo = _make_scoped_client(
        pg_rows=[
            {"provider": "openrouter", "field": "apiKey", "value": "sk-or-from-shipwright-pg"},
            {"provider": "perplexity", "field": "apiKey", "value": "pplx-from-shipwright-pg"},
            {"provider": "twinscan", "field": "sharedSecret", "value": "pg_bridge_secret"},
        ]
    )
    attach_credential_repository(repo)
    try:
        # 1. /api/microbit/research/models detects Postgres-backed keys
        models_res = client.get("/api/microbit/research/models")
        assert models_res.status_code == 200
        providers = models_res.json()["providers"]
        assert providers["openrouter_configured"] is True
        assert providers["perplexity_direct_configured"] is True

        # 2. /api/integrations/shipwright/research/verify-claims passes Postgres keys
        captured: List[Dict[str, Any]] = []

        async def _fake_research(**kwargs: Any) -> Dict[str, Any]:
            captured.append(dict(kwargs))
            return {
                "provider": "perplexity_direct",
                "summary": "Verified from PG keys",
                "sources": [{"title": "Datasheet", "url": "https://example.com/spec"}],
            }

        monkeypatch.setattr(routes_shipwright, "run_hardware_web_research", _fake_research)
        tok = mint_shipwright_jwt("ws_research", "mb_any", "pg_bridge_secret")
        res = client.post(
            "/api/integrations/shipwright/research/verify-claims",
            headers={"Authorization": f"Bearer {tok}"},
            json={"claims": [{"id": "c1", "query": "XIAO ESP32S3 pinout"}]},
        )
        assert res.status_code == 200
        assert res.json()["verified_count"] == 1
        assert captured[0]["openrouter_api_key"] == "sk-or-from-shipwright-pg"
        assert captured[0]["perplexity_api_key"] == "pplx-from-shipwright-pg"

        # 3. /api/microbit/projects/{id}/research also resolves Postgres keys
        import src.microbit.web_research as web_research_mod

        monkeypatch.setattr(web_research_mod, "run_hardware_web_research", _fake_research)
        proj = store.create_project(name="Research Rig", board_id="xiao_esp32s3")
        proj["workspace_id"] = "ws_research"
        store.save_project(proj)
        r_res = client.post(
            f"/api/microbit/projects/{proj['id']}/research",
            headers={"Authorization": f"Bearer {tok}"},
            json={"query": "NS4168 I2S wiring"},
        )
        assert r_res.status_code == 200
        assert captured[1]["openrouter_api_key"] == "sk-or-from-shipwright-pg"
        assert captured[1]["perplexity_api_key"] == "pplx-from-shipwright-pg"
    finally:
        attach_credential_repository(None)
        invalidate_shipwright_credentials_cache()


def test_multi_tenant_workspace_isolation_enforced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Workspace A cannot list, read, edit, delete, sync, run jobs, or run field tests on Workspace B."""
    monkeypatch.delenv("SHIPWRIGHT_SHARED_SECRET", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_DATABASE_URL", raising=False)

    secret = "multi_tenant_pg_secret_999"
    client, _app, store, repo = _make_scoped_client(
        pg_rows=[{"provider": "twinscan", "field": "sharedSecret", "value": secret}]
    )
    attach_credential_repository(repo)
    try:
        tok_a = mint_shipwright_jwt("ws_alpha", "*", secret, actor="alice@alpha.io")
        tok_b = mint_shipwright_jwt("ws_beta", "*", secret, actor="bob@beta.io")
        hdr_a = {"Authorization": f"Bearer {tok_a}"}
        hdr_b = {"Authorization": f"Bearer {tok_b}"}

        # Health reports auth_required=True from Postgres secret
        health = client.get("/api/integrations/shipwright/health")
        assert health.status_code == 200
        assert health.json()["auth_required"] is True

        # Unauthenticated Shipwright bridge call -> 401
        assert client.get("/api/integrations/shipwright/projects/mb_none/envelope").status_code == 401

        # Workspace A creates Project A; Workspace B creates Project B
        res_a = client.post(
            "/api/microbit/projects",
            headers=hdr_a,
            json={"name": "Alpha Sensor", "board_id": "xiao_esp32s3"},
        )
        assert res_a.status_code == 200
        proj_a = res_a.json()["project"]
        assert proj_a["workspace_id"] == "ws_alpha"

        res_b = client.post(
            "/api/microbit/projects",
            headers=hdr_b,
            json={"name": "Beta Tracker", "board_id": "xiao_nrf52840"},
        )
        assert res_b.status_code == 200
        proj_b = res_b.json()["project"]
        assert proj_b["workspace_id"] == "ws_beta"

        # List filtering: each workspace sees ONLY its own projects
        list_a = client.get("/api/microbit/projects", headers=hdr_a).json()["projects"]
        list_b = client.get("/api/microbit/projects", headers=hdr_b).json()["projects"]
        assert [p["id"] for p in list_a] == [proj_a["id"]]
        assert [p["id"] for p in list_b] == [proj_b["id"]]

        # Cross-tenant GET / PATCH / DELETE / field-tests -> 403
        assert client.get(f"/api/microbit/projects/{proj_b['id']}", headers=hdr_a).status_code == 403
        assert (
            client.patch(
                f"/api/microbit/projects/{proj_b['id']}",
                headers=hdr_a,
                json={"name": "Hijacked"},
            ).status_code
            == 403
        )
        assert client.delete(f"/api/microbit/projects/{proj_b['id']}", headers=hdr_a).status_code == 403
        assert (
            client.post(
                f"/api/microbit/projects/{proj_b['id']}/field-tests",
                headers=hdr_a,
                json={"raw_text": "rssi=-62 battery_v=3.9 event=trigger"},
            ).status_code
            == 403
        )

        # Cross-tenant Shipwright envelope, job, and sync -> 403
        assert (
            client.get(
                f"/api/integrations/shipwright/projects/{proj_b['id']}/envelope",
                headers=hdr_a,
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/integrations/shipwright/jobs/erc",
                headers=hdr_a,
                json={"project_id": proj_b["id"]},
            ).status_code
            == 403
        )

        # Fetch Workspace B's envelope cleanly with Workspace B's JWT
        env_b_res = client.get(
            f"/api/integrations/shipwright/projects/{proj_b['id']}/envelope",
            headers=hdr_b,
        )
        assert env_b_res.status_code == 200
        env_b = env_b_res.json()["envelope"]
        assert env_b["workspace_id"] == "ws_beta"

        # Workspace A attempts to overwrite Workspace B via envelope/sync -> 403
        env_b["revision"]["seq"] = 9
        assert (
            client.post(
                "/api/integrations/shipwright/envelope/sync",
                headers=hdr_a,
                json={"envelope": env_b},
            ).status_code
            == 403
        )

        # Workspace A's own envelope, job, field-test, and new-unit sync succeed
        assert (
            client.get(
                f"/api/integrations/shipwright/projects/{proj_a['id']}/envelope",
                headers=hdr_a,
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/integrations/shipwright/jobs/erc",
                headers=hdr_a,
                json={"project_id": proj_a["id"]},
            ).status_code
            == 200
        )
        ft_res = client.post(
            f"/api/microbit/projects/{proj_a['id']}/field-tests",
            headers=hdr_a,
            json={
                "raw_text": (
                    '{"ts_ms": 100, "rssi_dbm": -62, "battery_v": 4.05, "event": "proximity_trigger", "payload_hex": "0102030405060708090a"}\n'
                    '{"ts_ms": 900, "rssi_dbm": -88, "battery_v": 4.04, "event": "rearm", "payload_hex": "0102030405060708090a"}'
                )
            },
        )
        assert ft_res.status_code == 200
        ft_data = ft_res.json()
        assert ft_data["ok"] is True
        assert ft_data["passed"] is True
        ft_list = client.get(f"/api/microbit/projects/{proj_a['id']}/field-tests", headers=hdr_a)
        assert ft_list.status_code == 200
        assert len(ft_list.json()["runs"]) == 1

        # Syncing a brand-new unit stamps workspace_id cleanly onto the created project
        new_env = {
            "schema_version": "hardware.envelope/v2",
            "family_id": "fam_alpha_new",
            "family_name": "Alpha New Kit",
            "revision": {"seq": 1, "sha256": "abc", "source": "shipwright"},
            "units": [
                {
                    "unit_id": "alpha_pod",
                    "name": "Alpha Pod",
                    "board_id": "xiao_esp32s3",
                    "wiring": [],
                }
            ],
        }
        sync_new = client.post(
            "/api/integrations/shipwright/envelope/sync",
            headers=hdr_a,
            json={"envelope": new_env},
        )
        assert sync_new.status_code == 200
        new_pid = sync_new.json()["updated_project_ids"][0]
        assert store.get_project(new_pid)["workspace_id"] == "ws_alpha"
        # Workspace B still cannot see or read the newly synced project
        assert client.get(f"/api/microbit/projects/{new_pid}", headers=hdr_b).status_code == 403
    finally:
        attach_credential_repository(None)
        invalidate_shipwright_credentials_cache()


def test_merged_planner_routes_in_factory_app(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify merged Shipwright planner routes (/plan, /route, /impact, /enclosure/health, /planner/health, /health)."""
    app = create_app(repository=InMemoryTwinRepository())
    client = TestClient(app)

    # 1. Both /health (Shipwright PLANNER_URL check) and /planner/health report ok + networkx
    h = client.get("/health")
    assert h.status_code == 200
    h_json = h.json()
    assert h_json["ok"] is True
    assert isinstance(h_json["networkx"], str) and len(h_json["networkx"]) > 0

    ph = client.get("/planner/health")
    assert ph.status_code == 200
    assert ph.json()["ok"] is True
    assert ph.json()["networkx"] == h_json["networkx"]

    # 2. POST /plan critical path + parallel waves
    plan_res = client.post(
        "/plan",
        json={
            "nodes": [
                {"id": "cut_case", "minutes": 30},
                {"id": "flash_fw", "minutes": 10},
                {"id": "wire_pcb", "minutes": 25},
                {"id": "final_test", "minutes": 15},
            ],
            "edges": [
                ["cut_case", "wire_pcb"],
                ["flash_fw", "final_test"],
                ["wire_pcb", "final_test"],
            ],
        },
    )
    assert plan_res.status_code == 200
    pdata = plan_res.json()
    assert pdata["critical_path"] == ["cut_case", "wire_pcb", "final_test"]
    assert pdata["total_minutes"] == pytest.approx(70.0)
    assert pdata["cycles"] == []
    assert pdata["blocked"] == []
    assert pdata["wave"]["cut_case"] == 0
    assert pdata["wave"]["flash_fw"] == 0
    assert pdata["wave"]["final_test"] == 2

    # 3. POST /plan cycle detection + downstream blocking
    cyc_res = client.post(
        "/plan",
        json={
            "nodes": [
                {"id": "ok_step", "minutes": 10},
                {"id": "loop_a", "minutes": 5},
                {"id": "loop_b", "minutes": 5},
                {"id": "downstream", "minutes": 12},
            ],
            "edges": [
                ["loop_a", "loop_b"],
                ["loop_b", "loop_a"],
                ["loop_b", "downstream"],
            ],
        },
    )
    assert cyc_res.status_code == 200
    cdata = cyc_res.json()
    assert cdata["cycles"] == [["loop_a", "loop_b"]]
    assert cdata["blocked"] == ["downstream", "loop_a", "loop_b"]
    assert cdata["order"] == ["ok_step"]

    # 4. POST /route 3D wire routing around an obstacle
    route_res = client.post(
        "/route",
        json={
            "space": {"min": [0, 0, 0], "max": [40, 20, 12]},
            "obstacles": [{"id": "battery", "min": [16, 4, 0], "max": [24, 16, 10]}],
            "nets": [
                {
                    "id": "vbat",
                    "terminals": [
                        {"id": "J1:1", "pos": [4, 10, 6]},
                        {"id": "J2:1", "pos": [36, 10, 6]},
                    ],
                }
            ],
            "cell": 2.0,
        },
    )
    assert route_res.status_code == 200
    rdata = route_res.json()
    assert rdata["routed"] == 1
    assert rdata["failed"] == 0
    assert rdata["nets"][0]["ok"] is True
    assert rdata["nets"][0]["length"] > 30.0

    # 5. POST /impact downstream reachability grouped by section
    imp_res = client.post(
        "/impact",
        json={
            "nodes": [
                {"id": "req_1", "section": "requirements"},
                {"id": "part_1", "section": "parts"},
                {"id": "test_1", "section": "tests"},
            ],
            "edges": [["req_1", "part_1"], ["part_1", "test_1"]],
            "changed": ["req_1"],
        },
    )
    assert imp_res.status_code == 200
    idata = imp_res.json()
    assert idata["total"] == 2
    assert idata["by_section"]["parts"] == ["part_1"]
    assert idata["by_section"]["tests"] == ["test_1"]

    # 6. GET /enclosure/health reports YAPP version
    enc_h = client.get("/enclosure/health")
    assert enc_h.status_code == 200
    enc_json = enc_h.json()
    assert "yapp" in enc_json and "YAPP_Box" in enc_json["yapp"]
    assert "ok" in enc_json

    # 7. POST /enclosure/yapp returns 422 cleanly on NaN (never 500) and 503 when openscad absent
    nan_res = client.post(
        "/enclosure/yapp",
        content='{"outer":[100,60,30],"wall":NaN,"floor":2,"lid":2,"cornerRadius":3,"clearance":1,"lidType":"snap","screw":{"name":"M3","clearance":3.4,"pin":2.6,"boss":6}}',
        headers={"Content-Type": "application/json"},
    )
    assert nan_res.status_code == 422

    monkeypatch.setattr(routes_planner.shutil, "which", lambda _exe: None)
    no_scad = client.post(
        "/enclosure/yapp",
        json={
            "outer": [80, 50, 25],
            "wall": 2.0,
            "floor": 2.0,
            "lid": 2.0,
            "cornerRadius": 3.0,
            "clearance": 1.0,
            "lidType": "snap",
            "screw": {"name": "M3", "clearance": 3.4, "pin": 2.6, "boss": 6.0},
        },
    )
    assert no_scad.status_code == 503

    # 8. Verify GPL subprocess isolation: wireviz is never imported in sys.modules
    import sys

    assert "wireviz" not in sys.modules
