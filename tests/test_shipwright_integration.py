"""Tests for Shipwright SaaS bridge: JWT/webhook security, envelope v2 sync, Snapmaker 3MF, and claim verification."""

from __future__ import annotations

import base64
import io
import os
import zipfile
from types import SimpleNamespace
from typing import Any, Dict, List

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_microbit as routes_microbit
import src.api.routes_shipwright as routes_shipwright
from src.db.audit_store import InMemoryAuditStore
from src.db.repository import InMemoryTwinRepository
from src.integrations.shipwright_auth import (
    deliver_shipwright_webhook,
    mint_shipwright_jwt,
    sign_shipwright_webhook,
    verify_shipwright_jwt,
)
from src.integrations.shipwright_envelope import build_hardware_envelope_v2
from src.microbit.design_importer import assemble_design_blueprint, parse_design_document
from src.microbit.project_store import MicrobitProjectStore
from src.microbit.prototype_pack import build_prototype_summary
from src.security.policy_gate import PolicyGate
from tests.test_design_file_importer import BAGGAGE_PRO_DUO_SPEC


def _make_client() -> tuple[TestClient, FastAPI, MicrobitProjectStore]:
    app = FastAPI()
    repo = InMemoryTwinRepository()
    store = MicrobitProjectStore()
    store.attach_repository(repo)
    audit = InMemoryAuditStore()
    app.state.twin_repo = repo
    app.state.microbit_store = store
    app.state.policy_gate = PolicyGate(audit_store=audit)
    app.state.runtime = SimpleNamespace(estop_active=False, repo=repo)
    app.include_router(routes_microbit.router)
    app.include_router(routes_shipwright.router)
    return TestClient(app), app, store


def test_shipwright_jwt_mint_verify_expiry_and_tamper(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify HS256 JWT minting, verification, tamper rejection, and expiration checks."""
    monkeypatch.setenv("SHIPWRIGHT_SHARED_SECRET", "super_secret_key_123")
    tok = mint_shipwright_jwt("ws_alpha", "mb_001", "super_secret_key_123", ttl_seconds=120, now_ts=1000)

    claims = verify_shipwright_jwt(f"Bearer {tok}", now_ts=1050)
    assert claims["verified"] is True
    assert claims["workspace_id"] == "ws_alpha"
    assert claims["project_id"] == "mb_001"

    # Expired check
    with pytest.raises(ValueError, match="expired"):
        verify_shipwright_jwt(tok, now_ts=1200)

    # Tampered signature check
    parts = tok.split(".")
    tampered = f"{parts[0]}.{parts[1]}.AAAA"
    with pytest.raises(ValueError, match="signature"):
        verify_shipwright_jwt(tampered, now_ts=1050)

    # Missing header when secret configured
    with pytest.raises(ValueError, match="Missing Bearer token"):
        verify_shipwright_jwt("", now_ts=1050)


def test_shipwright_webhook_signature_and_three_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Webhook delivery signs payloads with HMAC-SHA256 and retries up to 3 times on error."""
    calls: List[Dict[str, Any]] = []

    def _fake_post(url: str, *, content: bytes, headers: Dict[str, str], timeout: float) -> Any:
        calls.append({"url": url, "content": content, "headers": headers, "timeout": timeout})
        if len(calls) < 3:
            raise httpx.ConnectError("transient network failure")
        return SimpleNamespace(status_code=202, text="accepted")

    monkeypatch.setattr(httpx, "post", _fake_post)
    res = deliver_shipwright_webhook(
        "https://emotionalbaggage-production.up.railway.app/api/webhooks/twinscan",
        "shipwright.job.cad.completed",
        {"project_id": "mb_242a508f", "ok": True},
        secret="whsec_test",
        sleep_fn=lambda _s: None,
    )
    assert res["ok"] is True
    assert res["attempts"] == 3
    assert res["status_code"] == 202
    assert len(calls) == 3
    expected_sig = sign_shipwright_webhook(calls[0]["content"], "whsec_test")
    assert calls[2]["headers"]["X-Shipwright-Signature"] == expected_sig
    assert calls[2]["headers"]["X-Shipwright-Event"] == "shipwright.job.cad.completed"


def test_shipwright_envelope_sync_jobs_and_snapmaker_3mf(monkeypatch: pytest.MonkeyPatch) -> None:
    """End-to-end Shipwright health, Pro Duo envelope v2, sync lock, jobs, Snapmaker 3MF, and claim verification."""
    monkeypatch.delenv("SHIPWRIGHT_SHARED_SECRET", raising=False)
    client, _app, store = _make_client()

    # 1. Health endpoint
    h = client.get("/api/integrations/shipwright/health")
    assert h.status_code == 200
    assert h.json()["ok"] is True
    assert h.json()["schema_version"] == "hardware.envelope/v2"

    # 2. Seed linked Pro Duo (Unit A + Unit B) in store
    import asyncio

    bp = asyncio.run(parse_design_document(BAGGAGE_PRO_DUO_SPEC, filename="baggage_claims_pro_duo.md"))
    built = assemble_design_blueprint(store, bp, build_enclosures=True, generate_firmware=True)
    proj_a = built["created_projects"][0]

    # 3. Export canonical hardware.envelope/v2 including sibling unit
    env_res = client.get(f"/api/integrations/shipwright/projects/{proj_a['id']}/envelope")
    assert env_res.status_code == 200
    env = env_res.json()["envelope"]
    assert env["schema_version"] == "hardware.envelope/v2"
    assert len(env["units"]) == 2
    assert env["units"][0]["bom"][0]["role"] == "mcu"
    assert env["units"][0]["bom"][0]["cost_usd"] > 0
    assert env["units"][1]["bom"][0]["role"] == "mcu"
    assert env["units"][1]["bom"][0]["cost_usd"] > 0
    for unit in env["units"]:
        unit_cost_rollup = unit["unit_cost_rollup"]
        assert unit_cost_rollup["prototype_bom_usd"] > 0
        assert unit_cost_rollup["filament_cost_usd"] > 0
        assert unit_cost_rollup["total_prototype_unit_usd"] == pytest.approx(
            round(unit_cost_rollup["prototype_bom_usd"] + unit_cost_rollup["filament_cost_usd"], 2),
            abs=1e-6,
        )
    assert env["economics"]["total_prototype_cost_usd"] > 25.0
    assert env["economics"]["total_prototype_cost_usd"] == pytest.approx(
        round(sum(u["unit_cost_rollup"]["total_prototype_unit_usd"] for u in env["units"]), 2),
        abs=1e-6,
    )
    assert "T2" in env["units"][0]["mechanics"]["toolhead_map"]

    # 4. Bidirectional envelope sync & optimistic lock check
    env_v2 = dict(env)
    env_v2["revision"] = {"seq": 5, "sha256": env["revision"]["sha256"], "source": "shipwright"}
    sync_ok = client.post("/api/integrations/shipwright/envelope/sync", json={"envelope": env_v2})
    assert sync_ok.status_code == 200
    assert sync_ok.json()["ok"] is True
    assert set(sync_ok.json()["updated_project_ids"]) == {u["project_id"] for u in env["units"]}

    env_stale = dict(env_v2)
    env_stale["revision"] = {"seq": 2, "sha256": env["revision"]["sha256"], "source": "shipwright"}
    sync_conflict = client.post("/api/integrations/shipwright/envelope/sync", json={"envelope": env_stale})
    assert sync_conflict.status_code == 409

    # 5. Engineering jobs: ERC, Snapmaker 3MF, PCB Gerber, Firmware
    erc_res = client.post("/api/integrations/shipwright/jobs/erc", json={"project_id": proj_a["id"]})
    assert erc_res.status_code == 200
    assert erc_res.json()["summary"]["erc"]["ok"] is True

    sm_res = client.post("/api/integrations/shipwright/jobs/snapmaker_3mf", json={"project_id": proj_a["id"]})
    assert sm_res.status_code == 200
    sm_data = sm_res.json()
    assert sm_data["artifact_filename"].endswith(".3mf")
    raw_3mf = base64.b64decode(sm_data["artifact_b64"])
    with zipfile.ZipFile(io.BytesIO(raw_3mf), "r") as zf:
        names = set(zf.namelist())
        assert "3D/3dmodel.model" in names
        assert "Metadata/model_settings.config" in names
        assert "Metadata/snapmaker_u1_manifest.json" in names
        assert '<metadata key="extruder"' in zf.read("Metadata/model_settings.config").decode("utf-8")

    fw_res = client.post("/api/integrations/shipwright/jobs/firmware", json={"project_id": proj_a["id"]})
    assert fw_res.status_code == 200
    assert fw_res.json()["artifact_filename"].endswith(".zip")

    pcb_res = client.post("/api/integrations/shipwright/jobs/pcb", json={"project_id": proj_a["id"]})
    assert pcb_res.status_code == 200
    assert pcb_res.json()["artifact_filename"].endswith(".zip")

    # 6. Research claim verification with mocked web_research
    async def _fake_research(**kwargs: Any) -> Dict[str, Any]:
        return {
            "provider": "perplexity_direct",
            "summary": f"Verified spec for {kwargs.get('query')}",
            "sources": [{"title": "Seeed Docs", "url": "https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/"}],
            "component": {"name": "XIAO ESP32S3"},
        }

    monkeypatch.setattr(routes_shipwright, "run_hardware_web_research", _fake_research)
    claim_res = client.post(
        "/api/integrations/shipwright/research/verify-claims",
        json={"claims": [{"id": "clm_01", "query": "Seeed XIAO ESP32S3 LiPo charge current"}]},
    )
    assert claim_res.status_code == 200
    cjson = claim_res.json()
    assert cjson["verified_count"] == 1
    assert cjson["results"][0]["status"] == "verified"
    assert len(cjson["results"][0]["citations"]) == 1


def test_shipwright_envelope_bom_cost_rollup_no_double_counting() -> None:
    """Verify MCU + BOM costs match compute_engineering_bom without double-counting the 3D Print row."""
    import asyncio

    _client, _app, store = _make_client()
    bp = asyncio.run(parse_design_document(BAGGAGE_PRO_DUO_SPEC, filename="baggage_claims_pro_duo.md"))
    built = assemble_design_blueprint(store, bp, build_enclosures=True, generate_firmware=True)
    proj_a, proj_b = built["created_projects"][0], built["created_projects"][1]

    env = build_hardware_envelope_v2(store, proj_a["id"], include_siblings=True)
    summary_a = build_prototype_summary(proj_a)
    summary_b = build_prototype_summary(proj_b)

    unit_a, unit_b = env["units"][0], env["units"][1]
    assert unit_a["bom"][0]["cost_usd"] == pytest.approx(7.50, abs=0.01)
    assert unit_b["bom"][0]["cost_usd"] == pytest.approx(9.16, abs=0.01)

    # Total unit cost equals compute_engineering_bom total_cost_usd (3D Print row counted once, not twice)
    assert unit_a["unit_cost_rollup"]["total_prototype_unit_usd"] == pytest.approx(
        summary_a["bom"]["total_cost_usd"], abs=0.01
    )
    assert unit_b["unit_cost_rollup"]["total_prototype_unit_usd"] == pytest.approx(
        summary_b["bom"]["total_cost_usd"], abs=0.01
    )
    assert unit_a["unit_cost_rollup"]["prototype_bom_usd"] < unit_a["unit_cost_rollup"]["total_prototype_unit_usd"]
    assert unit_b["unit_cost_rollup"]["prototype_bom_usd"] < unit_b["unit_cost_rollup"]["total_prototype_unit_usd"]
    assert env["economics"]["total_prototype_cost_usd"] == pytest.approx(
        round(summary_a["bom"]["total_cost_usd"] + summary_b["bom"]["total_cost_usd"], 2),
        abs=0.01,
    )
    assert env["economics"]["total_prototype_cost_usd"] > 25.0

    # Project without CAD features still rolls up MCU + accessory costs + fallback filament cost
    bare = store.create_project(name="Bare Sensor Bench Rig", board_id="xiao_esp32s3")
    bare["attachments"] = [
        {"id": "att_1", "accessory_id": "oled_ssd1306", "label": "OLED", "pin": "D4"}
    ]
    bare = store.save_project(bare)
    bare_env = build_hardware_envelope_v2(store, bare["id"], include_siblings=False)
    bare_unit = bare_env["units"][0]
    assert bare_unit["bom"][0]["cost_usd"] == pytest.approx(7.50, abs=0.01)
    assert bare_unit["bom"][1]["cost_usd"] == pytest.approx(5.50, abs=0.01)
    assert bare_unit["unit_cost_rollup"]["prototype_bom_usd"] == pytest.approx(13.00, abs=0.01)
    assert bare_unit["unit_cost_rollup"]["filament_cost_usd"] == pytest.approx(0.55, abs=0.01)
    assert bare_unit["unit_cost_rollup"]["total_prototype_unit_usd"] == pytest.approx(13.55, abs=0.01)


def test_custom_components_persist_in_repository_across_redeploy(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
) -> None:
    """Custom bc_* components persist in app_settings and survive ephemeral disk + memory wipes."""
    import asyncio
    import json

    import src.microbit.catalog as catalog_mod
    from src.microbit.catalog import (
        ACCESSORY_BY_ID,
        MICROBIT_ACCESSORIES,
        MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY,
        add_custom_component,
        attach_custom_components_repository,
        delete_custom_component,
    )

    # Isolate ephemeral JSON file to tmp_path so tests never rely on workspace disk state
    ephemeral_file = tmp_path / "custom_components.json"
    monkeypatch.setattr(catalog_mod, "CUSTOM_COMPONENTS_PATH", ephemeral_file)

    # Snapshot any pre-existing custom components and repo to restore cleanly after test
    prev_repo = catalog_mod._CUSTOM_COMPONENTS_REPO
    prev_custom_specs = [dict(a) for a in MICROBIT_ACCESSORIES if a.get("custom")]

    def _wipe_custom_memory() -> None:
        custom_ids = [a["id"] for a in MICROBIT_ACCESSORIES if a.get("custom")]
        MICROBIT_ACCESSORIES[:] = [a for a in MICROBIT_ACCESSORIES if not a.get("custom")]
        for cid in custom_ids:
            ACCESSORY_BY_ID.pop(cid, None)

    try:
        _wipe_custom_memory()
        repo = InMemoryTwinRepository()
        store = MicrobitProjectStore()
        store.attach_repository(repo)

        bp = asyncio.run(parse_design_document(BAGGAGE_PRO_DUO_SPEC, filename="baggage_claims_pro_duo.md"))
        built = assemble_design_blueprint(store, bp, build_enclosures=True, generate_firmware=True)
        proj_a = built["created_projects"][0]

        bc_ids_before = sorted(cid for cid in ACCESSORY_BY_ID if cid.startswith("bc_"))
        assert len(bc_ids_before) >= 8
        cost_by_id_before = {cid: ACCESSORY_BY_ID[cid]["unit_cost_usd"] for cid in bc_ids_before}

        # Verify persisted into repository app_settings
        raw_settings = repo.get_settings_raw()
        assert MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY in raw_settings
        persisted_list = json.loads(raw_settings[MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY])
        assert isinstance(persisted_list, list)
        persisted_ids = {item["id"] for item in persisted_list}
        assert set(bc_ids_before).issubset(persisted_ids)

        env_before = build_hardware_envelope_v2(store, proj_a["id"], include_siblings=True)
        total_before = env_before["economics"]["total_prototype_cost_usd"]
        assert total_before > 50.0

        # Simulate ephemeral Railway container redeploy: wipe container disk + in-memory custom catalog
        if ephemeral_file.exists():
            ephemeral_file.unlink()
        _wipe_custom_memory()
        assert not any(cid.startswith("bc_") for cid in ACCESSORY_BY_ID)
        env_wiped = build_hardware_envelope_v2(store, proj_a["id"], include_siblings=True)
        assert env_wiped["economics"]["total_prototype_cost_usd"] < 30.0

        # Restore from repository (PostgreSQL app_settings equivalent)
        restored_count = attach_custom_components_repository(repo)
        assert restored_count == len(persisted_list)

        for cid in bc_ids_before:
            assert cid in ACCESSORY_BY_ID
            restored_spec = ACCESSORY_BY_ID[cid]
            assert restored_spec["custom"] is True
            assert restored_spec.get("svg_icon_kind")
            assert restored_spec.get("default_pins_by_board")
            assert restored_spec["unit_cost_usd"] == pytest.approx(cost_by_id_before[cid], abs=1e-6)

        # Fresh store hydrated from the same repository reproduces full > $50 BOM cost
        restarted_store = MicrobitProjectStore()
        restarted_store.attach_repository(repo)
        env_after = build_hardware_envelope_v2(restarted_store, proj_a["id"], include_siblings=True)
        assert env_after["economics"]["total_prototype_cost_usd"] > 50.0
        assert env_after["economics"]["total_prototype_cost_usd"] == pytest.approx(total_before, abs=0.01)

        # Verify delete_custom_component also updates persisted repository state
        temp_part = add_custom_component({"id": "custom_ephemeral_probe", "name": "Temp Probe", "unit_cost_usd": 3.25})
        assert temp_part["id"] == "custom_ephemeral_probe"
        assert any(
            item["id"] == "custom_ephemeral_probe"
            for item in json.loads(repo.get_settings_raw()[MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY])
        )
        assert delete_custom_component("custom_ephemeral_probe") is True
        assert all(
            item["id"] != "custom_ephemeral_probe"
            for item in json.loads(repo.get_settings_raw()[MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY])
        )

        # Verify empty repository gets seeded from already-loaded local custom components
        empty_repo = InMemoryTwinRepository()
        seeded_count = attach_custom_components_repository(empty_repo)
        assert seeded_count >= len(bc_ids_before)
        seeded_list = json.loads(empty_repo.get_settings_raw()[MICROBIT_CUSTOM_COMPONENTS_SETTING_KEY])
        assert set(bc_ids_before).issubset({item["id"] for item in seeded_list})
    finally:
        attach_custom_components_repository(None)
        _wipe_custom_memory()
        for spec in prev_custom_specs:
            if spec["id"] not in ACCESSORY_BY_ID:
                MICROBIT_ACCESSORIES.append(spec)
                ACCESSORY_BY_ID[spec["id"]] = spec
        catalog_mod._CUSTOM_COMPONENTS_REPO = prev_repo
