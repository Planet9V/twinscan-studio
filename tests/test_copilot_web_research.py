"""Tests for Co-Pilot & CLI Live Web Research, Perplexity API, OpenRouter Sonar & Research-to-Canvas."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.routes_microbit as routes_microbit
from src.ai.tool_registry import TwinScanToolRegistry
from src.db.audit_store import InMemoryAuditStore
from src.db.repository import InMemoryTwinRepository
from src.microbit.ai_copilot import run_microbit_copilot_turn
from src.microbit.project_store import MicrobitProjectStore
from src.microbit.web_research import (
    is_safe_public_url,
    run_hardware_web_research,
)
from src.security.policy_gate import PolicyGate


def _make_client(settings_override: dict | None = None) -> tuple[TestClient, InMemoryTwinRepository, str]:
    app = FastAPI()
    repo = InMemoryTwinRepository()
    if settings_override:
        repo.upsert_settings(settings_override, source_ip="test")
    store = MicrobitProjectStore()
    store.attach_repository(repo)
    audit = InMemoryAuditStore()
    app.state.twin_repo = repo
    app.state.microbit_store = store
    app.state.policy_gate = PolicyGate(audit)
    app.state.runtime = SimpleNamespace(repo=repo, estop_active=False)
    app.include_router(routes_microbit.router)
    client = TestClient(app)

    proj = client.post(
        "/api/microbit/projects",
        json={"name": "XIAO Research Node", "board_id": "xiao_mg24_sense"},
    ).json()["project"]
    return client, repo, proj["id"]


def test_ssrf_url_guard_blocks_private_and_metadata_hosts() -> None:
    """Rejects private, loopback, metadata, and non-HTTP URLs while allowing public docs."""
    assert is_safe_public_url("https://wiki.seeedstudio.com/xiao_mg24_getting_started/") is True
    assert is_safe_public_url("http://127.0.0.1:8000/secret") is False
    assert is_safe_public_url("http://localhost:3000/") is False
    assert is_safe_public_url("http://169.254.169.254/latest/meta-data/") is False
    assert is_safe_public_url("http://10.0.0.5/internal") is False
    assert is_safe_public_url("http://192.168.1.1/admin") is False
    assert is_safe_public_url("file:///etc/passwd") is False


@pytest.mark.asyncio
async def test_perplexity_direct_api_research_returns_specs_and_citations() -> None:
    """Direct Perplexity Sonar endpoint returns structured module specs and citations."""
    captured_urls: list[str] = []

    async def fake_post(url: str, *, headers: dict, json_body: dict) -> dict:
        captured_urls.append(url)
        assert json_body["model"] == "sonar-pro"
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "summary": "INA219 measures bus voltage and shunt current over I2C 0x40 at 3.3V.",
                                "schematic_notes": ["Wire SDA->D4, SCL->D5, VCC->3V3, GND->GND."],
                                "code_example": {
                                    "language": "Arduino C++ (.ino)",
                                    "filename": "ina219_xiao.ino",
                                    "code": "#include <Wire.h>\nvoid setup(){Wire.begin();}\nvoid loop(){}",
                                },
                                "discovered_components": [
                                    {
                                        "name": "INA219 Current Sensor",
                                        "category": "sensor",
                                        "dimensions_mm": [25.5, 22.3, 6.0],
                                        "voltage_v": 3.3,
                                        "current_ma": 1.0,
                                        "unit_cost_usd": 5.5,
                                        "protocol": "I2C",
                                        "i2c_address": "0x40",
                                        "recommended_pin": "D4",
                                        "summary": "TI INA219 I2C power monitor (0x40).",
                                    }
                                ],
                            }
                        )
                    }
                }
            ],
            "citations": ["https://www.ti.com/lit/ds/symlink/ina219.pdf"],
        }

    with patch("src.microbit.web_research._http_post_json_with_retry", side_effect=fake_post):
        rep = await run_hardware_web_research(
            query="INA219 current sensor for XIAO MG24",
            board_id="xiao_mg24_sense",
            research_model="pplx-direct:sonar-pro",
            perplexity_api_key="pplx-test-secret",
            perplexity_base_url="https://api.perplexity.ai",
        )

    assert captured_urls == ["https://api.perplexity.ai/chat/completions"]
    assert rep["provider"] == "perplexity_direct"
    assert rep["model_used"] == "sonar-pro"
    assert rep["discovered_components"][0]["i2c_address"] == "0x40"
    assert any("ti.com" in c["url"] for c in rep["citations"])


@pytest.mark.asyncio
async def test_openrouter_perplexity_sonar_research_and_retry() -> None:
    """OpenRouter Perplexity Sonar models retry on transient errors and return parsed research."""
    calls = {"n": 0}

    class FakeResponse:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise httpx.HTTPStatusError("err", request=None, response=self)  # type: ignore[arg-type]

        def json(self) -> dict:
            return self._payload

    class FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url: str, headers=None, json=None):
            calls["n"] += 1
            if calls["n"] == 1:
                raise httpx.ConnectTimeout("transient")
            return FakeResponse(
                200,
                {
                    "choices": [
                        {
                            "message": {
                                "content": '{"summary":"VL53L0X ToF sensor 0x29 works on 3.3V I2C.","schematic_notes":["D4/D5 I2C"],"code_example":{"language":"Arduino C++ (.ino)","filename":"vl53.ino","code":"#include <Wire.h>"},"discovered_components":[{"name":"VL53L0X ToF","category":"sensor","dimensions_mm":[21,13,3.5],"voltage_v":3.3,"current_ma":19,"protocol":"I2C","i2c_address":"0x29","recommended_pin":"D4"}],"citations":[{"title":"ST VL53L0X","url":"https://www.st.com/en/imaging-and-photonics-solutions/vl53l0x.html","snippet":"ToF"}]}'
                            }
                        }
                    ]
                },
            )

    with patch("src.microbit.web_research.httpx.AsyncClient", FakeClient):
        rep = await run_hardware_web_research(
            query="VL53L0X deep specs",
            board_id="xiao_mg24_sense",
            research_model="perplexity/sonar-deep-research",
            openrouter_api_key="or-test-key",
        )

    assert calls["n"] == 2
    assert rep["provider"] == "openrouter"
    assert rep["model_used"] == "perplexity/sonar-deep-research"
    assert rep["discovered_components"][0]["name"] == "VL53L0X ToF"


@pytest.mark.asyncio
async def test_zero_key_public_web_research_fallback() -> None:
    """Zero-key public search queries DuckDuckGo/GitHub/Wikipedia and generates board-native specs & code."""
    fake_web = [
        {
            "title": "Bosch BME280 Datasheet",
            "url": "https://www.bosch-sensortec.com/products/environmental-sensors/humidity-sensors-bme280/",
            "snippet": "BME280 temperature humidity pressure I2C 0x76 3.3V",
        },
        {
            "title": "GitHub: adafruit/Adafruit_BME280_Library",
            "url": "https://github.com/adafruit/Adafruit_BME280_Library",
            "snippet": "[C++] Arduino library for BME280",
        },
    ]
    with patch("src.microbit.web_research.search_public_web", AsyncMock(return_value=fake_web)):
        rep_xiao = await run_hardware_web_research(query="BME280", board_id="xiao_mg24_sense")
        rep_mbit = await run_hardware_web_research(query="BME280", board_id="microbit_v2")

    assert rep_xiao["provider"] == "public_web"
    assert rep_xiao["discovered_components"][0]["i2c_address"] == "0x76"
    assert "Wire.begin()" in rep_xiao["code_example"]["code"]
    assert rep_mbit["code_example"]["language"] == "MicroPython"
    assert "i2c.init" in rep_mbit["code_example"]["code"]
    assert len(rep_xiao["citations"]) == 2


def test_cli_research_and_research_add_end_to_end() -> None:
    """CLI /research and /research-add discover specs, log to PolicyGate, register & ERC-wire onto canvas."""
    client, _, pid = _make_client()

    with patch(
        "src.microbit.web_research.search_public_web",
        AsyncMock(
            return_value=[
                {
                    "title": "BME280 Guide",
                    "url": "https://wiki.seeedstudio.com/bme280/",
                    "snippet": "BME280 I2C 0x76 3.3V sensor",
                }
            ]
        ),
    ):
        r1 = client.post(f"/api/microbit/projects/{pid}/chat", json={"message": "/research BME280"})
        assert r1.status_code == 200
        d1 = r1.json()
        assert "[WEB RESEARCH" in d1["assistant_reply"]
        assert d1["research_report"]["discovered_components"][0]["i2c_address"] == "0x76"
        assert d1["tool_trace"][0]["tool"] == "cli:/research"

        r2 = client.post(f"/api/microbit/projects/{pid}/chat", json={"message": "/research-add VL53L0X"})
        assert r2.status_code == 200
        d2 = r2.json()
        assert "[ADDED TO CANVAS]" in d2["assistant_reply"]
        assert len(d2["project"]["attachments"]) == 1
        assert d2["project"]["attachments"][0]["pin"] == "D4"
        assert d2["project"]["attachments"][0]["secondary_pin"] == "D5"
        assert "accessories" in d2


def test_direct_research_and_add_component_endpoints() -> None:
    """Tests GET /research/models, POST /research, and POST /research/add-component."""
    client, _, pid = _make_client()

    rm = client.get("/api/microbit/research/models")
    assert rm.status_code == 200
    ids = {m["id"] for m in rm.json()["models"]}
    assert "perplexity/sonar-pro" in ids
    assert "perplexity/sonar-deep-research" in ids
    assert "pplx-direct:sonar-pro" in ids

    with patch("src.microbit.web_research.search_public_web", AsyncMock(return_value=[])):
        rr = client.post(
            f"/api/microbit/projects/{pid}/research",
            json={"query": "MPU6050", "mode": "component", "research_model": "public_web"},
        )
        assert rr.status_code == 200
        comp = rr.json()["report"]["discovered_components"][0]
        assert comp["i2c_address"] == "0x68"

    add_res = client.post(
        f"/api/microbit/projects/{pid}/research/add-component",
        json={"component": comp},
    )
    assert add_res.status_code == 200
    body = add_res.json()
    assert body["ok"] is True
    assert body["attachment"]["pin"] == "D4"
    assert len(body["project"]["attachments"]) == 1


@pytest.mark.asyncio
async def test_copilot_plain_english_research_web_tool_call() -> None:
    """TwinScanToolRegistry registers research_web and OpenRouter loop executes it asynchronously."""
    reg = TwinScanToolRegistry()
    names = {t["name"] for t in reg.list_all_tools()}
    assert "research_web" in names

    proj = {"id": "p_res", "name": "Demo", "board_id": "xiao_mg24_sense", "attachments": [], "sim_rules": []}

    class FakeResp:
        def __init__(self, payload: dict):
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._payload

    turn_calls = {"i": 0}

    class FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url: str, headers=None, json=None):
            turn_calls["i"] += 1
            if turn_calls["i"] == 1:
                return FakeResp(
                    {
                        "choices": [
                            {
                                "message": {
                                    "role": "assistant",
                                    "content": "",
                                    "tool_calls": [
                                        {
                                            "id": "call_rw_1",
                                            "type": "function",
                                            "function": {
                                                "name": "research_web",
                                                "arguments": '{"query":"BME280","focus":"component"}',
                                            },
                                        }
                                    ],
                                }
                            }
                        ]
                    }
                )
            return FakeResp(
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "Found Bosch BME280 (I2C 0x76, 3.3V) compatible with XIAO D4/D5.",
                            }
                        }
                    ]
                }
            )

    with (
        patch("src.microbit.ai_copilot.httpx.AsyncClient", FakeClient),
        patch("src.microbit.web_research.search_public_web", AsyncMock(return_value=[])),
    ):
        res = await run_microbit_copilot_turn(
            project=proj,
            user_message="Search the web for BME280 specs",
            openrouter_api_key="or-fake-key",
            research_model="public_web",
        )

    assert res["tool_trace"][0]["tool"] == "research_web"
    assert res["research_report"]["discovered_components"][0]["i2c_address"] == "0x76"


def test_perplexity_api_key_masked_in_admin_settings() -> None:
    """Direct Perplexity API key is encrypted at rest and masked in Admin settings listing."""
    repo = InMemoryTwinRepository()
    repo.upsert_settings({"perplexity_api_key": "pplx-supersecret-123456"}, source_ip="test")
    raw = repo.get_settings_raw()
    assert raw["perplexity_api_key"] == "pplx-supersecret-123456"

    masked = repo.list_settings_masked(
        {"perplexity_api_key": "", "perplexity_base_url": "https://api.perplexity.ai"}
    )
    row = next(item for item in masked if item["key"] == "perplexity_api_key")
    assert row["is_secret"] is True
    assert "supersecret" not in str(row["value"])
