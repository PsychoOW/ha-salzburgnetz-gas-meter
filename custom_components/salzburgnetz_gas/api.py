"""Client for the gas data of the Salzburg Netz service portal API.

Every call is a POST with the API key as bearer token and the customer number (GPNR)
in the body. ``readings`` (meter readings in m³) and ``consumption`` (billed energy in
kWh per billing period) answer for the customer number as a whole: they list the rows
of every metering point of it, ended contracts at an earlier address included, so the
rows are picked by metering point here. A gas metering point is refused as ``ZP`` by
the API (HTTP 400), which is why none is ever sent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import aiohttp

from .const import LOGGER

BASE_URL = "https://api.salzburgnetz.at/api/v1"
READINGS_URL = f"{BASE_URL}/readings"
CONSUMPTION_URL = f"{BASE_URL}/consumption"

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)

# A metering point is "AT" plus 31 digits; electricity ones start with this.
ELECTRICITY_PREFIX = "AT004000"
_METERING_POINT = re.compile(r"^AT\d{31}$")

# The unit of a meter reading after _fold: "M3", "m³" or nothing.
_VOLUME_UNITS = {"", "m", "m3"}


class ApiError(Exception):
    """Base class of everything that can go wrong with the API."""


class InvalidAuth(ApiError):
    """The API key was rejected (HTTP 401)."""


class CannotConnect(ApiError):
    """The API did not answer, answered unusably, or refused (too many requests)."""


class Refused(ApiError):
    """The API refused the request, usually because of the customer number."""


@dataclass(frozen=True, slots=True)
class Reading:
    """A meter reading."""

    day: date
    cubic_meters: float
    meter_number: str


@dataclass(frozen=True, slots=True)
class Bill:
    """The energy billed for one billing period, both days included."""

    start: date
    end: date
    kwh: float


@dataclass(frozen=True, slots=True)
class GasData:
    """What one poll knows about one gas metering point."""

    readings: tuple[Reading, ...]  # oldest first, never empty
    bills: tuple[Bill, ...]  # oldest first, may be empty

    @property
    def latest(self) -> Reading:
        """Return the newest meter reading."""
        return self.readings[-1]

    @property
    def consumption_since_previous(self) -> float | None:
        """Return the m³ between the two newest readings, if they are of one meter."""
        if len(self.readings) < 2:
            return None
        previous, latest = self.readings[-2:]
        if (
            previous.meter_number != latest.meter_number
            or latest.cubic_meters < previous.cubic_meters
        ):
            return None
        return round(latest.cubic_meters - previous.cubic_meters, 3)

    @property
    def latest_bill(self) -> Bill | None:
        """Return the newest bill."""
        return self.bills[-1] if self.bills else None


# ------------------------------------------------------------------ parsing


def _fold(value: Any) -> str:
    """Fold a field name or a unit so that spellings can be compared.

    "Zählpunkt", "zaehlpunkt" and "ZAEHLPUNKT" are the same name; so are "m³" and "m".
    """
    text = str(value or "").strip().lower()
    for umlaut, digraph in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(umlaut, digraph)
    return re.sub(r"[^a-z0-9]", "", text)


def _text(value: Any) -> str:
    """Return a scalar as text, and nothing for anything else."""
    if value is None or isinstance(value, (bool, dict, list, tuple)):
        return ""
    return str(value).strip()


def _field(row: dict[str, Any], *names: str) -> str:
    """Return the first filled field of a row that is one of ``names``, as text."""
    folded = {_fold(key): value for key, value in row.items()}
    for name in names:
        if text := _text(folded.get(_fold(name))):
            return text
    return ""


def _number(text: str) -> float | None:
    """Return a number written with the API's decimal comma (or a decimal point)."""
    text = text.replace(" ", "").replace("\u00a0", "")
    if not text:
        return None
    if "," in text:
        if text.rfind(".") > text.rfind(","):
            text = text.replace(",", "")  # 1,234.5
        else:
            text = text.replace(".", "").replace(",", ".")  # 1.234,5
    try:
        return float(text)
    except ValueError:
        return None


def _day(text: str) -> date | None:
    """Return a date written "DD.MM.YYYY" or in ISO form ("2026-10-01", "20261001")."""
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def _rows(payload: Any, depth: int = 0) -> list[dict[str, Any]]:
    """Return the first list of records in an answer, however it is wrapped."""
    if depth > 4:
        return []
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for value in payload.values():
            if isinstance(value, (list, dict)) and (rows := _rows(value, depth + 1)):
                return rows
    return []


def _metering_point(row: dict[str, Any]) -> str:
    """Return the metering point of a row."""
    return _field(row, "Zählpunkt", "Zaehlpunktnummer", "ZP").upper()


def _parse_reading(row: dict[str, Any]) -> Reading | None:
    """Return the meter reading of a row, or None when the row has no usable one."""
    day = _day(_field(row, "Ablesedatum"))
    value = _number(_field(row, "Zählerstand"))
    unit = _fold(_field(row, "Maßeinheit", "Einheit"))
    if day is None or value is None or unit not in _VOLUME_UNITS:
        return None
    return Reading(day, value, _field(row, "Gerätenummer"))


def gas_metering_points(rows: list[dict[str, Any]]) -> dict[str, date]:
    """Return the gas metering points of meter reading rows with their newest reading.

    A gas metering point is not an electricity one and has a meter reading in m³,
    whatever its number starts with. The newest comes first: the current contract has
    the newest reading, the metering point of an ended contract an old one.
    """
    newest: dict[str, date] = {}
    for row in rows:
        point = _metering_point(row)
        if not _METERING_POINT.match(point) or point.startswith(ELECTRICITY_PREFIX):
            continue
        reading = _parse_reading(row)
        if reading is not None and (point not in newest or reading.day > newest[point]):
            newest[point] = reading.day
    return dict(sorted(newest.items(), key=lambda item: item[1], reverse=True))


def parse_readings(
    rows: list[dict[str, Any]], metering_point: str
) -> tuple[Reading, ...]:
    """Return the meter readings of one metering point, oldest first.

    A reading that is listed twice counts once. On the day a meter is replaced, the new
    meter's lower value comes last.
    """
    readings: set[Reading] = set()
    for row in rows:
        if _metering_point(row) != metering_point:
            continue
        if (reading := _parse_reading(row)) is None:
            LOGGER.debug("Skipping an unusable meter reading row")
            continue
        readings.add(reading)
    return tuple(
        sorted(readings, key=lambda reading: (reading.day, -reading.cubic_meters))
    )


def parse_bills(rows: list[dict[str, Any]], metering_point: str) -> tuple[Bill, ...]:
    """Return the billed energy of one metering point per period, oldest first.

    Other kinds of data, other units, a period that is listed twice and a negative
    amount (a credit, no consumption) are left out.
    """
    periods: dict[tuple[date, date], float] = {}
    for row in rows:
        if _metering_point(row) != metering_point:
            continue
        kind = _fold(_field(row, "Art_der_Energiedaten"))
        if kind and not kind.startswith("gesamtverbrauch"):
            continue
        start = _day(_field(row, "Datum_von"))
        end = _day(_field(row, "Datum_bis"))
        value = _number(_field(row, "Wert"))
        if (
            start is None
            or end is None
            or end < start
            or value is None
            or value < 0
            or _fold(_field(row, "Einheit")) != "kwh"
        ):
            continue
        periods[(start, end)] = value
    return tuple(
        Bill(start, end, kwh)
        for (start, end), kwh in sorted(periods.items(), key=lambda item: item[0][::-1])
    )


# --------------------------------------------------------------------- client


class SalzburgNetzGasApi:
    """The two categories of the API that hold gas data."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str, gpnr: str) -> None:
        """Initialize the client; the session is Home Assistant's."""
        self._session = session
        self._gpnr = gpnr
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": "HomeAssistant-SalzburgNetzGas",
        }

    async def async_readings(self) -> list[dict[str, Any]]:
        """Return the meter reading rows of the whole customer number."""
        return await self._post(READINGS_URL)

    async def async_consumption(self) -> list[dict[str, Any]]:
        """Return the billing period rows of the whole customer number."""
        return await self._post(CONSUMPTION_URL)

    async def _post(self, url: str) -> list[dict[str, Any]]:
        """POST to a category and return the rows of the answer."""
        try:
            async with self._session.post(
                url,
                json={"GPNR": self._gpnr, "FORMAT": "json"},
                headers=self._headers,
                timeout=REQUEST_TIMEOUT,
            ) as response:
                status = response.status
                try:
                    payload = await response.json(content_type=None)
                except ValueError:
                    payload = None
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(f"{url} did not answer: {err}") from err

        if status in (200, 201):
            if payload is None:
                raise CannotConnect(f"{url} answered with something that is not JSON")
            return _rows(payload)

        # An error is a JSON object with the reason in "detail".
        detail = ""
        if isinstance(payload, dict):
            detail = _text(
                payload.get("detail")
                or payload.get("details")
                or payload.get("message")
            )
        text = f"{url} answered HTTP {status}" + (f": {detail}" if detail else "")

        if status == 401:
            raise InvalidAuth(text)
        if status in (400, 403, 404, 422):
            raise Refused(text)
        # 429 is "too many requests today"; anything else is the API's own trouble.
        raise CannotConnect(text)
