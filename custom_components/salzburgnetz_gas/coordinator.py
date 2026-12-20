"""Reads the gas data and keeps the Energy dashboard statistic up to date."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ApiError,
    GasData,
    InvalidAuth,
    SalzburgNetzGasApi,
    parse_bills,
    parse_readings,
)
from .const import CONF_METERING_POINT, DOMAIN, LOGGER, UPDATE_INTERVAL
from .statistics import async_import_bills, statistic_name

type SalzburgNetzGasConfigEntry = ConfigEntry[SalzburgNetzGasCoordinator]


class SalzburgNetzGasCoordinator(DataUpdateCoordinator[GasData]):
    """Polls the two API categories of one gas metering point."""

    config_entry: SalzburgNetzGasConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SalzburgNetzGasConfigEntry,
        api: SalzburgNetzGasApi,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.api = api
        self.metering_point: str = entry.data[CONF_METERING_POINT]

    async def _async_update_data(self) -> GasData:
        """Read the meter readings and the bills.

        The meter readings are what the sensor needs: without them the poll fails. The
        bills are a bonus. A failed poll after a good one keeps the last data, because
        the numbers change once a year and the sensor should not be unavailable until
        the next try.
        """
        previous = self.data
        try:
            readings = parse_readings(
                await self.api.async_readings(), self.metering_point
            )
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ApiError as err:
            if previous is not None:
                LOGGER.warning(
                    "Could not read the meter readings, keeping the last: %s", err
                )
                return previous
            raise UpdateFailed(str(err)) from err
        if not readings:
            if previous is not None:
                return previous
            raise UpdateFailed(
                f"The customer number has no meter reading of {self.metering_point}"
            )

        try:
            bills = parse_bills(await self.api.async_consumption(), self.metering_point)
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ApiError as err:
            LOGGER.warning("Could not read the billed energy: %s", err)
            bills = previous.bills if previous is not None else ()

        if bills:
            await async_import_bills(
                self.hass,
                self.metering_point,
                statistic_name(self.metering_point),
                bills,
            )
        return GasData(readings, bills)
