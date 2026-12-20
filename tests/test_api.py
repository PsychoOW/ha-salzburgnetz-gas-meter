"""Tests of the parsing and of the client."""

import re
from datetime import date

import aiohttp
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.salzburgnetz_gas import api
from custom_components.salzburgnetz_gas.api import (
    CannotConnect,
    GasData,
    InvalidAuth,
    Reading,
    Refused,
    SalzburgNetzGasApi,
    gas_metering_points,
    parse_bills,
    parse_readings,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .data import CONSUMPTION, GAS, GPNR, OLD, OTHER, POWER, READINGS, bill, row


def test_the_invented_metering_points_have_the_real_shape() -> None:
    """33 characters: "AT" plus 31 digits."""
    for point in (GAS, OLD, OTHER, POWER):
        assert re.fullmatch(r"AT\d{31}", point)


def test_only_gas_metering_points_are_found_newest_first() -> None:
    """Electricity is left out; the current contract comes before an ended one."""
    rows = READINGS["Vertraege"]
    assert gas_metering_points(rows) == {GAS: date(2026, 10, 1), OLD: date(2022, 9, 22)}
    assert list(gas_metering_points(rows)) == [GAS, OLD]
    assert gas_metering_points([]) == {}


def test_a_metering_point_without_a_usable_m3_reading_is_not_gas() -> None:
    """Heat or electricity in kWh, or a reading without date or value: no offer."""
    unusable = [
        row(OTHER, "01.10.2026", "5", unit="kWh"),
        row(OTHER, "?", "1"),
        row(OTHER, "01.10.2026", ""),
    ]
    assert gas_metering_points(unusable) == {}
    assert gas_metering_points([*unusable, READINGS["Vertraege"][0]]) == {
        GAS: date(2026, 10, 1)
    }


def test_the_readings_of_one_metering_point() -> None:
    """Dates and numbers are read in every spelling of the API; others are left out."""
    readings = parse_readings(READINGS["Vertraege"], GAS)
    assert [(r.day, r.cubic_meters) for r in readings] == [
        (date(2024, 10, 1), 1000.0),
        (date(2025, 10, 1), 1500.25),
        (date(2026, 10, 1), 2100.75),
    ]
    assert parse_readings(READINGS["Vertraege"], OLD)[0].cubic_meters == 900.0
    assert parse_readings([], GAS) == ()


def test_unusable_reading_rows_are_skipped() -> None:
    """A reading in kWh, without a date or without a value is not a meter reading."""
    rows = [
        row(GAS, "01.10.2026", "5", unit="kWh"),
        row(GAS, "", "5"),
        row(GAS, "01.10.2026", ""),
        row(GAS, "01.10.2026", "abc"),
        row(GAS, "02.10.2026", "7", unit=""),
    ]
    assert [r.cubic_meters for r in parse_readings(rows, GAS)] == [7.0]


def test_a_reading_that_is_listed_twice_counts_once() -> None:
    """The same reading twice must not look like a year without consumption."""
    rows = [
        row(GAS, "01.10.2025", "1500,25"),
        row(GAS, "01.10.2026", "2100,75"),
        row(GAS, "01.10.2026", "2100,75"),
    ]
    readings = parse_readings(rows, GAS)
    assert [(r.day, r.cubic_meters) for r in readings] == [
        (date(2025, 10, 1), 1500.25),
        (date(2026, 10, 1), 2100.75),
    ]
    assert GasData(readings, ()).consumption_since_previous == 600.5

    # Two different readings on one day (a replaced meter) are both kept.
    replaced = [*rows, row(GAS, "01.10.2026", "3,0", meter="2")]
    assert len(parse_readings(replaced, GAS)) == 3


def test_the_field_names_may_be_spelled_without_umlauts() -> None:
    """ "Zählpunkt" and "Zaehlpunkt" are the same field."""
    plain = {
        "Zaehlpunkt": GAS,
        "Ablesedatum": "2026-10-01",
        "Zaehlerstand": "1.234,5",
        "Masseinheit": "m3",
        "Geraetenummer": "77",
    }
    assert parse_readings([plain], GAS) == (Reading(date(2026, 10, 1), 1234.5, "77"),)


def _data(*readings: Reading) -> GasData:
    return GasData(readings, ())


def test_the_consumption_since_the_previous_reading() -> None:
    """It needs two readings of one meter, the newer not lower."""
    first, second = (
        Reading(date(2025, 10, 1), 1500.25, "1"),
        Reading(date(2026, 10, 1), 2100.75, "1"),
    )
    assert _data(first, second).consumption_since_previous == 600.5
    assert _data(first).consumption_since_previous is None
    # A replaced meter starts again with another number; a lower value is no
    # consumption.
    assert (
        _data(first, Reading(date(2026, 10, 1), 3.0, "2")).consumption_since_previous
        is None
    )
    assert (
        _data(second, Reading(date(2026, 10, 2), 5.0, "1")).consumption_since_previous
        is None
    )


def test_the_bills_of_one_metering_point() -> None:
    """Each period once, oldest first; other points and other data are left out."""
    bills = parse_bills(CONSUMPTION["Zaehlpunkte"], GAS)
    assert [(b.start, b.end, b.kwh) for b in bills] == [
        (date(2023, 10, 1), date(2024, 10, 1), 4000.0),
        (date(2024, 10, 2), date(2025, 10, 1), 5300.0),
        (date(2025, 10, 2), date(2026, 10, 1), 6400.0),
    ]
    assert [b.kwh for b in parse_bills(CONSUMPTION["Zaehlpunkte"], OLD)] == [557.0]


def test_unusable_bill_rows_are_skipped() -> None:
    """Another unit, a period ending before it starts and a missing value: no bill."""
    wrong_unit = {**bill(GAS, "01.01.2026", "31.12.2026", "1"), "Einheit": "m³"}
    backwards = bill(GAS, "31.12.2026", "01.01.2026", "1")
    empty = {**bill(GAS, "01.01.2026", "31.12.2026", "1"), "Wert": ""}
    assert parse_bills([wrong_unit, backwards, empty], GAS) == ()


def test_a_negative_amount_is_no_consumption() -> None:
    """A credit must not turn a period negative, whatever the order of the rows."""
    billed = bill(GAS, "02.10.2025", "01.10.2026", "6400")
    credit = bill(GAS, "02.10.2025", "01.10.2026", "-6400")
    for rows in ([billed, credit], [credit, billed]):
        assert [b.kwh for b in parse_bills(rows, GAS)] == [6400.0]
    assert parse_bills([credit], GAS) == ()
    # A period without any consumption is still a bill.
    zero = bill(GAS, "02.10.2025", "01.10.2026", "0")
    assert [b.kwh for b in parse_bills([zero], GAS)] == [0.0]


def test_the_latest_bill() -> None:
    """The last one of the list."""
    data = GasData(
        (Reading(date(2026, 10, 1), 1.0, ""),),
        parse_bills(CONSUMPTION["Zaehlpunkte"], GAS),
    )
    assert data.latest_bill.kwh == 6400.0
    assert GasData((Reading(date(2026, 10, 1), 1.0, ""),), ()).latest_bill is None


# ----------------------------------------------------------------- the client


async def test_the_client_sends_the_key_and_the_customer_number_only(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """No ZP is sent: the API refuses a gas metering point as ZP."""
    aioclient_mock.post(api.READINGS_URL, json=READINGS)
    aioclient_mock.post(api.CONSUMPTION_URL, json=CONSUMPTION)
    client = SalzburgNetzGasApi(async_get_clientsession(hass), "secret-key", GPNR)

    assert len(await client.async_readings()) == 5
    assert len(await client.async_consumption()) == 6

    [(method, url, body, headers), second] = aioclient_mock.mock_calls
    assert (method, str(url)) == ("POST", api.READINGS_URL)
    assert body == {"GPNR": GPNR, "FORMAT": "json"}
    assert headers["Authorization"] == "Bearer secret-key"
    assert str(second[1]) == api.CONSUMPTION_URL


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, InvalidAuth),
        (400, Refused),
        (403, Refused),
        (404, Refused),
        (422, Refused),
        (429, CannotConnect),
        (500, CannotConnect),
        (503, CannotConnect),
    ],
)
async def test_the_client_tells_the_errors_apart(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: int, error: type
) -> None:
    """A rejected key, a refused customer number and API trouble differ."""
    aioclient_mock.post(api.READINGS_URL, status=status, json={"detail": "Der Grund"})
    client = SalzburgNetzGasApi(async_get_clientsession(hass), "key", GPNR)
    with pytest.raises(error, match="Der Grund"):
        await client.async_readings()


@pytest.mark.parametrize("exc", [aiohttp.ClientConnectionError, TimeoutError])
async def test_the_client_reports_a_connection_that_fails(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, exc: type
) -> None:
    """No answer is a connection error."""
    aioclient_mock.post(api.READINGS_URL, exc=exc)
    client = SalzburgNetzGasApi(async_get_clientsession(hass), "key", GPNR)
    with pytest.raises(CannotConnect):
        await client.async_readings()


async def test_the_client_does_not_take_an_answer_that_is_not_json(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A page of the portal instead of data is an error, not an empty list."""
    aioclient_mock.post(api.READINGS_URL, text="<html>Wartung</html>")
    client = SalzburgNetzGasApi(async_get_clientsession(hass), "key", GPNR)
    with pytest.raises(CannotConnect):
        await client.async_readings()


@pytest.mark.parametrize(
    "payload",
    [
        [{"Zählpunkt": GAS}],
        {"Vertraege": [{"Zählpunkt": GAS}]},
        {"a": {"b": [{"Zählpunkt": GAS}]}},
    ],
)
async def test_the_rows_are_found_in_every_wrapping(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, payload
) -> None:
    """A bare list, the key of the live answer and a deeper nesting all work."""
    aioclient_mock.post(api.READINGS_URL, json=payload)
    client = SalzburgNetzGasApi(async_get_clientsession(hass), "key", GPNR)
    assert await client.async_readings() == [{"Zählpunkt": GAS}]
