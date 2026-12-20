"""Salzburg Netz Gas: the meter reading and billed energy of a gas meter."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SalzburgNetzGasApi
from .const import CONF_API_KEY, CONF_GPNR
from .coordinator import SalzburgNetzGasConfigEntry, SalzburgNetzGasCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(
    hass: HomeAssistant, entry: SalzburgNetzGasConfigEntry
) -> bool:
    """Set up a gas metering point from a config entry."""
    api = SalzburgNetzGasApi(
        async_get_clientsession(hass), entry.data[CONF_API_KEY], entry.data[CONF_GPNR]
    )
    coordinator = SalzburgNetzGasCoordinator(hass, entry, api)
    # A rejected key starts the re-authentication; any other failure is retried later.
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: SalzburgNetzGasConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
