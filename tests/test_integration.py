"""Tests of the entry: the sensor, the statistic and what happens when the API fails."""

from datetime import UTC, datetime

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.salzburgnetz_gas import api
from custom_components.salzburgnetz_gas.api import parse_bills
from custom_components.salzburgnetz_gas.const import (
    CONF_API_KEY,
    CONF_GPNR,
    CONF_METERING_POINT,
    DOMAIN,
    UPDATE_INTERVAL,
)
from custom_components.salzburgnetz_gas.statistics import async_import_bills
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .data import CONSUMPTION, GAS, GPNR, OLD, READINGS, STATISTIC, bill, row

THREE_BILLS = [(4000.0, 4000.0), (9300.0, 9300.0), (15700.0, 15700.0)]


def _answer(
    aioclient_mock: AiohttpClientMocker, readings=READINGS, consumption=CONSUMPTION
) -> None:
    """Let the API answer both categories; a status instead of a body is an error."""
    for url, answer in (
        (api.READINGS_URL, readings),
        (api.CONSUMPTION_URL, consumption),
    ):
        if isinstance(answer, int):
            aioclient_mock.post(url, status=answer)
        else:
            aioclient_mock.post(url, json=answer)


async def _setup(hass: HomeAssistant, point: str = GAS) -> MockConfigEntry:
    """Add the entry of a metering point and set it up."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=point,
        title="Salzburg Netz Gas",
        data={CONF_API_KEY: "key", CONF_GPNR: GPNR, CONF_METERING_POINT: point},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


def _state(hass: HomeAssistant, point: str = GAS):
    """Return the state of the meter reading sensor of a metering point."""
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{point}_meter_reading"
    )
    assert entity_id, "the sensor was not created"
    return hass.states.get(entity_id)


async def _stored(hass: HomeAssistant, recorder: Recorder) -> list[tuple[float, float]]:
    """Return (state, sum) of every stored row of the energy statistic."""
    await async_wait_recording_done(hass)
    found = await recorder.async_add_executor_job(
        statistics_during_period,
        hass,
        datetime(2000, 1, 1, tzinfo=UTC),
        None,
        {STATISTIC},
        "hour",
        None,
        {"state", "sum"},
    )
    return [(row["state"], row["sum"]) for row in found.get(STATISTIC, [])]


async def test_the_sensor_shows_the_newest_meter_reading(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Reading in m³ with the newest bill; ended contract and electricity stay out."""
    _answer(aioclient_mock)
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED

    state = _state(hass)
    assert state.state == "2100.75"
    assert state.attributes["unit_of_measurement"] == "m³"
    assert state.attributes["device_class"] == "gas"
    # The Energy dashboard takes the statistic, so the sensor compiles none of its own.
    assert "state_class" not in state.attributes
    assert state.attributes["reading_date"] == "2026-10-01"
    assert state.attributes["meter_number"] == "1234"
    assert state.attributes["consumption_since_previous_m3"] == 600.5
    assert state.attributes["billed_energy_kwh"] == 6400.0
    assert state.attributes["billed_from"] == "2025-10-02"
    assert state.attributes["billed_until"] == "2026-10-01"
    assert state.attributes["billed_kwh_per_day"] == round(6400 / 365, 2)
    assert state.attributes["kwh_per_m3"] == round(6400 / 600.5, 3)
    assert state.attributes["energy_statistic_id"] == STATISTIC

    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, GAS), entry.entry_id
    )
    assert device.manufacturer == "Salzburg Netz GmbH"
    assert device.name == "Salzburg Netz Gas 0000004"


async def test_the_conversion_factor_needs_a_bill_for_the_same_period(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A reading from after the end of the newest bill covers more than that bill."""
    readings = {"Vertraege": [*READINGS["Vertraege"], row(GAS, "05.10.2026", "2110")]}
    _answer(aioclient_mock, readings=readings)
    await _setup(hass)
    attributes = _state(hass).attributes
    assert attributes["billed_energy_kwh"] == 6400.0
    assert "kwh_per_m3" not in attributes


async def test_a_poll_asks_for_each_category_once_and_never_for_a_metering_point(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Twice a day, two requests, each with the customer number only."""
    _answer(aioclient_mock)
    entry = await _setup(hass)
    assert entry.runtime_data.update_interval == UPDATE_INTERVAL
    assert [(str(url), body) for _, url, body, _ in aioclient_mock.mock_calls] == [
        (api.READINGS_URL, {"GPNR": GPNR, "FORMAT": "json"}),
        (api.CONSUMPTION_URL, {"GPNR": GPNR, "FORMAT": "json"}),
    ]


async def test_the_billed_energy_is_imported_at_the_end_of_each_period(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The first poll starts the import by itself, and a second one changes nothing."""
    _answer(aioclient_mock)
    entry = await _setup(hass)
    assert await _stored(hass, recorder_mock) == THREE_BILLS

    await entry.runtime_data.async_refresh()
    assert await _stored(hass, recorder_mock) == THREE_BILLS


async def test_stored_and_new_periods_are_merged(
    recorder_mock: Recorder, hass: HomeAssistant
) -> None:
    """An old period the API no longer lists stays, a corrected one is replaced."""
    first, second, third = (
        bill(GAS, "01.10.2023", "01.10.2024", "4000"),
        bill(GAS, "02.10.2024", "01.10.2025", "5300"),
        bill(GAS, "02.10.2025", "01.10.2026", "6400"),
    )

    async def poll(*rows: dict) -> None:
        await async_import_bills(
            hass, GAS, "Salzburg Netz Gas Consumption", parse_bills(list(rows), GAS)
        )

    await poll(first, second, third)
    assert await _stored(hass, recorder_mock) == THREE_BILLS

    await poll(second, bill(GAS, "02.10.2026", "01.10.2027", "7000"), third)
    assert await _stored(hass, recorder_mock) == [*THREE_BILLS, (22700.0, 22700.0)]

    # The second period was billed again with another value.
    await poll(bill(GAS, "02.10.2024", "01.10.2025", "5400"))
    assert await _stored(hass, recorder_mock) == [
        (4000.0, 4000.0),
        (9400.0, 9400.0),
        (15800.0, 15800.0),
        (22800.0, 22800.0),
    ]


async def _import(hass: HomeAssistant, *rows: dict) -> None:
    """Import the bills of these API rows, as a poll does."""
    await async_import_bills(
        hass, GAS, "Salzburg Netz Gas Consumption", parse_bills(list(rows), GAS)
    )


async def test_a_period_billed_again_with_another_last_day_counts_once(
    recorder_mock: Recorder, hass: HomeAssistant
) -> None:
    """The old value is set to zero: only the new one counts, the total stays right."""
    first, second, third = (
        bill(GAS, "01.10.2023", "01.10.2024", "4000"),
        bill(GAS, "02.10.2024", "01.10.2025", "5300"),
        bill(GAS, "02.10.2025", "01.10.2026", "6400"),
    )
    await _import(hass, first, second, third)
    assert await _stored(hass, recorder_mock) == THREE_BILLS

    # The last period is billed again: it ends a day earlier and has another value.
    await _import(hass, first, second, bill(GAS, "02.10.2025", "30.09.2026", "6500"))
    assert await _stored(hass, recorder_mock) == [
        (4000.0, 4000.0),
        (9300.0, 9300.0),
        (15800.0, 15800.0),  # the new value, booked a day earlier
        (15800.0, 15800.0),  # the old one, now zero
    ]

    # Listed again later, nothing changes.
    await _import(hass, first, second, bill(GAS, "02.10.2025", "30.09.2026", "6500"))
    assert len(await _stored(hass, recorder_mock)) == 4
    assert (await _stored(hass, recorder_mock))[-1] == (15800.0, 15800.0)


async def test_a_period_that_only_touches_a_stored_one_does_not_replace_it(
    recorder_mock: Recorder, hass: HomeAssistant
) -> None:
    """Sharing the day one ends and the next starts is no overlap."""
    await _import(
        hass,
        bill(GAS, "01.10.2023", "01.10.2024", "4000"),
        bill(GAS, "02.10.2024", "01.10.2025", "5300"),
    )
    assert await _stored(hass, recorder_mock) == [(4000.0, 4000.0), (9300.0, 9300.0)]

    # Not listed again here: the stored period stays, though the new one starts on
    # its last day.
    await _import(hass, bill(GAS, "01.10.2025", "30.09.2026", "6400"))
    assert await _stored(hass, recorder_mock) == [
        (4000.0, 4000.0),
        (9300.0, 9300.0),
        (15700.0, 15700.0),
    ]


async def test_two_periods_ending_on_one_day_are_both_counted(
    recorder_mock: Recorder, hass: HomeAssistant
) -> None:
    """A meter replaced on the day of the bill has two periods ending that day."""
    rows = [
        bill(GAS, "01.01.2026", "01.10.2026", "100"),
        bill(GAS, "01.06.2026", "01.10.2026", "50"),
    ]
    await async_import_bills(
        hass, GAS, "Salzburg Netz Gas Consumption", parse_bills(rows, GAS)
    )
    assert await _stored(hass, recorder_mock) == [(100.0, 100.0), (150.0, 150.0)]


async def test_a_failed_poll_keeps_the_last_data(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog,
) -> None:
    """The reading changes once a year: the sensor stays available till the next try."""
    _answer(aioclient_mock)
    entry = await _setup(hass)

    aioclient_mock.clear_requests()
    _answer(aioclient_mock, readings=503)
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.last_update_success
    assert _state(hass).state == "2100.75"
    assert "keeping the last" in caplog.text

    # An answer without the metering point is kept the same way.
    aioclient_mock.clear_requests()
    _answer(aioclient_mock, readings={"Vertraege": []})
    await entry.runtime_data.async_refresh()
    assert _state(hass).state == "2100.75"


async def test_the_meter_reading_stays_when_the_bills_cannot_be_read(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog,
) -> None:
    """A refused ``consumption`` leaves a sensor without bill attributes for now."""
    _answer(aioclient_mock, consumption=429)
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert _state(hass).state == "2100.75"
    assert "billed_energy_kwh" not in _state(hass).attributes
    assert "Could not read the billed energy" in caplog.text
    assert await _stored(hass, recorder_mock) == []

    aioclient_mock.clear_requests()
    _answer(aioclient_mock)
    await entry.runtime_data.async_refresh()
    assert _state(hass).attributes["billed_energy_kwh"] == 6400.0
    assert await _stored(hass, recorder_mock) == THREE_BILLS

    # And a refusal later keeps the bills of the last poll.
    aioclient_mock.clear_requests()
    _answer(aioclient_mock, consumption=429)
    await entry.runtime_data.async_refresh()
    assert _state(hass).attributes["billed_energy_kwh"] == 6400.0


@pytest.mark.parametrize(
    "readings",
    [
        503,
        {"Vertraege": [r for r in READINGS["Vertraege"] if GAS not in r["Zählpunkt"]]},
    ],
    ids=["api down", "no reading of the metering point"],
)
async def test_the_setup_is_tried_again_when_there_is_no_reading(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    readings,
) -> None:
    """Without a first reading there is nothing to show, so Home Assistant retries."""
    _answer(aioclient_mock, readings=readings)
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_metering_point_of_an_ended_contract_can_be_read_too(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Whatever the user picked is read, with its own bills."""
    _answer(aioclient_mock)
    entry = await _setup(hass, OLD)
    assert entry.state is ConfigEntryState.LOADED
    assert _state(hass, OLD).state == "900.0"
    assert _state(hass, OLD).attributes["billed_energy_kwh"] == 557.0


async def test_the_entry_unloads(
    recorder_mock: Recorder, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Unloading removes the sensor's state."""
    _answer(aioclient_mock)
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert _state(hass).state == "unavailable"
