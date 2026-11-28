"""Unit and API tests for the Electrical & Protocol Interface Compatibility Engine."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes_microbit import router as microbit_router
from src.microbit.interface_rules import evaluate_interface_connection


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(microbit_router)
    return TestClient(app)


def test_deny_power_rail_signal_short() -> None:
    """Connecting a module signal port directly to 3V or GND must be denied."""
    res = evaluate_interface_connection(
        board_id="microbit_v2",
        accessory_id="sg90_servo",
        target_pin="GND",
        target_role="signal",
    )
    assert res["decision"] == "deny"
    assert res["allowed"] is False
    assert "power" in res["title"].lower()
    assert len(res["suggested_pins"]) > 0


def test_deny_i2c_sensor_on_non_i2c_pin() -> None:
    """An I2C sensor (AHT10 0x38) must be denied on a non-I2C pin like P0."""
    res = evaluate_interface_connection(
        board_id="microbit_v2",
        accessory_id="hiwonder_temp_hum_v11",
        target_pin="P0",
    )
    assert res["decision"] == "deny"
    assert res["allowed"] is False
    assert "i2c" in res["title"].lower()
    assert "P19" in res["suggested_pins"]


def test_permit_i2c_bus_sharing_with_different_addresses() -> None:
    """Two I2C devices with different addresses (0x38 AHT10 + 0x3C OLED) may share P19/P20."""
    existing = [{"id": "att_1", "accessory_id": "hiwonder_temp_hum_v11", "label": "AHT10", "pin": "P19", "secondary_pin": "P20"}]
    res = evaluate_interface_connection(
        board_id="microbit_v2",
        accessory_id="oled_ssd1306",
        target_pin="P19",
        existing_attachments=existing,
    )
    assert res["decision"] == "permit"
    assert res["allowed"] is True
    assert res["auto_secondary_pin"] == "P20"


def test_deny_i2c_address_collision() -> None:
    """Two identical I2C devices sharing the same address (0x38) on the same bus must be denied."""
    existing = [{"id": "att_1", "accessory_id": "hiwonder_temp_hum_v11", "label": "AHT10 #1", "pin": "P19", "secondary_pin": "P20"}]
    res = evaluate_interface_connection(
        board_id="microbit_v2",
        accessory_id="hiwonder_temp_hum_v11",
        target_pin="P19",
        existing_attachments=existing,
    )
    assert res["decision"] == "deny"
    assert res["allowed"] is False
    assert "0x38" in res["title"]


def test_deny_exclusive_gpio_pin_conflict() -> None:
    """Connecting a servo to P0 when P0 is already owned by a speaker must be denied."""
    existing = [{"id": "att_spk", "accessory_id": "external_speaker", "label": "Speaker", "pin": "P0"}]
    res = evaluate_interface_connection(
        board_id="microbit_v2",
        accessory_id="sg90_servo",
        target_pin="P0",
        existing_attachments=existing,
    )
    assert res["decision"] == "deny"
    assert res["allowed"] is False
    assert "P0" in res["title"]
    assert "P0" not in res["suggested_pins"]


def test_warn_5v_ultrasonic_on_3v3_microbit() -> None:
    """5V Hiwonder Glowing Ultrasonic v5.6 on micro:bit P19 is permitted WITH a 5V level-shifter warning."""
    res = evaluate_interface_connection(
        board_id="microbit_v2",
        accessory_id="hiwonder_ultrasonic_v56",
        target_pin="P19",
    )
    assert res["decision"] == "warn"
    assert res["allowed"] is True
    assert any("5.0V" in r or "5V" in r for r in res["reasons"])


def test_deny_usb_lidar_on_microbit_and_permit_on_pi5() -> None:
    """LD19 USB LiDAR is denied on micro:bit P0 and permitted on Raspberry Pi 5 USB0."""
    denied = evaluate_interface_connection(
        board_id="microbit_v2",
        accessory_id="ld19_lidar",
        target_pin="P0",
    )
    assert denied["decision"] == "deny"
    assert denied["allowed"] is False

    permitted = evaluate_interface_connection(
        board_id="rpi5_16gb",
        accessory_id="ld19_lidar",
        target_pin="USB0",
    )
    assert permitted["decision"] == "permit"
    assert permitted["allowed"] is True


def test_validate_connection_api_endpoint() -> None:
    """POST /api/microbit/validate-connection returns structured permit/warn/deny verdicts."""
    client = _client()
    r = client.post(
        "/api/microbit/validate-connection",
        json={
            "board_id": "microbit_v2",
            "accessory_id": "hiwonder_temp_hum_v11",
            "target_pin": "P0",
            "existing_attachments": [],
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["decision"] == "deny"
    assert body["allowed"] is False
    assert "P19" in body["suggested_pins"]
