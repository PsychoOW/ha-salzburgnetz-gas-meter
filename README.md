# Salzburg Netz Gas Meter

**Gas meter reading and billed energy of Salzburg Netz for the Home Assistant Energy dashboard.**  
**Gaszähler-Stand und abgerechnete Energie von Salzburg Netz für das Home-Assistant-Energie-Dashboard.**

[English](#english) · [Deutsch](#deutsch)

---

## English

An unofficial Home Assistant integration for customers of **Salzburg Netz**, the grid operator
for Salzburg (Austria). It reads the **gas meter reading** and the **billed gas energy** from the
Salzburg Netz service portal interface and puts them into Home Assistant, including the
**Energy dashboard**. Past years appear right after setup.

> **Please note:** a gas meter is read by the grid operator only about **once a year**, and the
> energy is billed afterwards. So this integration does **not** show live or daily consumption.
> It shows what Salzburg Netz has read and billed, and the numbers change about once a year.

| You get | You do not get |
|---|---|
| ✅ the latest meter reading in m³ | ❌ live, hourly or daily consumption |
| ✅ billed energy in kWh per billing period | ❌ costs (Home Assistant cannot calculate them for this data) |
| ✅ all earlier billing periods the interface lists, in the Energy dashboard | ❌ electricity meters (gas only) |

### What you need

- A gas connection with **Salzburg Netz** and an account in the
  [Salzburg Netz service portal](https://www.salzburgnetz.at/portal) (Serviceportal). Salzburg Netz
  describes the interface and the portal
  [here](https://www.salzburgnetz.at/content/dam/salzburgnetz/dokumente/service/Programmierschnittstelle_Beschreibung_API.pdf)
  (German PDF) and [here](https://www.salzburgnetz.at/service/serviceportal.html).
- In the portal you must be the contract partner and have view or write permission for your
  customer number, otherwise no key can read its data.
- Home Assistant **2026.10 or newer**. Nothing else: no extra packages, no other integration.
- [HACS](https://hacs.xyz) is the easiest way to install, but you can also copy the files by hand.

### Quick start

1. Create an **API key** in the service portal (details [below](#1-create-an-api-key)).
2. Install the integration with HACS and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Salzburg Netz Gas Meter*: enter the key and
   your customer number.
4. *Settings → Dashboards → Energy → Gas*: add the statistic **Salzburg Netz Gas Consumption …**.

### Installation

**With HACS:** search for **Salzburg Netz Gas Meter**, open it, choose *Download* and restart Home
Assistant.

If it is not in the HACS search, add it as a custom repository: in HACS open the menu (⋮, top
right) → *Custom repositories*, enter `https://github.com/PsychoOW/ha-salzburgnetz-gas-meter`,
choose the type **Integration**, click *Add*, then search for it and download it as above.

**By hand:** copy the folder `custom_components/salzburgnetz_gas` of this repository to
`/config/custom_components/salzburgnetz_gas` and restart Home Assistant.

### Setup

#### 1. Create an API key

The key lets Home Assistant read your data. You create it yourself, and you can delete it in the
portal at any time.

1. Log in to the [service portal](https://www.salzburgnetz.at/portal).
2. Open the menu of your customer account and choose **Mein Benutzerkonto**.
3. Scroll down to **API Schlüssel**, enter a name (for example `Home Assistant`), choose how
   long the key is valid (up to 2 years) and click **Schlüssel erstellen**.
4. Copy the key with the copy icon. Treat it like a password.

#### 2. Add the integration

*Settings → Devices & services → Add integration → Salzburg Netz Gas Meter*

| Field | What to enter |
|---|---|
| API key | the key from step 1 |
| Customer number (GPNR) | your customer number as shown in the portal: the *Geschäftspartnernummer*, eight digits. It must be the number the key was created for. |

You do **not** have to enter the metering point number of your meter. The integration finds your
gas metering point by itself. If it finds exactly one, the setup is finished.

If your customer number has **several gas metering points** (typically one of a contract that
ended at an earlier address), you are asked to choose one. The date next to each is that of its
newest reading: take the one with the newest date. To read a second metering point, add the
integration once more.

#### 3. When the key expires

A key is valid for the period you chose. When it ends, or if you delete it in the portal, Home
Assistant shows **Reauthenticate**; create a new key (step 1) and enter it there. Nothing else
needs to be redone, and the collected data stays.

### What you get in Home Assistant

One device **Salzburg Netz Gas …** (the last digits of your metering point) with

**the sensor "Meter reading"** (m³): the newest reading of your meter. Its attributes:

| Attribute | Example | Meaning |
|---|---|---|
| `reading_date` | `2025-10-07` | day of the reading |
| `meter_number` | `1234567` | number of the meter device |
| `consumption_since_previous_m3` | `1180.5` | m³ since the reading before (only if the same meter) |
| `billed_energy_kwh` | `12640.0` | energy of the newest bill in kWh |
| `billed_from`, `billed_until` | `2024-10-08`, `2025-10-07` | billing period of that bill |
| `billed_kwh_per_day` | `34.63` | average per day of that period |
| `kwh_per_m3` | `10.707` | your effective conversion factor, see below |
| `energy_statistic_id` | `salzburgnetz_gas:at…_energy` | the statistic for the Energy dashboard |

*(Example values are invented.)* `billed_*` and `kwh_per_m3` appear only when a bill exists, and
`kwh_per_m3` only when the newest reading and the newest bill end on the same day.

**Why kWh per m³?** The meter counts cubic metres, but gas is billed in kWh. Salzburg Netz
calculates volume × state number (*Zustandszahl*) × billing calorific value
(*Verrechnungsbrennwert*), see [Salzburg Netz on the calorific value](https://www.salzburgnetz.at/gasnetz/brennwert.html).
The factor changes with the gas quality, so `kwh_per_m3` is simply the factor your own bill
resulted in.

**The statistic "Salzburg Netz Gas Consumption …"** (kWh): the billed energy of every billing
period, with a long-term history. It is what the Energy dashboard uses. The sensor itself is
**not** offered there, on purpose: its value jumps once a year and Home Assistant would book the
whole year into the hour of that jump.

### Energy dashboard

1. *Settings → Dashboards → Energy*, open the **Gas** tab.
2. Add a gas source and choose the statistic **Salzburg Netz Gas Consumption …**.

How the data looks: every billing period is one value, booked on the **day the period ends**. In
the day and month view you therefore see the whole period as one bar on its last day. Billing
periods rarely match calendar years, so the year view shows the bills that ended in that year.
Earlier periods are loaded at the first start, as far back as the interface lists them.

Home Assistant calculates **no costs** for this statistic.

### How it works and what it sends

- Every 12 hours the integration asks the Salzburg Netz interface for the meter readings
  (`readings`) and the billed energy (`consumption`). Both are read-only requests.
- Your API key and customer number are stored in Home Assistant and sent **only** to
  `api.salzburgnetz.at` over HTTPS. There are no other servers and no tracking.
- If a request fails, Home Assistant keeps the last values and tries again later.
- If Salzburg Netz corrects a bill, the corrected value replaces the old one, even if the last day
  of the period changed. Periods stay in the history even if the interface stops listing them.

### Questions and troubleshooting

| Message or question | Cause and solution |
|---|---|
| *The API key was rejected.* | The key is wrong, was copied incompletely, has expired or was deleted in the portal. Create a new key. |
| *Salzburg Netz refused the customer number…* | Check the number (eight digits) and that the key was created for it. Your portal account needs view or write permission for it and you must be the contract partner. |
| *The customer number has no gas meter reading.* | Under this customer number there is no gas meter reading (yet), for instance because only an electricity meter exists or no reading has been made so far. |
| *Salzburg Netz could not be reached.* | Temporary problem of the interface or your network. Try again later. |
| The sensor shows an old value | Normal. The value changes about once a year, after the meter was read. |
| The statistic is not in the list of the Energy dashboard | Wait until the first update after setup has finished (a few minutes) or reload the integration. |
| Does it read electricity? | No, gas only. An electricity meter under the same customer number is ignored and not offered. |
| I have two gas meters | Add the integration once per gas metering point. |
| Can I enter my own readings? | Not in this version. |

If something does not work, turn on the log (*Settings → System → Logs* shows the messages of
`custom_components.salzburgnetz_gas`). For more detail:

```yaml
logger:
  logs:
    custom_components.salzburgnetz_gas: debug
```

### Bugs and ideas

Please open an [issue](https://github.com/PsychoOW/ha-salzburgnetz-gas-meter/issues). Add the
Home Assistant version and the log lines. **Never post your API key, customer number or
metering point number.**

### For developers

The integration has no dependencies and keeps its code in `custom_components/salzburgnetz_gas`.
The tests (they use invented data only) run with:

```
pip install -r requirements_test.txt
pytest
```

GitHub Actions run the tests, [hassfest](https://developers.home-assistant.io/blog/2020/04/16/hassfest/)
and the [HACS validation](https://hacs.xyz/docs/publish/action) on every change.

### Disclaimer and license

This is a private project. It is not affiliated with Salzburg Netz GmbH and has not been checked
by them; the name is used only to say which service it works with. It is published under the
[MIT license](LICENSE), without warranty.

---

## Deutsch

Eine inoffizielle Home-Assistant-Integration für Kundinnen und Kunden von **Salzburg Netz**, dem
Netzbetreiber im Land Salzburg. Sie liest den **Gaszähler-Stand** und die **abgerechnete
Gasenergie** über die Schnittstelle des Serviceportals und stellt beides in Home Assistant bereit,
auch im **Energie-Dashboard**. Frühere Jahre erscheinen gleich nach der Einrichtung.

> **Wichtig zu wissen:** Ein Gaszähler wird vom Netzbetreiber nur etwa **einmal im Jahr** abgelesen
> und danach abgerechnet. Diese Integration zeigt daher **keinen** Live- oder Tagesverbrauch. Sie
> zeigt, was Salzburg Netz abgelesen und abgerechnet hat, und die Zahlen ändern sich etwa einmal
> im Jahr.

| Du bekommst | Du bekommst nicht |
|---|---|
| ✅ den letzten Zählerstand in m³ | ❌ Live-, Stunden- oder Tageswerte |
| ✅ die abgerechnete Energie in kWh je Abrechnungszeitraum | ❌ Kosten (Home Assistant kann sie für diese Daten nicht berechnen) |
| ✅ alle früheren Abrechnungszeiträume, die die Schnittstelle liefert, im Energie-Dashboard | ❌ Stromzähler (nur Gas) |

### Was du brauchst

- Einen Gasanschluss bei **Salzburg Netz** und einen Zugang zum
  [Serviceportal von Salzburg Netz](https://www.salzburgnetz.at/portal). Salzburg Netz beschreibt
  die Schnittstelle und das Portal
  [hier](https://www.salzburgnetz.at/content/dam/salzburgnetz/dokumente/service/Programmierschnittstelle_Beschreibung_API.pdf)
  (PDF) und [hier](https://www.salzburgnetz.at/service/serviceportal.html).
- Im Portal musst du Vertragspartner sein und für deine Kundennummer Anzeige- oder
  Schreibrechte haben, sonst kann kein Schlüssel ihre Daten lesen.
- Home Assistant **2026.10 oder neuer**. Sonst nichts: keine zusätzlichen Pakete, keine andere
  Integration.
- [HACS](https://hacs.xyz) ist der einfachste Weg zur Installation, du kannst die Dateien aber
  auch von Hand kopieren.

### Kurzanleitung

1. Im Serviceportal einen **API-Schlüssel** erstellen (Details [unten](#1-api-schlüssel-erstellen)).
2. Die Integration mit HACS installieren und Home Assistant neu starten.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen → Salzburg Netz Gas Meter*:
   Schlüssel und Kundennummer eingeben.
4. *Einstellungen → Dashboards → Energie → Gas*: die Statistik
   **Salzburg Netz Gas Consumption …** hinzufügen.

### Installation

**Mit HACS:** nach **Salzburg Netz Gas Meter** suchen, öffnen, *Herunterladen* wählen und Home
Assistant neu starten.

Findest du sie in der HACS-Suche nicht, füge sie als eigenes Repository hinzu: In HACS das Menü
(⋮, oben rechts) → *Benutzerdefinierte Repositories* öffnen, `https://github.com/PsychoOW/ha-salzburgnetz-gas-meter`
eintragen, als Typ **Integration** wählen, *Hinzufügen* klicken, dann wie oben suchen und
herunterladen.

**Von Hand:** den Ordner `custom_components/salzburgnetz_gas` aus diesem Repository nach
`/config/custom_components/salzburgnetz_gas` kopieren und Home Assistant neu starten.

### Einrichtung

#### 1. API-Schlüssel erstellen

Mit dem Schlüssel darf Home Assistant deine Daten lesen. Du erstellst ihn selbst und kannst ihn
im Portal jederzeit wieder löschen.

1. Im [Serviceportal](https://www.salzburgnetz.at/portal) anmelden.
2. Das Menü deines Kundenkontos öffnen und **Mein Benutzerkonto** wählen.
3. Nach unten zu **API Schlüssel** scrollen, einen Namen eingeben (zum Beispiel
   `Home Assistant`), die Gültigkeit wählen (bis zu 2 Jahre) und auf **Schlüssel erstellen**
   klicken.
4. Den Schlüssel mit dem Kopier-Symbol kopieren. Behandle ihn wie ein Passwort.

#### 2. Integration hinzufügen

*Einstellungen → Geräte & Dienste → Integration hinzufügen → Salzburg Netz Gas Meter*

| Feld | Was du einträgst |
|---|---|
| API-Schlüssel | der Schlüssel aus Schritt 1 |
| Kundennummer (GPNR) | deine Kundennummer, wie sie im Portal steht: die *Geschäftspartnernummer*, acht Ziffern. Es muss die Nummer sein, für die der Schlüssel erstellt wurde. |

Die Zählpunktnummer deines Zählers musst du **nicht** eingeben. Die Integration findet deinen
Gas-Zählpunkt selbst. Findet sie genau einen, ist die Einrichtung damit fertig.

Hat deine Kundennummer **mehrere Gas-Zählpunkte** (meist einer aus einem beendeten Vertrag an
einer früheren Adresse), wirst du gefragt, welchen du willst. Neben jedem steht das Datum seiner
letzten Ablesung: Nimm den mit dem neuesten Datum. Für einen zweiten Zählpunkt richtest du die
Integration noch einmal ein.

#### 3. Wenn der Schlüssel abläuft

Ein Schlüssel gilt so lange, wie du es eingestellt hast. Läuft er ab oder löschst du ihn im
Portal, meldet Home Assistant **Neu authentifizieren**. Erstelle dann einen neuen Schlüssel
(Schritt 1) und gib ihn dort ein. Mehr ist nicht nötig, die gesammelten Daten bleiben erhalten.

### Was du in Home Assistant bekommst

Ein Gerät **Salzburg Netz Gas …** (mit den letzten Ziffern deines Zählpunkts) mit

**dem Sensor „Zählerstand“** (m³): die neueste Ablesung deines Zählers. Seine Attribute:

| Attribut | Beispiel | Bedeutung |
|---|---|---|
| `reading_date` | `2025-10-07` | Tag der Ablesung |
| `meter_number` | `1234567` | Nummer des Zählergeräts |
| `consumption_since_previous_m3` | `1180.5` | m³ seit der Ablesung davor (nur beim selben Zähler) |
| `billed_energy_kwh` | `12640.0` | Energie der neuesten Abrechnung in kWh |
| `billed_from`, `billed_until` | `2024-10-08`, `2025-10-07` | Abrechnungszeitraum dieser Abrechnung |
| `billed_kwh_per_day` | `34.63` | Durchschnitt je Tag in diesem Zeitraum |
| `kwh_per_m3` | `10.707` | dein tatsächlicher Umrechnungsfaktor, siehe unten |
| `energy_statistic_id` | `salzburgnetz_gas:at…_energy` | die Statistik für das Energie-Dashboard |

*(Die Beispielwerte sind erfunden.)* `billed_*` und `kwh_per_m3` gibt es nur, wenn eine
Abrechnung vorliegt, und `kwh_per_m3` nur, wenn die neueste Ablesung und die neueste Abrechnung
am selben Tag enden.

**Warum kWh je m³?** Der Zähler zählt Kubikmeter, abgerechnet wird Gas aber in kWh. Salzburg Netz
rechnet Volumen × Zustandszahl × Verrechnungsbrennwert, siehe
[Salzburg Netz zum Brennwert](https://www.salzburgnetz.at/gasnetz/brennwert.html). Der Faktor
ändert sich mit der Gasqualität; `kwh_per_m3` ist einfach der Faktor, der sich aus deiner
eigenen Abrechnung ergeben hat.

**die Statistik „Salzburg Netz Gas Consumption …“** (kWh): die abgerechnete Energie jedes
Abrechnungszeitraums mit Langzeitverlauf. Sie benutzt das Energie-Dashboard. Der Sensor selbst
wird dort mit Absicht **nicht** angeboten: Sein Wert springt einmal im Jahr, und Home Assistant
würde das ganze Jahr in die Stunde dieses Sprungs buchen.

### Energie-Dashboard

1. *Einstellungen → Dashboards → Energie* öffnen und zum Reiter **Gas** gehen.
2. Eine Gasquelle hinzufügen und die Statistik **Salzburg Netz Gas Consumption …** wählen.

So sehen die Daten aus: Jeder Abrechnungszeitraum ist ein Wert, gebucht am **Tag, an dem der
Zeitraum endet**. In der Tages- und Monatsansicht siehst du daher den ganzen Zeitraum als einen
Balken an seinem letzten Tag. Abrechnungszeiträume stimmen selten mit Kalenderjahren überein;
die Jahresansicht zeigt deshalb die Abrechnungen, die in diesem Jahr geendet haben. Frühere
Zeiträume werden beim ersten Start geladen, so weit zurück, wie die Schnittstelle sie liefert.

Für diese Statistik rechnet Home Assistant **keine Kosten** aus.

### So funktioniert es und was gesendet wird

- Alle 12 Stunden fragt die Integration bei der Schnittstelle von Salzburg Netz die Zählerstände
  (`readings`) und die abgerechnete Energie (`consumption`) ab. Beides sind reine Leseanfragen.
- Dein API-Schlüssel und deine Kundennummer werden in Home Assistant gespeichert und **nur** per
  HTTPS an `api.salzburgnetz.at` gesendet. Es gibt keine anderen Server und kein Tracking.
- Schlägt eine Anfrage fehl, behält Home Assistant die letzten Werte und versucht es später
  erneut.
- Korrigiert Salzburg Netz eine Abrechnung, ersetzt der neue Wert den alten, auch wenn sich der
  letzte Tag des Zeitraums geändert hat. Zeiträume bleiben im Verlauf, auch wenn die Schnittstelle
  sie nicht mehr liefert.

### Fragen und Fehlersuche

| Meldung oder Frage | Ursache und Lösung |
|---|---|
| *Der API-Schlüssel wurde abgelehnt.* | Der Schlüssel ist falsch, unvollständig kopiert, abgelaufen oder im Portal gelöscht. Erstelle einen neuen. |
| *Salzburg Netz hat die Kundennummer abgelehnt…* | Prüfe die Nummer (acht Ziffern) und ob der Schlüssel für sie erstellt wurde. Dein Portal-Zugang braucht dafür Anzeige- oder Schreibrechte, und du musst Vertragspartner sein. |
| *Zu dieser Kundennummer gibt es keinen Gas-Zählerstand.* | Unter dieser Kundennummer gibt es (noch) keinen Gas-Zählerstand, etwa weil nur ein Stromzähler existiert oder noch nie abgelesen wurde. |
| *Salzburg Netz ist nicht erreichbar.* | Vorübergehendes Problem der Schnittstelle oder deines Netzwerks. Später noch einmal versuchen. |
| Der Sensor zeigt einen alten Wert | Normal. Der Wert ändert sich etwa einmal im Jahr, nachdem der Zähler abgelesen wurde. |
| Die Statistik fehlt in der Auswahl des Energie-Dashboards | Warte, bis das erste Update nach der Einrichtung durch ist (einige Minuten), oder lade die Integration neu. |
| Liest sie auch Strom? | Nein, nur Gas. Ein Stromzähler unter derselben Kundennummer wird ignoriert und nicht angeboten. |
| Ich habe zwei Gaszähler | Richte die Integration einmal je Gas-Zählpunkt ein. |
| Kann ich eigene Zählerstände eintragen? | In dieser Version nicht. |

Wenn etwas nicht klappt, schau ins Protokoll (*Einstellungen → System → Protokolle* zeigt die
Meldungen von `custom_components.salzburgnetz_gas`). Für mehr Details:

```yaml
logger:
  logs:
    custom_components.salzburgnetz_gas: debug
```

### Fehler und Ideen

Bitte eröffne ein [Issue](https://github.com/PsychoOW/ha-salzburgnetz-gas-meter/issues) und gib
die Home-Assistant-Version und die Protokollzeilen an. **Poste nie deinen API-Schlüssel, deine
Kundennummer oder deine Zählpunktnummer.**

### Für Entwickler

Die Integration hat keine Abhängigkeiten, ihr Code liegt in `custom_components/salzburgnetz_gas`.
Die Tests (sie verwenden nur erfundene Daten) laufen mit:

```
pip install -r requirements_test.txt
pytest
```

GitHub Actions führen bei jeder Änderung die Tests, [hassfest](https://developers.home-assistant.io/blog/2020/04/16/hassfest/)
und die [HACS-Prüfung](https://hacs.xyz/docs/publish/action) aus.

### Hinweis und Lizenz

Das ist ein privates Projekt. Es hat nichts mit der Salzburg Netz GmbH zu tun und ist von dort
nicht geprüft; der Name dient nur dazu, zu sagen, mit welchem Dienst es arbeitet. Es steht unter
der [MIT-Lizenz](LICENSE), ohne Gewährleistung.
