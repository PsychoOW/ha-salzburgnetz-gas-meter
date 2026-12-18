"""The billed gas energy as long-term statistic for the Energy dashboard.

The grid operator bills a gas meter about once a year. Each billing period becomes one
value of the statistic ``salzburgnetz_gas:<metering point>_energy`` (kWh), booked at
noon of the period's last day with the running total as ``sum``. The dashboard shows a
year from the difference of the sums, so a year with one bill shows that bill.

The statistic is rewritten from the stored values and the bills of the poll together,
so the totals stay right when the API stops listing an old period, and a corrected
bill replaces its old value.
"""
from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    statistics_during_period,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_conversion import EnergyConverter

from .api import Bill
from .const import DOMAIN, short_id

# The days of the grid operator are Austrian days.
VIENNA = ZoneInfo("Europe/Vienna")


def statistic_id(metering_point: str) -> str:
    """Return the ID of the energy statistic of a metering point."""
    return f"{DOMAIN}:{metering_point.lower()}_energy"


def statistic_name(metering_point: str) -> str:
    """Return the name the Energy dashboard shows for the statistic."""
    return f"Salzburg Netz Gas Consumption {short_id(metering_point)}"


async def async_import_bills(
    hass: HomeAssistant, metering_point: str, name: str, bills: tuple[Bill, ...]
) -> None:
    """Write the billed energy of the given periods, with those already stored."""
    stat_id = statistic_id(metering_point)
    stored = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        datetime.fromtimestamp(0, UTC),
        None,
        {stat_id},
        "hour",
        None,
        {"sum"},
    )

    # Start of the value -> kWh of the period: the difference of the stored totals.
    energy: dict[int, float] = {}
    before = 0.0
    for row in sorted(stored.get(stat_id) or [], key=lambda row: row["start"]):
        if row.get("sum") is None:
            continue
        energy[int(row["start"])] = round(float(row["sum"]) - before, 3)
        before = float(row["sum"])

    # The bills of the poll replace what is stored for their period. Two periods that
    # end on the same day take the next hour.
    taken: dict[date, int] = {}
    for bill in bills:
        hour = 12 + taken.get(bill.end, 0)
        taken[bill.end] = taken.get(bill.end, 0) + 1
        start = datetime(bill.end.year, bill.end.month, bill.end.day, hour, tzinfo=VIENNA)
        energy[int(start.timestamp())] = bill.kwh
    if not energy:
        return

    total = 0.0
    rows: list[StatisticData] = []
    for start_ts in sorted(energy):
        total = round(total + energy[start_ts], 3)
        rows.append(
            StatisticData(
                start=datetime.fromtimestamp(start_ts, UTC), state=total, sum=total
            )
        )
    async_add_external_statistics(
        hass,
        StatisticMetaData(
            mean_type=StatisticMeanType.NONE,
            has_sum=True,
            name=name,
            source=DOMAIN,
            statistic_id=stat_id,
            unit_class=EnergyConverter.UNIT_CLASS,
            unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        ),
        rows,
    )
