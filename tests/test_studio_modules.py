"""Unit and API integration tests for Activatable Studio Modules & Presets."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.app.config import Settings
from src.app.factory import create_app


def _make_client() -> TestClient:
    """Create an isolated FastAPI TestClient backed by in-memory stores."""
    settings = Settings(database_url="", openrouter_api_key="")
    app = create_app(settings=settings)
    return TestClient(app)


def test_get_studio_modules_defaults_to_guided_starter() -> None:
    """Default GET /api/studio/modules returns guided_starter with 5 catalog modules and 5 presets."""
    with _make_client() as client:
        resp = client.get("/api/studio/modules")
        assert resp.status_code == 200
        data = resp.json()
        assert data["preset"] == "guided_starter"
        assert "hardware_cad" in data["active_modules"]
        assert "robot_ops" in data["active_modules"]
        assert "core_system" in data["active_modules"]
        assert len(data["catalog"]) == 5
        assert len(data["presets"]) == 5


def test_apply_preset_and_persist_across_reads() -> None:
    """Applying hardware_maker preset narrows active modules and persists cleanly."""
    with _make_client() as client:
        resp = client.post("/api/studio/modules/preset", json={"preset_id": "hardware_maker"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["preset"] == "hardware_maker"
        assert data["active_modules"] == ["hardware_cad", "core_system"]
        assert "pcb_fabrication" in data["active_submodules"]

        check = client.get("/api/studio/modules").json()
        assert check["preset"] == "hardware_maker"
        assert "robot_ops" not in check["active_modules"]


def test_update_studio_modules_protects_core_system_and_invalid_preset() -> None:
    """PUT /api/studio/modules always preserves core_system and mandatory routes."""
    with _make_client() as client:
        resp = client.put(
            "/api/studio/modules",
            json={
                "preset": "custom",
                "active_modules": ["spatial_twin", "nonexistent_mod"],
                "active_submodules": ["slam", "fake_sub"],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "core_system" in data["active_modules"]
        assert "nonexistent_mod" not in data["active_modules"]
        for mandatory in ("mission", "config", "wiki"):
            assert mandatory in data["active_submodules"]

        bad = client.post("/api/studio/modules/preset", json={"preset_id": "missing_preset"})
        assert bad.status_code == 404
