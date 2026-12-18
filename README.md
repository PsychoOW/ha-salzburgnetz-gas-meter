# Salzburg Netz Gas Meter

**Gas meter reading and billed energy of Salzburg Netz for the Home Assistant Energy dashboard.**  
**Gaszähler-Stand und abgerechnete Energie von Salzburg Netz für das Home-Assistant-Energie-Dashboard.**

[English](#english) · [Deutsch](#deutsch)

---

## English

Unofficial Home Assistant integration for **gas meters of Salzburg Netz** (Austria). It reads
the meter reading and the billed consumption through the programming interface (API) of the
Salzburg Netz service portal. It is not affiliated with Salzburg Netz GmbH and has not been
checked by them.

### Why a separate integration?

A gas meter has no 15-minute values. The grid operator reads it about once a year and bills
afterwards. The load profile calls of the API refuse a gas metering point (it starts with
`AT9…`; electricity starts with `AT004000`). This integration asks the two categories that do
know gas instead:

| Category | Content |
|---|---|
| `readings` | meter readings in m³ with the date of the reading |
| `consumption` | billed energy in kWh per billing period |

### Installation

**HACS / Marketplace:** search for **Salzburg Netz Gas Meter**, install it and restart Home
Assistant. Until it is listed there: *HACS → Custom repositories*, add
`https://github.com/PsychoOW/ha-salzburgnetz-gas-meter` as an *Integration*.

**Manually:** copy `custom_components/salzburgnetz_gas` to
`/config/custom_components/salzburgnetz_gas` and restart Home Assistant.

It needs Home Assistant 2026.10 or newer and nothing else: no extra packages and no other
integration.

### Setup

1. In the Salzburg Netz service portal, open **Mein Benutzerkonto → API Schlüssel** and create
   a key.
2. In Home Assistant open *Settings → Devices & services → Add integration*, choose
   **Salzburg Netz Gas Meter** and enter the key and the customer number (GPNR, eight digits).
3. If the customer number has several gas metering points, for instance one of an ended
   contract at an earlier address, pick one. The date next to each is that of its newest
   reading: take the one with the newest date. For a second metering point, add the
   integration again.

If the key expires, Home Assistant asks for a new one ("Reauthenticate").

### What you get

**Sensor "Meter reading"** (m³): the newest reading. It has no state class because the value
changes only once a year; the Energy dashboard uses the statistic below. Attributes:

| Attribute | Meaning |
|---|---|
| `reading_date`, `meter_number` | date of the reading, meter number |
| `consumption_since_previous_m3` | m³ since the reading before (same meter only) |
| `billed_energy_kwh`, `billed_from`, `billed_until` | the newest bill |
| `billed_kwh_per_day` | average per day of that bill |
| `kwh_per_m3` | conversion in kWh per m³, when reading and bill cover the same period |
| `energy_statistic_id` | the statistic for the Energy dashboard |

**Statistic `salzburgnetz_gas:<metering point>_energy`** (kWh): the billed energy of each
billing period, booked on the last day of the period at 12:00 (Vienna time). The first start
loads every period the API knows.

### Energy dashboard

*Settings → Dashboards → Energy → Add gas source* and choose the statistic
**Salzburg Netz Gas Consumption …**.

- The **year view** shows the bill of the year. The day and month views show a whole period
  on the day it ends, because there is only one number per period.
- Home Assistant calculates **no costs** for this statistic.

### Limits

- Gas only. Electricity is not read.
- There are no daily or hourly values, only what the grid operator reads and bills.
- The integration asks twice a day for each category; the API refuses too many requests a
  day. If it does, the last data stays and the next try follows later.

### Troubleshooting

Messages are in the log under `custom_components.salzburgnetz_gas`. For more detail:

```yaml
logger:
  logs:
    custom_components.salzburgnetz_gas: debug
```

Never post your API key, customer number or metering point number in issues.

### Tests

```
pip install -r requirements_test.txt
pytest
```

---

## Deutsch

Inoffizielle Home-Assistant-Integration für **Gaszähler bei Salzburg Netz**. Sie liest den
Zählerstand und den abgerechneten Verbrauch über die Programmierschnittstelle (API) des
Serviceportals von Salzburg Netz. Sie hat nichts mit der Salzburg Netz GmbH zu tun und ist von
dort nicht geprüft.

### Warum eine eigene Integration?

Ein Gaszähler hat keine Viertelstundenwerte. Der Netzbetreiber liest ihn etwa einmal im Jahr
ab (Turnusablesung) und rechnet danach ab. Die Lastprofil-Abfragen der API lehnen einen
Gas-Zählpunkt ab (er beginnt mit `AT9…`, Strom beginnt mit `AT004000`). Diese Integration
fragt stattdessen die beiden Kategorien ab, die Gas kennen:

| Kategorie | Inhalt |
|---|---|
| `readings` | Zählerstände in m³ mit Ablesedatum |
| `consumption` | abgerechnete Energie in kWh je Abrechnungszeitraum |

### Installation

**HACS / Marketplace:** nach **Salzburg Netz Gas Meter** suchen, installieren und Home Assistant neu
starten. Solange sie dort nicht gelistet ist: *HACS → Benutzerdefinierte Repositories*,
`https://github.com/PsychoOW/ha-salzburgnetz-gas-meter` als *Integration* hinzufügen.

**Von Hand:** den Ordner `custom_components/salzburgnetz_gas` nach
`/config/custom_components/salzburgnetz_gas` kopieren und Home Assistant neu starten.

Erforderlich ist Home Assistant 2026.10 oder neuer, sonst nichts: keine zusätzlichen Pakete
und keine andere Integration.

### Einrichtung

1. Im Serviceportal von Salzburg Netz unter **Mein Benutzerkonto → API Schlüssel** einen
   Schlüssel erstellen.
2. In Home Assistant unter *Einstellungen → Geräte & Dienste → Integration hinzufügen*
   **Salzburg Netz Gas Meter** wählen und den Schlüssel sowie die Kundennummer (GPNR, achtstellig)
   eingeben.
3. Hat die Kundennummer mehrere Gas-Zählpunkte, etwa einen von einem beendeten Vertrag an einer
   früheren Adresse, wählst du einen aus. Neben jedem steht das Datum der letzten Ablesung:
   Nimm den mit dem neuesten Datum. Für einen zweiten Zählpunkt richtest du die Integration
   noch einmal ein.

Läuft der Schlüssel ab, meldet Home Assistant „Neu authentifizieren“ und fragt nach einem
neuen.

### Was du bekommst

**Sensor „Zählerstand“** (m³): die neueste Ablesung. Er hat keine Zustandsklasse, weil sich der
Wert nur einmal im Jahr ändert; für das Energie-Dashboard dient die Statistik unten. Attribute:

| Attribut | Bedeutung |
|---|---|
| `reading_date`, `meter_number` | Datum der Ablesung, Gerätenummer |
| `consumption_since_previous_m3` | m³ seit der Ablesung davor (nur bei demselben Zähler) |
| `billed_energy_kwh`, `billed_from`, `billed_until` | die neueste Abrechnung |
| `billed_kwh_per_day` | Durchschnitt dieser Abrechnung je Tag |
| `kwh_per_m3` | Umrechnung kWh je m³, wenn Ablesung und Abrechnung denselben Zeitraum abdecken |
| `energy_statistic_id` | die Statistik für das Energie-Dashboard |

**Statistik `salzburgnetz_gas:<zählpunkt>_energy`** (kWh): die abgerechnete Energie jedes
Abrechnungszeitraums, gebucht am letzten Tag des Zeitraums um 12:00 Uhr (Wiener Zeit). Beim
ersten Start werden alle Zeiträume geladen, die die API kennt.

### Energie-Dashboard

*Einstellungen → Dashboards → Energie → Gasverbrauch hinzufügen* und die Statistik
**Salzburg Netz Gas Consumption …** wählen.

- Die **Jahresansicht** zeigt die Abrechnung des Jahres. Tages- und Monatsansicht zeigen den
  ganzen Zeitraum an dem Tag, an dem er endet, denn mehr als eine Zahl je Zeitraum gibt es
  nicht.
- Für diese Statistik rechnet Home Assistant **keine Kosten** aus.

### Grenzen

- Nur Gas. Strom wird nicht gelesen.
- Es gibt keine Tages- oder Stundenwerte, nur das, was der Netzbetreiber abliest und abrechnet.
- Die Integration fragt zweimal am Tag je Kategorie ab; die API lehnt zu viele Anfragen am Tag
  ab. Passiert das, bleibt der letzte Stand und der nächste Versuch folgt später.

### Fehlersuche

Die Meldungen stehen im Protokoll unter `custom_components.salzburgnetz_gas`. Für mehr Details:

```yaml
logger:
  logs:
    custom_components.salzburgnetz_gas: debug
```

Gib in Fehlerberichten nie deinen API-Schlüssel, deine Kundennummer oder Zählpunktnummer an.

### Tests

```
pip install -r requirements_test.txt
pytest
```
