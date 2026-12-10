"""The price limit and the grid prices (Gleanvolt 1.5 and later, gleanvolt #538): created when /status carries
``priceLimit``, in place of the low-tariff-only switches; older installations keep those."""

from __future__ import annotations

from homeassistant.components.number import DOMAIN as NUMBER, SERVICE_SET_VALUE
from homeassistant.components.select import DOMAIN as SELECT, SERVICE_SELECT_OPTION
from homeassistant.components.switch import DOMAIN as SWITCH, SERVICE_TURN_ON
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.gleanvolt.diagnostics import async_get_config_entry_diagnostics

from .conftest import BASE, HEALTH_1_5, PRICE_LIMIT, STATUS_1_5, action, mock_api

FAST = "switch.home_roof_fast_price_limit"
SOLAR_GRID = "switch.home_roof_solargrid_price_limit"
FAST_MAX = "number.home_roof_fast_max_price"
SOLAR_GRID_MAX = "number.home_roof_solargrid_max_price"
TARGET = "switch.home_roof_target_price_limit"
TARGET_MAX = "number.home_roof_target_max_price"
OLD = (
    "switch.home_roof_fast_low_tariff_only",
    "switch.home_roof_solargrid_low_tariff_only",
    "switch.home_roof_target_low_tariff_only",
)


@pytest.fixture
async def entry_1_5(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> MockConfigEntry:
    mock_api(aioclient_mock, health=HEALTH_1_5, status=STATUS_1_5)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


def _sent(aioclient_mock: AiohttpClientMocker, method: str, path: str) -> list:
    return [
        call[2]
        for call in aioclient_mock.mock_calls
        if call[0] == method and str(call[1]).startswith(f"{BASE}{path}")
    ]


async def test_limits_read_from_the_controller(
    hass: HomeAssistant, entry_1_5: MockConfigEntry
) -> None:
    assert hass.states.get(FAST).state == "off"
    assert hass.states.get(SOLAR_GRID).state == "on"
    assert hass.states.get(FAST_MAX).state == "3.0"
    limit = hass.states.get(SOLAR_GRID_MAX)
    assert limit.state == "2.5"
    assert limit.attributes["unit_of_measurement"] == "CZK/kWh"
    assert limit.attributes["min"] == -100
    assert limit.attributes["max"] == 100
    assert limit.attributes["step"] == 0.01
    registry = er.async_get(hass)
    for entity in OLD:
        assert registry.async_get(entity) is None


async def test_switch_keeps_the_max(
    hass: HomeAssistant, entry_1_5: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.put(
        f"{BASE}/charging/price-limit",
        json={**PRICE_LIMIT, "fastNoBattery": {"enabled": True, "maxPricePerKwh": 3.0}},
    )
    await hass.services.async_call(SWITCH, SERVICE_TURN_ON, {ATTR_ENTITY_ID: FAST}, blocking=True)
    assert _sent(aioclient_mock, "PUT", "/charging/price-limit") == [
        {"fastNoBattery": {"enabled": True, "maxPricePerKwh": 3.0}}
    ]
    assert hass.states.get(FAST).state == "on"


async def test_number_keeps_the_switch(
    hass: HomeAssistant, entry_1_5: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.put(
        f"{BASE}/charging/price-limit",
        json={**PRICE_LIMIT, "solarGrid": {"enabled": True, "maxPricePerKwh": -0.5}},
    )
    await hass.services.async_call(
        NUMBER, SERVICE_SET_VALUE, {ATTR_ENTITY_ID: SOLAR_GRID_MAX, "value": -0.5}, blocking=True
    )
    assert _sent(aioclient_mock, "PUT", "/charging/price-limit") == [
        {"solarGrid": {"enabled": True, "maxPricePerKwh": -0.5}}
    ]
    assert hass.states.get(SOLAR_GRID_MAX).state == "-0.5"


async def test_targeted_sends_the_held_limit(
    hass: HomeAssistant, entry_1_5: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(f"{BASE}/charging/start", json=action(status=STATUS_1_5))
    assert hass.states.get(TARGET_MAX).attributes["unit_of_measurement"] == "CZK/kWh"
    await hass.services.async_call(
        NUMBER, SERVICE_SET_VALUE, {ATTR_ENTITY_ID: TARGET_MAX, "value": 3.25}, blocking=True
    )
    await hass.services.async_call(SWITCH, SERVICE_TURN_ON, {ATTR_ENTITY_ID: TARGET}, blocking=True)
    await hass.services.async_call(
        SELECT,
        SERVICE_SELECT_OPTION,
        {ATTR_ENTITY_ID: "select.home_roof_charge_mode", "option": "targeted"},
        blocking=True,
    )
    [body] = _sent(aioclient_mock, "POST", "/charging/start")
    assert body["target"]["editable"] == {"priceLimit": {"enabled": True, "maxPricePerKwh": 3.25}}


async def test_grid_prices_now(hass: HomeAssistant, entry_1_5: MockConfigEntry) -> None:
    """What a kWh costs and earns now, from the resolved timeline: distribution included."""
    price = hass.states.get("sensor.home_roof_grid_price")
    assert price.state == "4.25"
    assert price.attributes["unit_of_measurement"] == "CZK/kWh"
    export = hass.states.get("sensor.home_roof_export_price")
    assert export.state == "1.75"
    assert export.attributes["unit_of_measurement"] == "CZK/kWh"


async def test_older_controller_keeps_low_tariff_only(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    registry = er.async_get(hass)
    for entity in (FAST, SOLAR_GRID, FAST_MAX, SOLAR_GRID_MAX, TARGET, TARGET_MAX):
        assert registry.async_get(entity) is None
    assert registry.async_get("sensor.home_roof_export_price") is None
    for entity in OLD:
        assert hass.states.get(entity) is not None
    assert _sent(aioclient_mock, "GET", "/charging/price-limit") == []
    assert _sent(aioclient_mock, "GET", "/grid-prices") == []


async def test_diagnostics_carry_the_limits(
    hass: HomeAssistant, entry_1_5: MockConfigEntry
) -> None:
    result = await async_get_config_entry_diagnostics(hass, entry_1_5)
    assert result["price_limit"] == PRICE_LIMIT
    assert result["grid_prices"]["now"]["importFinalPerKwh"] == 4.25


async def test_held_limit_survives_a_restart(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_restore_cache_with_extra_data(
        hass,
        [
            (State(TARGET, "on"), {}),
            (
                State(TARGET_MAX, "1.5"),
                {
                    "native_value": 1.5,
                    "native_unit_of_measurement": "CZK/kWh",
                    "native_min_value": -100,
                    "native_max_value": 100,
                    "native_step": 0.01,
                },
            ),
        ],
    )
    mock_api(aioclient_mock, health=HEALTH_1_5, status=STATUS_1_5)
    aioclient_mock.post(f"{BASE}/charging/start", json=action(status=STATUS_1_5))
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(TARGET_MAX).state == "1.5"
    await hass.services.async_call(
        SELECT,
        SERVICE_SELECT_OPTION,
        {ATTR_ENTITY_ID: "select.home_roof_charge_mode", "option": "targeted"},
        blocking=True,
    )
    [body] = _sent(aioclient_mock, "POST", "/charging/start")
    assert body["target"]["editable"] == {"priceLimit": {"enabled": True, "maxPricePerKwh": 1.5}}
