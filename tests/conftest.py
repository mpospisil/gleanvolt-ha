"""Fixtures: a Gleanvolt 1.3.2 (or, for the gates, 1.5.0, 1.3.0 and 1.2.0) answering on 192.168.1.20:8090, mocked at the HTTP layer."""

from __future__ import annotations

import copy
from typing import Any

from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.gleanvolt.const import DOMAIN

HOST = "192.168.1.20"
PORT = 8090
KEY = "secret-key"
BASE = f"http://{HOST}:{PORT}/api/v1"
SYSTEM_ID = "home-roof"

HEALTH: dict[str, Any] = {
    "ok": True,
    "version": "1.3.2 (8c1d2e4)",
    "systemId": SYSTEM_ID,
    "systemName": "Home roof",
    "now": "2026-11-13T10:00:00+01:00",
    "timeZoneId": "Europe/Prague",
    "lastPollAt": "2026-11-13T09:59:58+01:00",
    "lastPollAgeSeconds": 2.1,
    "mode": "off",
    "dryRun": False,
    "forecastAvailable": True,
    "forecastRetrievedAt": "2026-11-13T06:00:00+01:00",
    "weatherConfigured": False,
    "vehicleAvailable": True,
    "vehicleAgeSeconds": 600,
    "vehicleStale": False,
    "energyHistoryAvailable": True,
    "sessionHistoryAvailable": True,
    "secretStore": "owner-only files (0600) in the data directory",
}

STATUS: dict[str, Any] = {
    "timestamp": "2026-11-13T10:00:00+01:00",
    "mode": "off",
    "state": "disabled",
    "dryRun": False,
    "holdingControl": False,
    "solarPowerWatts": 3200.0,
    "forecastSolarPowerWatts": 2900.0,
    "gridPowerWatts": -1200.0,
    "batteryPowerWatts": 1500.0,
    "batterySocPercent": 64.0,
    "evChargerPowerWatts": 0.0,
    "evChargingCurrentAmps": 0,
    "targetCurrentAmps": None,
    "activeCurrentAmps": 6,
    "surplusWatts": None,
    "chargerStatus": "suspendedEvse",
    "carConnected": True,
    "sessionEnergyWh": 4321.0,
    "loanPowerWatts": 0.0,
    "loanedTodayWh": 0.0,
    "tomorrowForecastWh": 18400.0,
    "batteryHold": {"enabled": True, "requested": False, "active": False, "targetWatts": None},
    "dayPlan": None,
    "targetedPlan": None,
    "fastCharge": None,
    "lowTariff": None,
    "untilFull": None,
    "settings": {
        "minBatterySocPercent": 20.0,
        "socResumeMarginPercent": 5.0,
        "minSolarSurplusWatts": 1400.0,
    },
    "chargerAvailable": True,
    "chargerState": "available",
    "chargerReason": None,
    "suspendedSince": None,
}

# The price limit and the grid prices (gleanvolt #538) came in 1.5: its /status carries priceLimit.
HEALTH_1_5: dict[str, Any] = {**HEALTH, "version": "1.5.0 (cfac796)"}
STATUS_1_5: dict[str, Any] = {**STATUS, "priceLimit": None}

# Charger availability (#441) came in 1.3.1: a 1.3.0 /status has the settings and not these.
CHARGER_FIELDS = ("chargerAvailable", "chargerState", "chargerReason", "suspendedSince")
HEALTH_1_3_0: dict[str, Any] = {**HEALTH, "version": "1.3.0 (8c1d2e4)"}
STATUS_1_3_0: dict[str, Any] = {
    key: value for key, value in STATUS.items() if key not in CHARGER_FIELDS
}

# The same installation before 1.3: no runtime settings on /status.
HEALTH_1_2: dict[str, Any] = {**HEALTH, "version": "1.2.0 (31bf347)"}
STATUS_1_2: dict[str, Any] = {
    key: value for key, value in STATUS_1_3_0.items() if key != "settings"
}

VEHICLE: dict[str, Any] = {
    "available": True,
    "capturedAt": "2026-11-13T09:50:00+01:00",
    "ageSeconds": 600,
    "stale": False,
    "socPercent": 41.0,
    "rangeMetres": 152000.0,
    "chargeTimeRemainingSeconds": None,
    "chargeState": "idle",
    "plugState": "connected",
    "sourceId": "skoda",
    "canTargetSoc": True,
    "vehicle": None,
}

TARIFF: dict[str, Any] = {
    "provider": "Table",
    "providerName": "Table",
    "currency": "CZK",
    "unavailable": None,
    "now": {"rate": "low", "pricePerKwh": 2.5, "until": "2026-11-13T12:00:00+01:00"},
    "windows": [],
    "lowPricePerKwh": 2.5,
    "highPricePerKwh": 5.0,
}

LOW_TARIFF_ONLY = {"fastNoBattery": False, "solarGrid": True, "tariffKnown": True}
PRICE_LIMIT: dict[str, Any] = {
    "maxPricePerKwh": 3.0,
    "fastNoBattery": {"enabled": False, "maxPricePerKwh": 3.0},
    "solarGrid": {"enabled": True, "maxPricePerKwh": 3.0},
    "lowTariffPricePerKwh": 2.5,
    "currency": "CZK",
}
GRID_PRICES: dict[str, Any] = {
    "from": "2026-11-13T00:00:00+01:00",
    "to": "2026-11-15T00:00:00+01:00",
    "currency": "CZK",
    "slots": [
        {
            "start": "2000-01-01T00:00:00+00:00",
            "end": "2000-01-01T01:00:00+00:00",
            "importFinalPerKwh": 9.0,
            "importSpotPerKwh": 7.0,
            "exportFinalPerKwh": 1.0,
            "exportSpotPerKwh": 1.2,
        },
        {
            "start": "2000-01-01T01:00:00+00:00",
            "end": "2100-01-01T00:00:00+00:00",
            "importFinalPerKwh": 4.25,
            "importSpotPerKwh": 2.1,
            "exportFinalPerKwh": 1.75,
            "exportSpotPerKwh": 2.0,
        },
    ],
}
UNTIL_FULL = {"untilFull": False, "session": None}
FORECAST: dict[str, Any] = {
    "retrievedAt": "2026-11-13T06:00:00+01:00",
    "days": [],
    "todayExpectedWh": 12400.0,
    "todayRemainingWh": 5100.0,
    "tomorrowExpectedWh": 18400.0,
    "peakPowerWatts": 3900.0,
    "periods": [],
    "weather": None,
}


def action(succeeded: bool = True, message: str | None = None, status: dict | None = None) -> dict:
    return {
        "succeeded": succeeded,
        "message": message,
        "target": None,
        "status": status,
        "fast": None,
    }


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/ in every test."""


@pytest.fixture
def status() -> dict[str, Any]:
    return copy.deepcopy(STATUS)


def mock_api(
    aioclient_mock: AiohttpClientMocker,
    *,
    status: dict[str, Any] | None = None,
    health: dict[str, Any] | None = None,
) -> None:
    """Every GET the integration makes, answering as a healthy 1.3.2 unless told otherwise."""
    aioclient_mock.get(f"{BASE}/health", json=health or HEALTH)
    aioclient_mock.get(f"{BASE}/status", json=status or STATUS)
    aioclient_mock.get(f"{BASE}/vehicle", json=VEHICLE)
    aioclient_mock.get(f"{BASE}/tariff", json=TARIFF)
    aioclient_mock.get(f"{BASE}/charging/low-tariff-only", json=LOW_TARIFF_ONLY)
    aioclient_mock.get(f"{BASE}/charging/price-limit", json=PRICE_LIMIT)
    aioclient_mock.get(f"{BASE}/grid-prices/timeline", json=GRID_PRICES)
    aioclient_mock.get(f"{BASE}/charging/until-full", json=UNTIL_FULL)
    aioclient_mock.get(f"{BASE}/forecast", json=FORECAST)


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Home roof",
        unique_id=SYSTEM_ID,
        data={CONF_HOST: HOST, CONF_PORT: PORT, CONF_API_KEY: KEY},
    )


@pytest.fixture
async def loaded_entry(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> MockConfigEntry:
    mock_api(aioclient_mock)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
