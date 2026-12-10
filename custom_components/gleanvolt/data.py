"""What a loaded config entry carries."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry

from .api import number, parse_version
from .const import SETTINGS_VERSION
from .payload import Drafts

if TYPE_CHECKING:
    from .api import GleanvoltClient
    from .coordinator import GleanvoltSlowCoordinator, GleanvoltStatusCoordinator


@dataclass
class GleanvoltRuntime:
    client: GleanvoltClient
    status: GleanvoltStatusCoordinator
    slow: GleanvoltSlowCoordinator
    system_id: str
    system_name: str
    version: str
    drafts: Drafts = field(default_factory=Drafts)
    has_price_limit: bool = False
    """Gleanvolt 1.5 and later (gleanvolt #538): ``/status`` carries ``priceLimit``. The price limits, their
    numbers and the export price are created in place of the low-tariff-only switches, and the grid price
    is the resolved import price, distribution included. Read at setup, so upgrading and reloading
    switches them over."""

    @property
    def has_settings(self) -> bool:
        """Gleanvolt 1.3 and later: the three runtime settings can be read and changed.

        Decided by the version read at setup, so upgrading Gleanvolt and reloading adds the entities.
        """
        version = parse_version(self.version)
        return version is not None and version >= SETTINGS_VERSION

    @property
    def has_charger_availability(self) -> bool:
        """Gleanvolt 1.3.1 and later: ``/status`` says whether the charger can be controlled (#441).

        Decided by the field itself rather than the version, because a build from main reports the
        line's ``x.y.0-dev`` until its next release. Read when the platforms are set up, from the
        first poll, so upgrading Gleanvolt and reloading adds the entities.
        """
        return "chargerState" in (self.status.data or {})

    async def set_price_limit(
        self, field: str, *, enabled: bool | None = None, max_price_per_kwh: float | None = None
    ) -> None:
        """One mode's price limit (``fastNoBattery`` or ``solarGrid``), the half not given kept as it is."""
        current = (self.slow.data.price_limit if self.slow.data else {}).get(field) or {}
        result = await self.client.set_price_limit(
            field,
            bool(current.get("enabled")) if enabled is None else enabled,
            number(current.get("maxPricePerKwh"))
            if max_price_per_kwh is None
            else max_price_per_kwh,
        )
        self.slow.replace(price_limit=result)

    def apply_action(self, result: dict[str, Any]) -> None:
        """Every action answers with the controller's state afterwards: show it now."""
        status = result.get("status")
        if isinstance(status, dict):
            # An action's status carries no settings (null): keep the ones the last poll read.
            if status.get("settings") is None and self.status.data:
                status = {**status, "settings": self.status.data.get("settings")}
            self.status.async_set_updated_data(status)

    def apply_settings(self, settings: dict[str, Any]) -> None:
        """``PUT /charging/settings`` answers with all three as they are now: show them at once."""
        self.status.async_set_updated_data({**(self.status.data or {}), "settings": settings})


type GleanvoltConfigEntry = ConfigEntry[GleanvoltRuntime]
