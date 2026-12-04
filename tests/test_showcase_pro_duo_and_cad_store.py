"""Tests for Postgres-backed CAD mesh rehydration and workspace-scoped Pro Duo showcase provisioning."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import trimesh
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_microbit as routes_microbit
import src.api.routes_shipwright as routes_shipwright
import src.microbit.catalog as catalog_mod
from src.db.audit_store import InMemoryAuditStore
from src.db.cad_file_store import InMemoryCadFileStore
from src.db.repository import InMemoryTwinRepository
from src.db.shipwright_credentials import (
    attach_credential_repository,
    invalidate_shipwright_credentials_cache,
)
from src.integrations.shipwright_auth import mint_shipwright_jwt
from src.microbit import cad_kernel
from src.microbit.cad_kernel import (
    check_cad_collisions,
    load_imported_mesh_manifold,
    save_imported_mesh_file,
)
from src.microbit.project_store import MicrobitProjectStore
from src.microbit.showcase_pro_duo import (
    UNIT_A_MESH_ID,
    UNIT_B_MESH_ID,
    ensure_pro_duo_showcase_for_workspace,
)
from src.security.policy_gate import PolicyGate


def _make_client(
    secret: str = "showcase_secret_123",
) -> tuple[TestClient, MicrobitProjectStore, InMemoryCadFileStore, InMemoryTwinRepository]:
    app = FastAPI()
    repo = InMemoryTwinRepository()
    store = MicrobitProjectStore()
    store.attach_repository(repo)
    cad_store = InMemoryCadFileStore()
    cad_store.initialize()
    audit = InMemoryAuditStore()
    app.state.twin_repo = repo
    app.state.microbit_store = store
    app.state.cad_file_store = cad_store
    app.state.policy_gate = PolicyGate(audit_store=audit)
    app.state.runtime = SimpleNamespace(estop_active=False, repo=repo)
    app.include_router(routes_microbit.router)
    app.include_router(routes_shipwright.router)
    repo.upsert_settings(
        {"shipwright_shared_secret": secret} if hasattr(repo, "upsert_settings") else {}
    )
    return TestClient(app), store, cad_store, repo


def test_cad_store_rehydrates_wiped_mesh_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deleting disk CAD STL files cleanly rehydrates them from the CAD file store."""
    monkeypatch.setattr(cad_kernel, "CAD_IMPORTS_DIR", tmp_path / "cad_imports")
    cad_store = InMemoryCadFileStore()
    cad_store.initialize()
    cad_kernel.attach_cad_file_store(cad_store)
    try:
        box = trimesh.creation.box(extents=[40.0, 30.0, 20.0])
        stl_bytes = box.export(file_type="stl")
        meta = save_imported_mesh_file("test_box.stl", stl_bytes, file_id="cad_wipe_test")
        assert meta["mesh_file_id"] == "cad_wipe_test"
        disk_path = (tmp_path / "cad_imports") / "cad_wipe_test.stl"
        assert disk_path.exists()
        assert cad_store.exists("cad_wipe_test")

        # Wipe container disk directory
        disk_path.unlink()
        assert not disk_path.exists()

        # Rehydrate automatically from CAD store
        manifold = load_imported_mesh_manifold("cad_wipe_test")
        assert manifold.volume() > 0
        assert disk_path.exists()
    finally:
        cad_kernel.attach_cad_file_store(None)


def test_showcase_ensure_workspace_isolation_idempotency_and_zero_collisions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Workspace-scoped showcase endpoint creates isolated zero-collision Pro Duo pairs idempotently."""
    monkeypatch.setattr(cad_kernel, "CAD_IMPORTS_DIR", tmp_path / "cad_imports")
    monkeypatch.setattr(catalog_mod, "CUSTOM_COMPONENTS_PATH", tmp_path / "custom_components.json")
    monkeypatch.setenv("SHIPWRIGHT_SHARED_SECRET", "showcase_secret_123")
    monkeypatch.delenv("SHIPWRIGHT_DATABASE_URL", raising=False)
    invalidate_shipwright_credentials_cache()

    prev_repo = catalog_mod._CUSTOM_COMPONENTS_REPO
    client, store, cad_store, _repo = _make_client("showcase_secret_123")
    catalog_mod.attach_custom_components_repository(_repo)
    cad_kernel.attach_cad_file_store(cad_store)
    attach_credential_repository(None)
    try:
        tok_1 = mint_shipwright_jwt("ws_auth2_org1", "baggage-claims", "showcase_secret_123")
        tok_2 = mint_shipwright_jwt("ws_auth2_org2", "baggage-claims", "showcase_secret_123")
        hdr_1 = {"Authorization": f"Bearer {tok_1}"}
        hdr_2 = {"Authorization": f"Bearer {tok_2}"}

        # Unauthenticated rejected
        assert client.post("/api/integrations/shipwright/showcase/ensure").status_code == 401

        # First call provisions both units in ws_auth2_org1
        r1 = client.post("/api/integrations/shipwright/showcase/ensure", headers=hdr_1)
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["ok"] is True
        assert d1["created"] is True
        assert d1["workspace_id"] == "ws_auth2_org1"
        assert d1["unit_a_project_id"] != d1["unit_b_project_id"]

        # Repeat call is idempotent
        r1_again = client.post("/api/integrations/shipwright/showcase/ensure", headers=hdr_1)
        assert r1_again.status_code == 200
        d1_again = r1_again.json()
        assert d1_again["created"] is False
        assert d1_again["unit_a_project_id"] == d1["unit_a_project_id"]
        assert d1_again["unit_b_project_id"] == d1["unit_b_project_id"]

        # Separate Better Auth workspace gets its own isolated copy
        r2 = client.post("/api/integrations/shipwright/showcase/ensure", headers=hdr_2)
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["created"] is True
        assert d2["workspace_id"] == "ws_auth2_org2"
        assert d2["unit_a_project_id"] != d1["unit_a_project_id"]

        # Cross-tenant isolation strictly enforced
        assert client.get(f"/api/microbit/projects/{d2['unit_a_project_id']}", headers=hdr_1).status_code == 403
        listed_1 = client.get("/api/microbit/projects", headers=hdr_1).json()["projects"]
        assert {p["id"] for p in listed_1} == {d1["unit_a_project_id"], d1["unit_b_project_id"]}

        # Inspect wiring + CAD collisions on Unit A and Unit B even after wiping disk cache
        for fn in (tmp_path / "cad_imports").glob("*.stl"):
            fn.unlink()
        assert cad_store.exists(UNIT_A_MESH_ID)
        assert cad_store.exists(UNIT_B_MESH_ID)

        unit_a = store.get_project(d1["unit_a_project_id"])
        unit_b = store.get_project(d1["unit_b_project_id"])
        assert unit_a is not None and unit_b is not None
        assert len(unit_a["attachments"]) == 6
        assert len(unit_b["attachments"]) == 4
        steps_a = len(unit_a["wiring"]["wiring_steps"])
        steps_b = len(unit_b["wiring"]["wiring_steps"])
        assert steps_a + steps_b == 26

        col_a = check_cad_collisions(unit_a)
        col_b = check_cad_collisions(unit_b)
        assert col_a["collision_count"] == 0, col_a
        assert col_b["collision_count"] == 0, col_b

        # Helper direct invocation for default workspace also works cleanly
        res_def = ensure_pro_duo_showcase_for_workspace(store, "default", cad_store=cad_store)
        assert res_def["unit_a_project_id"] == "mb_pro_duo_a"
        assert res_def["unit_b_project_id"] == "mb_pro_duo_b"
    finally:
        cad_kernel.attach_cad_file_store(None)
        catalog_mod.attach_custom_components_repository(prev_repo)
        invalidate_shipwright_credentials_cache()
