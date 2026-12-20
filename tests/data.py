"""Invented API answers: no real customer number, metering point or value."""

from custom_components.salzburgnetz_gas.api import ELECTRICITY_PREFIX

GPNR = "10000000"
GAS = "AT9000000000000000000000000000004"
OLD = "AT9000000000000000000000000000009"  # a metering point of an ended contract
OTHER = "AT9000000000000000000000000000007"  # one that is no gas metering point
POWER = ELECTRICITY_PREFIX + "1".rjust(25, "0")
STATISTIC = f"salzburgnetz_gas:{GAS.lower()}_energy"


def row(
    point: str, day: str, value: str, meter: str = "1234", unit: str = "M3"
) -> dict:
    """Return a row of a ``readings`` answer."""
    return {
        "Sparte": "Gas",
        "Vertrag": "1",
        "Anlage": "0030000001",
        "Zählpunkt": point,
        "Gerätenummer": meter,
        "Geräteart": "Zähler",
        "OBIS-Kennziffer": "",
        "Ablesedatum": day,
        "Zählerstand": value,
        "Maßeinheit": unit,
        "Ableseart": "Ablesung durch Netzbetreiber",
        "Ablesegrund": "Turnusablesung",
    }


def bill(
    point: str, start: str, end: str, kwh: str, kind: str = "Gesamtverbrauch Gas"
) -> dict:
    """Return a row of a ``consumption`` answer."""
    return {
        "Zählpunkt": point,
        "Datum_von": start,
        "Datum_bis": end,
        "Art_der_Energiedaten": kind,
        "Wert": f"{kwh},0000000",
        "Einheit": "kWh",
    }


READINGS = {
    "Vertraege": [
        row(GAS, "01.10.2026", "02100,750"),
        row(GAS, "01.10.2024", "01000,000"),
        row(GAS, "20251001", "1500.250", unit="m³"),
        row(OLD, "22.09.2022", "900"),
        row(POWER, "01.10.2026", "100", unit="kWh"),
    ]
}
CONSUMPTION = {
    "PartnerNr": GPNR,
    "Zaehlpunkte": [
        bill(GAS, "02.10.2025", "01.10.2026", "6400"),
        bill(GAS, "02.10.2024", "01.10.2025", "5300"),
        bill(GAS, "01.10.2023", "01.10.2024", "4000"),
        bill(GAS, "02.10.2024", "01.10.2025", "5300"),  # listed twice
        bill(OLD, "01.06.2021", "21.09.2021", "557"),
        bill(GAS, "01.10.2022", "30.09.2023", "99", kind="Etwas anderes"),
    ],
}
