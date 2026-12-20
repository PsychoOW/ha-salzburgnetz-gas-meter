"""Config flow: API key and customer number, then the gas metering point."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    CannotConnect,
    InvalidAuth,
    Refused,
    SalzburgNetzGasApi,
    gas_metering_points,
)
from .const import (
    CONF_API_KEY,
    CONF_GPNR,
    CONF_METERING_POINT,
    DOMAIN,
    LOGGER,
    short_id,
)

_KEY_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class SalzburgNetzGasConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up one gas metering point."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._api_key = ""
        self._gpnr = ""
        self._found: dict[str, date] = {}

    async def _async_check(
        self, api_key: str, gpnr: str
    ) -> tuple[dict[str, date], str | None]:
        """Read the meter readings; return the gas metering points, or an error key."""
        api = SalzburgNetzGasApi(async_get_clientsession(self.hass), api_key, gpnr)
        try:
            rows = await api.async_readings()
        except InvalidAuth:
            return {}, "invalid_auth"
        except Refused as err:
            LOGGER.warning("Salzburg Netz refused the customer number: %s", err)
            return {}, "customer_number_refused"
        except CannotConnect as err:
            LOGGER.warning("Could not reach Salzburg Netz: %s", err)
            return {}, "cannot_connect"
        except Exception:  # noqa: BLE001
            LOGGER.exception("Unexpected error while checking the API key")
            return {}, "unknown"
        return gas_metering_points(rows), None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the API key and the customer number and check them."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            gpnr = user_input[CONF_GPNR].strip()
            found, error = await self._async_check(api_key, gpnr)
            if error is None and not found:
                error = "no_gas_metering_point"
            if error is None:
                self._api_key, self._gpnr, self._found = api_key, gpnr, found
                if len(found) == 1:
                    return await self._async_create(next(iter(found)))
                return await self.async_step_metering_point()
            errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(
                    {
                        probatio.Required(CONF_API_KEY): _KEY_FIELD,
                        probatio.Required(CONF_GPNR): str,
                    }
                ),
                user_input,
            ),
            errors=errors,
        )

    async def async_step_metering_point(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick one of several gas metering points."""
        if user_input is not None:
            return await self._async_create(user_input[CONF_METERING_POINT])

        options = [
            SelectOptionDict(
                value=point,
                label=f"{point} ({day.strftime('%d.%m.%Y')})",
            )
            for point, day in self._found.items()
        ]
        return self.async_show_form(
            step_id="metering_point",
            data_schema=probatio.Schema(
                {
                    probatio.Required(
                        CONF_METERING_POINT, default=options[0]["value"]
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=options, mode=SelectSelectorMode.LIST
                        )
                    )
                }
            ),
        )

    async def _async_create(self, metering_point: str) -> ConfigFlowResult:
        """Create the entry of a metering point."""
        await self.async_set_unique_id(metering_point)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"Salzburg Netz Gas {short_id(metering_point)}",
            data={
                CONF_API_KEY: self._api_key,
                CONF_GPNR: self._gpnr,
                CONF_METERING_POINT: metering_point,
            },
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start asking for a new API key after the old one was rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            _, error = await self._async_check(api_key, entry.data[CONF_GPNR])
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: api_key}
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema({probatio.Required(CONF_API_KEY): _KEY_FIELD}),
            errors=errors,
        )
