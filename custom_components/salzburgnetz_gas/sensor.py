"""The meter reading sensor of a gas metering point."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, short_id
from .coordinator import SalzburgNetzGasConfigEntry, SalzburgNetzGasCoordinator
from .statistics import statistic_id


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SalzburgNetzGasConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor."""
    async_add_entities([MeterReadingSensor(entry.runtime_data)])


class MeterReadingSensor(CoordinatorEntity[SalzburgNetzGasCoordinator], SensorEntity):
    """The newest meter reading in m³, with the newest bill as attributes.

    It has no state class on purpose: the reading changes once a year, and a state
    class would put the whole year's consumption into the hour of that change. The
    Energy dashboard takes the energy statistic instead (statistics.py), and the
    ``energy_statistic_id`` attribute names it.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "meter_reading"
    _attr_device_class = SensorDeviceClass.GAS
    _attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS

    def __init__(self, coordinator: SalzburgNetzGasCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        point = coordinator.metering_point
        self._attr_unique_id = f"{point}_meter_reading"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, point)},
            name=f"Salzburg Netz Gas {short_id(point)}",
            manufacturer=MANUFACTURER,
            model="Gas meter (meter readings)",
        )

    @property
    def native_value(self) -> float:
        """Return the newest meter reading."""
        return self.coordinator.data.latest.cubic_meters

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the date of the reading, the newest bill and the statistic to use."""
        data = self.coordinator.data
        attributes: dict[str, Any] = {
            "reading_date": data.latest.day.isoformat(),
            "meter_number": data.latest.meter_number,
            "energy_statistic_id": statistic_id(self.coordinator.metering_point),
        }
        since_previous = data.consumption_since_previous
        if since_previous is not None:
            attributes["consumption_since_previous_m3"] = since_previous
        if (bill := data.latest_bill) is not None:
            days = (bill.end - bill.start).days + 1
            attributes["billed_energy_kwh"] = bill.kwh
            attributes["billed_from"] = bill.start.isoformat()
            attributes["billed_until"] = bill.end.isoformat()
            attributes["billed_kwh_per_day"] = round(bill.kwh / days, 2)
            # Only when bill and readings cover the same consumption.
            if since_previous and data.latest.day == bill.end:
                attributes["kwh_per_m3"] = round(bill.kwh / since_previous, 3)
        return attributes
