"""Constants of the Salzburg Netz Gas integration."""

from __future__ import annotations

import logging
from datetime import timedelta

DOMAIN = "salzburgnetz_gas"
LOGGER = logging.getLogger(__package__)

CONF_API_KEY = "api_key"
CONF_GPNR = "gpnr"
CONF_METERING_POINT = "metering_point"

MANUFACTURER = "Salzburg Netz GmbH"

# The meter is read by the grid operator about once a year, so twice a day is plenty. It
# costs two requests a day per category; the API refuses too many requests a day.
UPDATE_INTERVAL = timedelta(hours=12)


def short_id(metering_point: str) -> str:
    """Return the last digits of a metering point, enough to tell two of them apart."""
    return metering_point[-7:]
