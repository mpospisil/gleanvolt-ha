"""The three runtime settings (Gleanvolt 1.3 and later): gated by version, read from /status, written
one field at a time with PUT /charging/settings."""

from __future__ import annotations

from homeassistant.components.number import DOMAIN as NUMBER, SERVICE_SET_VALUE
from homeassistant.components.select import DOMAIN as SELECT, SERVICE_SELECT_OPTION
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import BASE, HEALTH_1_2, STATUS, STATUS_1_2, action, mock_api

MIN_SOC = "number.home_roof_minimum_battery_soc"
MARGIN = "number.home_roof_soc_resume_margin"
SURPLUS = "number.home_roof_min_solar_surplus"
SETTINGS = (MIN_SOC, MARGIN, SURPLUS)


def _sent(aioclient_mock: AiohttpClientMocker) -> list:
    url = f"{BASE}/charging/settings"
    return [
        call[2] for call in aioclient_mock.mock_calls if call[0] == "PUT" and str(call[1]) == url
    ]


async def _set(hass: HomeAssistant, entity: str, value: float) -> None:
    await hass.services.async_call(
        NUMBER, SERVICE_SET_VALUE, {ATTR_ENTITY_ID: entity, "value": value}, blocking=True
    )


async def test_created_on_1_3_with_the_status_values(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    assert hass.states.get(MIN_SOC).state == "20.0"
    assert hass.states.get(MARGIN).state == "5.0"
    surplus = hass.states.get(SURPLUS)
    assert surplus.state == "1400.0"
    assert surplus.attributes["min"] == 0
    assert surplus.attributes["max"] == 20000
    assert surplus.attributes["step"] == 100
    assert surplus.attributes["unit_of_measurement"] == "W"
    assert hass.states.get(MIN_SOC).attributes["step"] == 5
    assert hass.states.get(MARGIN).attributes["max"] == 50


async def test_absent_on_1_2(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_api(aioclient_mock, health=HEALTH_1_2, status=STATUS_1_2)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    registry = er.async_get(hass)
    for entity in SETTINGS:
        assert hass.states.get(entity) is None
        assert registry.async_get(entity) is None
    # The rest works as before.
    assert hass.states.get("number.home_roof_target_energy") is not None
    assert hass.states.get("sensor.home_roof_battery_soc").state == "64.0"


async def test_upgrade_and_reload_adds_them(
    hass: HomeAssistant, config_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_api(aioclient_mock, health=HEALTH_1_2, status=STATUS_1_2)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SURPLUS) is None

    aioclient_mock.clear_requests()
    mock_api(aioclient_mock)
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SURPLUS).state == "1400.0"


async def test_sends_only_its_own_field(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.put(
        f"{BASE}/charging/settings",
        json={**STATUS["settings"], "minSolarSurplusWatts": 2500.0},
    )
    await _set(hass, SURPLUS, 2500)

    assert _sent(aioclient_mock) == [{"minSolarSurplusWatts": 2500}]
    # The answer is shown at once, without waiting for the next poll.
    assert hass.states.get(SURPLUS).state == "2500.0"
    assert hass.states.get(MIN_SOC).state == "20.0"


async def test_refusal_lists_the_problems(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    problem = "minBatterySocPercent: 105 is outside 0-100%."
    aioclient_mock.put(
        f"{BASE}/charging/settings",
        status=400,
        json={
            "title": "Settings not changed",
            "status": 400,
            "detail": problem,
            "problems": [
                {"field": "minBatterySocPercent", "message": "105 is outside 0-100%."},
            ],
        },
    )
    with pytest.raises(HomeAssistantError) as raised:
        await _set(hass, MIN_SOC, 25)
    assert raised.value.translation_key == "refused"
    assert raised.value.translation_placeholders == {"message": problem}
    assert hass.states.get(MIN_SOC).state == "20.0"


async def test_an_action_keeps_the_settings(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """The status an action answers with has settings: null. The values stay as last read."""
    aioclient_mock.post(
        f"{BASE}/charging/start",
        json=action(status={**STATUS, "mode": "solarGrid", "settings": None}),
    )
    await hass.services.async_call(
        SELECT,
        SERVICE_SELECT_OPTION,
        {ATTR_ENTITY_ID: "select.home_roof_charge_mode", "option": "solar_grid"},
        blocking=True,
    )
    assert hass.states.get("sensor.home_roof_charge_mode").state == "solar_grid"
    assert hass.states.get(SURPLUS).state == "1400.0"
