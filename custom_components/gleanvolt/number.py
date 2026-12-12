"""Numbers: amounts held for the next fast or targeted start, restored across a restart, and, on
Gleanvolt 1.3 and later, the three runtime settings that act on the controller at once; on 1.5 and
later the price limit, one value for every mode (gleanvolt #558)."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    DOMAIN as NUMBER_DOMAIN,
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
    RestoreNumber,
)
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import number
from .const import DOMAIN
from .data import GleanvoltConfigEntry, GleanvoltRuntime
from .entity import GleanvoltCoordinatorEntity, GleanvoltEntity, raise_for_controller, resolve

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class HeldNumberDescription(NumberEntityDescription):
    draft: str


def _kwh(key: str, draft: str) -> HeldNumberDescription:
    return HeldNumberDescription(
        key=key,
        draft=draft,
        device_class=NumberDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        native_min_value=0.5,
        native_max_value=200,
        native_step=0.5,
        mode=NumberMode.BOX,
    )


def _soc(key: str, draft: str) -> HeldNumberDescription:
    return HeldNumberDescription(
        key=key,
        draft=draft,
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=1,
        native_max_value=100,
        native_step=1,
        mode=NumberMode.SLIDER,
    )


NUMBERS: tuple[HeldNumberDescription, ...] = (
    _kwh("fast_energy", "fast_energy_kwh"),
    _soc("fast_target_soc", "fast_target_soc"),
    _kwh("target_energy", "target_energy_kwh"),
    _soc("target_soc", "target_soc"),
    _soc("target_rest_soc", "rest_soc"),
)


@dataclass(frozen=True, kw_only=True)
class SettingNumberDescription(NumberEntityDescription):
    field: str


# The bounds, steps and units of the API (RuntimeSettingLimits) and of Gleanvolt's MQTT numbers.
SETTINGS: tuple[SettingNumberDescription, ...] = (
    SettingNumberDescription(
        key="min_battery_soc",
        field="minBatterySocPercent",
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=0,
        native_max_value=100,
        native_step=5,
        mode=NumberMode.SLIDER,
    ),
    SettingNumberDescription(
        key="soc_resume_margin",
        field="socResumeMarginPercent",
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=0,
        native_max_value=50,
        native_step=1,
        mode=NumberMode.SLIDER,
    ),
    SettingNumberDescription(
        key="min_solar_surplus",
        field="minSolarSurplusWatts",
        device_class=NumberDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        native_min_value=0,
        native_max_value=20000,
        native_step=100,
        mode=NumberMode.BOX,
    ),
)


# The price limit: one value for every mode since gleanvolt #558, in the site currency, the API's range, with a
# step fine enough for a low tariff price such as 3.574.
PRICE_LIMIT = NumberEntityDescription(
    key="price_limit_max",
    native_min_value=-100,
    native_max_value=100,
    native_step=0.001,
    mode=NumberMode.BOX,
)
# The per-mode max prices before gleanvolt #558: removed from the registry when the integration loads.
REMOVED_PRICE_LIMITS = (
    "fast_price_limit_max",
    "solar_grid_price_limit_max",
    "target_price_limit_max",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GleanvoltConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    entities: list[NumberEntity] = [HeldNumber(runtime, description) for description in NUMBERS]
    if runtime.has_settings:
        entities.extend(SettingNumber(runtime, description) for description in SETTINGS)
    if runtime.has_price_limit:
        entities.append(PriceLimitNumber(runtime, PRICE_LIMIT))
    registry = er.async_get(hass)
    for key in REMOVED_PRICE_LIMITS:
        if entity_id := registry.async_get_entity_id(
            NUMBER_DOMAIN, DOMAIN, f"{runtime.system_id}_{key}"
        ):
            registry.async_remove(entity_id)
    async_add_entities(entities)


def _currency_per_kwh(runtime: GleanvoltRuntime) -> str | None:
    data = runtime.slow.data
    currency = resolve(data.price_limit, "currency") if data else None
    return f"{currency}/kWh" if currency else None


class HeldNumber(GleanvoltEntity, RestoreNumber):
    entity_description: HeldNumberDescription

    def __init__(self, runtime: GleanvoltRuntime, description: HeldNumberDescription) -> None:
        super().__init__(runtime, description.key)
        self.entity_description = description

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            setattr(self.runtime.drafts, self.entity_description.draft, last.native_value)

    @property
    def native_value(self) -> float | None:
        return getattr(self.runtime.drafts, self.entity_description.draft)

    async def async_set_native_value(self, value: float) -> None:
        setattr(self.runtime.drafts, self.entity_description.draft, value)
        self.async_write_ha_state()


class SettingNumber(GleanvoltCoordinatorEntity, NumberEntity):
    """One of the runtime settings: read from ``/status``, written with ``PUT /charging/settings``.

    Only its own field is sent, so the other two stay as they are, whoever last changed them.
    """

    entity_description: SettingNumberDescription

    def __init__(self, runtime: GleanvoltRuntime, description: SettingNumberDescription) -> None:
        super().__init__(runtime, description.key, runtime.status)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        return number(resolve(self.coordinator.data, f"settings.{self.entity_description.field}"))

    @raise_for_controller
    async def async_set_native_value(self, value: float) -> None:
        result = await self.runtime.client.set_charging_settings(
            {self.entity_description.field: value}
        )
        self.runtime.apply_settings(result)


class PriceLimitNumber(GleanvoltCoordinatorEntity, NumberEntity):
    """The price limit, one value for every mode: read from and written to ``/charging/price-limit``."""

    entity_description: NumberEntityDescription

    def __init__(self, runtime: GleanvoltRuntime, description: NumberEntityDescription) -> None:
        super().__init__(runtime, description.key, runtime.slow)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        return number(resolve(data.price_limit, "maxPricePerKwh")) if data else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        return _currency_per_kwh(self.runtime)

    @raise_for_controller
    async def async_set_native_value(self, value: float) -> None:
        await self.runtime.set_price_limit_value(value)
