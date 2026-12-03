"""Charger availability (gleanvolt #441, #513): Gleanvolt 1.3.1 and later say on /status whether the
charger can be controlled, and when the running mode was suspended for it."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import HEALTH, HEALTH_1_3_0, STATUS, STATUS_1_3_0, mock_api

CHARGER = "sensor.home_roof_charger"
UNAVAILABLE = "binary_sensor.home_roof_charger_unavailable"
SUSPENDED_SINCE = "sensor.home_roof_suspended_since"
CONTROL_STATE = "sensor.home_roof_control_state"
ENTITIES = (CHARGER, UNAVAILABLE, SUSPENDED_SINCE)

SUSPENDED = {
    **STATUS,
    "mode": "solar",
    "state": "suspended",
    "chargerAvailable": False,
    "chargerState": "needsOwner",
    "chargerReason": "The charger plugin asks for its owner.",
    "suspendedSince": "2026-11-13T09:40:00+01:00",
}


async def _setup(
    hass: HomeAssistant, entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker, **api
) -> None:
    mock_api(aioclient_mock, **api)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_available(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    charger = hass.states.get(CHARGER)
    assert charger.state == "available"
    assert charger.attributes["reason"] is None
    assert charger.attributes["options"] == ["available", "no_plugin", "needs_owner", "error"]
    unavailable = hass.states.get(UNAVAILABLE)
    assert unavailable.state == "off"
    assert unavailable.attributes["device_class"] == "problem"
    assert hass.states.get(SUSPENDED_SINCE).state == "unknown"


async def test_unavailable_and_suspended(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    loaded_entry.runtime_data.status.async_set_updated_data(SUSPENDED)
    await hass.async_block_till_done()

    charger = hass.states.get(CHARGER)
    assert charger.state == "needs_owner"
    assert charger.attributes["reason"] == "The charger plugin asks for its owner."
    assert hass.states.get(UNAVAILABLE).state == "on"
    assert hass.states.get(SUSPENDED_SINCE).state == "2026-11-13T08:40:00+00:00"
    # A suspended mode is a control state of its own, not an invalid one.
    assert hass.states.get(CONTROL_STATE).state == "suspended"


async def test_absent_on_1_3_0(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    await _setup(hass, config_entry, aioclient_mock, health=HEALTH_1_3_0, status=STATUS_1_3_0)

    registry = er.async_get(hass)
    for entity in ENTITIES:
        assert hass.states.get(entity) is None
        assert registry.async_get(entity) is None
    # The rest of 1.3 is there.
    assert hass.states.get("number.home_roof_min_solar_surplus").state == "1400.0"


async def test_present_on_a_dev_build_that_has_them(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """A build from main reports the line's x.y.0-dev: the fields decide, not the version."""
    await _setup(hass, config_entry, aioclient_mock, health={**HEALTH, "version": "1.3.0-dev"})

    assert hass.states.get(CHARGER).state == "available"


async def test_upgrade_and_reload_adds_them(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    await _setup(hass, config_entry, aioclient_mock, health=HEALTH_1_3_0, status=STATUS_1_3_0)
    assert hass.states.get(CHARGER) is None

    aioclient_mock.clear_requests()
    mock_api(aioclient_mock)
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(CHARGER).state == "available"
