"""Tests of the config flow."""

from unittest.mock import patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.salzburgnetz_gas import api
from custom_components.salzburgnetz_gas.const import (
    CONF_API_KEY,
    CONF_GPNR,
    CONF_METERING_POINT,
    DOMAIN,
)
from homeassistant.components.recorder import Recorder
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .data import CONSUMPTION, GAS, GPNR, OLD, READINGS

USER_INPUT = {CONF_API_KEY: " key ", CONF_GPNR: f" {GPNR} "}


def _answer(
    aioclient_mock: AiohttpClientMocker, readings=READINGS, consumption=CONSUMPTION
) -> None:
    """Let the API answer both categories."""
    aioclient_mock.post(api.READINGS_URL, json=readings)
    aioclient_mock.post(api.CONSUMPTION_URL, json=consumption)


async def _start(hass: HomeAssistant, user_input: dict = USER_INPUT):
    """Open the form and submit it."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_a_single_gas_metering_point_is_set_up_at_once(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Of the metering points in the answer only GAS is gas and current: no question."""
    _answer(
        aioclient_mock,
        {"Vertraege": [r for r in READINGS["Vertraege"] if OLD not in r["Zählpunkt"]]},
    )
    result = await _start(hass)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Salzburg Netz Gas 0000004"
    # Spaces around what was typed are dropped.
    assert result["data"] == {
        CONF_API_KEY: "key",
        CONF_GPNR: GPNR,
        CONF_METERING_POINT: GAS,
    }
    entry = result["result"]
    assert entry.unique_id == GAS
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_several_gas_metering_points_are_a_choice(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The customer number lists an ended contract too; the newest comes first."""
    _answer(aioclient_mock)
    result = await _start(hass)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "metering_point"
    schema = result["data_schema"].schema
    [field] = schema
    assert field.default() == GAS
    labels = {
        option["value"]: option["label"] for option in schema[field].config["options"]
    }
    assert labels == {GAS: f"{GAS} (01.10.2026)", OLD: f"{OLD} (22.09.2022)"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_METERING_POINT: OLD}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_METERING_POINT] == OLD
    assert result["result"].unique_id == OLD


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ({"status": 401, "json": {"detail": "abgelaufen"}}, "invalid_auth"),
        (
            {"status": 400, "json": {"detail": "GPNR unbekannt"}},
            "customer_number_refused",
        ),
        ({"status": 503}, "cannot_connect"),
        ({"exc": aiohttp.ClientConnectionError}, "cannot_connect"),
    ],
)
async def test_an_error_is_shown_and_the_user_can_try_again(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    answer: dict,
    error: str,
) -> None:
    """The form comes back with the error, and the next try can succeed."""
    aioclient_mock.post(api.READINGS_URL, **answer)
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    _answer(
        aioclient_mock,
        {"Vertraege": [r for r in READINGS["Vertraege"] if OLD not in r["Zählpunkt"]]},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_a_customer_number_without_gas_is_refused(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Only electricity in the answer, or nothing at all."""
    aioclient_mock.post(
        api.READINGS_URL, json={"Vertraege": [READINGS["Vertraege"][-1]]}
    )
    result = await _start(hass)
    assert result["errors"] == {"base": "no_gas_metering_point"}

    aioclient_mock.clear_requests()
    aioclient_mock.post(api.READINGS_URL, json={"Vertraege": []})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["errors"] == {"base": "no_gas_metering_point"}


async def test_an_unexpected_error_is_shown(
    recorder_mock: Recorder, hass: HomeAssistant
) -> None:
    """Anything else is "unknown", and the log has the traceback."""
    with patch.object(
        api.SalzburgNetzGasApi, "async_readings", side_effect=RuntimeError("boom")
    ):
        result = await _start(hass)
    assert result["errors"] == {"base": "unknown"}


async def test_a_metering_point_is_set_up_once(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The same metering point again aborts the flow."""
    MockConfigEntry(domain=DOMAIN, unique_id=GAS, data={}).add_to_hass(hass)
    _answer(aioclient_mock, {"Vertraege": [READINGS["Vertraege"][0]]})
    result = await _start(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_a_rejected_key_asks_for_a_new_one(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The entry stays and the user enters a new key, which is used from then on."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=GAS,
        title="Salzburg Netz Gas 0000004",
        data={CONF_API_KEY: "old", CONF_GPNR: GPNR, CONF_METERING_POINT: GAS},
    )
    entry.add_to_hass(hass)
    aioclient_mock.post(api.READINGS_URL, status=401, json={"detail": "abgelaufen"})
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR

    [flow] = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flow["context"]["source"] == "reauth"
    assert flow["step_id"] == "reauth_confirm"

    # A key that is rejected again keeps the form open.
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_API_KEY: "wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    _answer(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_API_KEY: " new "}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data[CONF_API_KEY] == "new"
    assert entry.state is ConfigEntryState.LOADED
    assert aioclient_mock.mock_calls[-1][3]["Authorization"] == "Bearer new"
