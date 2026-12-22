<p align="center"><a href="README.md"><img src="docs/images/flags/de.svg" height="14" alt=""> Deutsch</a> · <a href="README.en.md"><img src="docs/images/flags/gb.svg" height="14" alt=""> English</a></p>

<h1 align="center">Raumeigenschaften</h1>

<p align="center"><b>Eine Stelle für alles, was ein Raum fest hat: Fenster, Behang, Heizen und Kühlen, Lüftung und mehr.</b></p>

<p align="center">
<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=themicro1&repository=HA-Room-Properties&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Im Marketplace (HACS) öffnen"></a>
<a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=ha_room_properties"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Integration zu Home Assistant hinzufügen"></a>
</p>

<p align="center"><sub>Der zweite Button funktioniert erst, wenn die Integration über HACS installiert und Home Assistant neu gestartet ist.</sub></p>

<p align="center">
<img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS Custom">
<img src="https://img.shields.io/badge/Home%20Assistant-2026.10%2B-41BDF5.svg" alt="Home Assistant 2026.10+">
<img src="https://img.shields.io/badge/Sprachen-DE%20%C2%B7%20EN-F5A03A.svg" alt="Deutsch und Englisch">
</p>

## Wofür

Home Assistant kennt Bereiche, aber keine Fenster, keine Heizart und keine Lüftung je Raum. Jede Integration, die so etwas braucht, fragt es selbst ab, und am Ende stehen dieselben Fenster an drei Stellen.

**Raumeigenschaften** hält diese Angaben an einer Stelle. Andere Integrationen lesen sie von dort. Beim Einrichten sammelt sie ein, was es schon gibt, und fragt nur, was danach noch fehlt. Das funktioniert unabhängig davon, welche Integration zuerst eingerichtet wurde.

## Grundsätze

- **Eine Quelle.** Andere Integrationen lesen nur; eigene Elemente dürfen sie als Vorschläge anbieten. Raumeigenschaften liest fremde Einträge nur, um daraus zu übernehmen, und schreibt nie hinein.
- **Nichts wird still überschrieben.** Was du eingegeben oder geändert hast, geht vor. Neue oder abweichende Werte aus einer Quelle kommen als Vorschlag.
- **Jede Angabe kennt ihre Herkunft** (`user`, `import:<domain>`, `entity:<entity_id>`) und den Zeitpunkt ihrer letzten Änderung (UTC).
- **Zentral definierte Eigenschaften.** Jede Art von Eigenschaft ist einmal beschrieben (Felder, Pflichtangaben, Vorgaben). Daraus entstehen Formulare, Rückfragen, Reparaturen und die Schnittstelle. Eigene Eigenschaften legst du im Panel unter **Eigenschaften** an; schau vorher in die [Liste der Eigenschaften und Werte](docs/PROPERTIES.md), ob es sie schon gibt.

## Eigenschaften

Im Panel unter **Eigenschaften** schaltest du jede mit einem Häkchen an oder ab und legst eigene an. Jede Eigenschaft öffnet sich mit **Bearbeiten** gleich: Felder mit Art, Einheit, Bereich und erlaubten Werten sowie deine **Vorgaben** (z. B. Verglasung oder Neigung bei Fenstern). Eine Vorgabe gilt, solange bei einem Element nichts eingetragen ist. Eingebaute Felder sind fest, eigene Eigenschaften lassen sich ganz ändern oder löschen. Abgeschaltete behalten ihre Daten.

Die **Quellen** stellst du beim Einrichten ein und später bei der Integration unter **Konfigurieren**.

| Eigenschaft | Wichtige Felder |
|---|---|
| **Fenster** (mehrfach je Bereich) | Art (Fenster, Fenster-/Balkontür, Dachfenster), Richtung, Neigung, Öffnungsart (Öffnen, Kippen, beides, schiebend, fest), Verglasung oder eigener U-/g-Wert, Größe, Brüstungshöhe, Rahmenanteil, „Sonne erreicht das Fenster“, Sensoren nach Rolle (offen allgemein, Flügel offen, Flügel gekippt, Kombisensor), Fensterantriebe |
| **Behang** | Art (Rollladen, Jalousie, Raffstore, Rollo, Plissee, Markise, Senkrechtmarkise, Vorhang, Klappladen), Montage, Entität, **Fenster dahinter (eins oder mehrere)**, Abminderungsfaktor Fc |
| **Heizen/Kühlen** | Wärmeübergabe (Fußboden, Heizkörper, Decke, Wand, Infrarot, Gebläsekonvektor, Klima-Innengerät, Luft, Ofen), Erzeuger, Funktion (heizen, kühlen, beides), Thermostat, Betriebsart-Entität, Trägheit, Leistung |
| **Lüftung** | System (zentral, dezentral reversierend im Paar, dezentral durchlaufend, Abluft, Zuluft), Rolle der Luft im Raum, Phase im Paar, Lüfter-Entität, Wärme- und Feuchterückgewinnung, Volumenstrom; wo das Gerät Zustand, Stärke, Raumtemperatur, Raumfeuchte, CO₂, gemessene WRG, Störung und Raumlogik zeigt |
| **Raumdaten** (einmal je Bereich) | Nutzung, Grundfläche, Raumhöhe, beheizt/temperiert/unbeheizt |
| **Raumverbindung** | verbindet zwei oder mehr Bereiche: offen (ein Luftraum, z. B. Küche–Essen–Wohnen), Tür, Überströmöffnung; optional Türkontakte |
| **Luftbehandlung** | Entfeuchter, Befeuchter, Luftreiniger mit Entität und Leistung |
| **Eigene** | beliebige Felder: Zahl, Text, Ja/Nein, Auswahl, Entität(en) |

### Geltungsbereich

Heizen/Kühlen, Lüftung und eigene Eigenschaften gelten für **einen Raum**, **mehrere Räume oder Stockwerke** oder **das ganze Haus**. Über „Gehört zu“ hängst du Elemente aneinander, z. B. drei Innengeräte an das Außengerät einer Klimaanlage oder die Zu- und Abluft der Räume an die zentrale Lüftungsanlage. Bei Stockwerken zählen alle ihre Bereiche, auch später angelegte.

**Verknüpfungen von beiden Seiten:** Jede Verknüpfung zwischen Elementen lässt sich an beiden Enden pflegen. Beim Fenster wählst du „Behang davor“, beim Behang „Fenster dahinter“. Bei einer Gruppe wählst du „Gehören hierzu“, beim einzelnen Element „Gehört zu“. Eigene Eigenschaften können ein Feld „Verknüpfung zu Elementen“ haben, das ebenso von der anderen Seite aus pflegbar ist. Sensoren und Antriebe sind keine eigenen Elemente und werden beim Fenster eingetragen.

**Thermostat:** Hat ein Bereich nur eine Heizung, gilt der Raumthermostat und wird nicht abgefragt. Ab zwei Heizungen im selben Bereich braucht jede ihren eigenen; fehlt er, meldet die Integration eine Reparatur.

## Installation

1. HACS → Integrationen → ⋮ → Benutzerdefinierte Repositories → `https://github.com/themicro1/HA-Room-Properties`, Typ Integration.
2. „Raumeigenschaften“ installieren und Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Raumeigenschaften**.

Mindestversion: Home Assistant 2026.10.

## Einrichten

Beim Einrichten wählst du nur die Standard-Verglasung und die Eigenschaften in Gebrauch und siehst, wie viel schon gefunden wurde. Alles Weitere passiert an zwei Stellen:

**Panel „Raumeigenschaften“** in der Seitenleiste (nur für Admins):

- Links die Räume nach Stockwerk, rechts je Raum Fenster, Behang, Heizen/Kühlen, Lüftung usw. als Karten. **Bearbeiten** blendet „Hinzufügen“ ein; ein Klick auf eine Karte öffnet das Formular.
- **Haus und Gruppen:** was für mehrere Räume, Stockwerke oder das ganze Haus gilt.
- **Vorschläge:** was die Quellen gefunden haben. **Alles Eindeutige übernehmen** nimmt neue Elemente und eindeutige Doppelte mit einem Klick. Unklare Doppelte, Vermutetes und andere Werte entscheidest du einzeln: übernehmen, zusammenführen oder ignorieren.
- **Fehlende Angaben** und **Ignoriert** (dort lässt sich Ignoriertes wieder zulassen).
- Auf dem Handy wählst du Raum und Ansicht oben aus einer Liste.

**Raumkarte im Dashboard:** `type: custom:room-properties-card`, `area: bad` (optional `types: [window, climate]`, `title`). Alle sehen die Eigenschaften des Raums, Admins bekommen **Bearbeiten** mit demselben Formular wie im Panel. Die Karte gibt es auch im Karten-Auswahldialog.

Was fehlt, meldet eine Reparatur; „Mehr erfahren“ öffnet das Panel an der richtigen Stelle. Die Elemente liegen in einem eigenen Speicher der Integration (`.storage/ha_room_properties.<entry_id>`), nicht mehr als Einträge unter der Integration. Beim Update von 0.1 werden sie von selbst übernommen.

Welche Eigenschaften und Werte es gibt und was sie enthalten dürfen: **[Liste der Eigenschaften und Werte](docs/PROPERTIES.md)**.

## Quellen

| Quelle | Was übernommen wird |
|---|---|
| **HA HMIP Thermostate** | Fenster aus `window_list` bzw. `window_directions`, Bereich des Raums (auch weitere Bereiche), Verglasung (`null` = Raum bzw. global), Kontakte, Fensterantriebe und Rollläden (als Behang mit Verweis auf die Fenster); je Raum ein Element Heizen/Kühlen aus Heizart, Kühlen und Heizungsgruppe |
| **Entitäten je Bereich** | Kontakte (`binary_sensor` window/door/opening), Kombisensoren (z. B. Fenstergriff mit offen/gekippt/zu), Rollläden usw. (`cover` shutter/blind/shade/awning/curtain), Fensterantriebe (`cover` window). Kontakt und Rollladen desselben Fensters werden über ihre Namen zusammengefasst. Lüfter, Befeuchter und Thermostate nur als Vermutung. |
| **customize-Attribute** | `azimuth`, `tilt`, `glazing`, `width`, `height` an Kontakten und Rollläden; Namen bei der Integration unter Konfigurieren → Attributnamen einstellbar |
| **Angemeldete Integrationen** | Was andere Integrationen über `api.register_source()` anbieten, z. B. [Lüftungsknoten](https://github.com/themicro1/HA-Lueftungsknoten): je Knoten ein Element Lüftung mit Lüfter, Betriebsart und den Entitäten für Zustand, Stärke, Raumwerte, WRG und Störung. Neue Quellen sind eingeschaltet, bis du sie bei der Integration unter **Konfigurieren** abschaltest. |

Die Quellen werden laufend gelesen, nicht nur beim Einrichten. **Neue Elemente** aus Integrationen mit eigenen Räumen (HA HMIP Thermostate) werden direkt übernommen, wenn sie genau einem Bereich zugeordnet sind und nicht doppelt sein können (abschaltbar: „Eindeutiges ohne Nachfrage übernehmen“). Bei bestehenden Elementen werden **nur leere Felder** und Werte **derselben Quelle** von selbst übernommen. Alles andere erscheint im Panel unter **Vorschläge** (und als Reparatur „N neue Vorschläge“). Gelöschte Elemente und ignorierte Vorschläge kommen auf die Ignorierliste und kommen nicht wieder; im Panel unter **Ignoriert** lassen sie sich wieder zulassen.

Grundriss-Integrationen sind noch nicht angebunden. Andere Integrationen melden ihre Elemente selbst an (`api.register_source()`, siehe [docs/API.md](docs/API.md#offering-elements-register_source)); wie ein eingebauter Leser aussieht, steht in `custom_components/ha_room_properties/sources/base.py`.

## Sensor je Bereich

Für jeden Bereich mit Elementen gibt es einen Sensor, z. B. `sensor.raumeigenschaften_bad`, auf einem eigenen Gerät im Bereich. Zustand: was der Raum hat, als Text, etwa „2× Fenster, 1× Behang“. Über den Link am Gerät öffnet sich das Panel bei diesem Raum zum Bearbeiten (nur für Admins). Attribute: `count` (Anzahl der Elemente), die Elemente nach Art (`windows`, `shading`, `climate`, `ventilation`, …), mit aufgelösten Werten (z. B. U- und g-Wert). Die Attribute werden nicht im Recorder gespeichert.

```jinja
{{ state_attr('sensor.raumeigenschaften_bad', 'windows') | map(attribute='tilt') | list }}
```

## Für Entwickler

**API für fremde Entwickler und KIs:** [docs/API.md](docs/API.md) (englisch). Alle Namen und zulässigen Werte: [docs/PROPERTIES.md](docs/PROPERTIES.md).

Am einfachsten fragst du **nach Namen**, mit deinen eigenen Wörtern. Unbekanntes ist kein Fehler, sondern kommt als „unbekannt“ zurück:

```python
from custom_components.ha_room_properties import api

if api.is_loaded(hass):
    for fenster in api.query(hass, "Fenster", ["Himmelsrichtung", "Neigung", "Rollladen"], area_id="bad"):
        fenster["Himmelsrichtung"], fenster["Neigung"], fenster["Rollladen"]
        fenster["Kippsensor"]          # () wenn keiner eingetragen, api.UNKNOWN wenn den Namen niemand kennt
    api.get_value(hass, fenster.id, "Öffnungskontakt")
    api.register_aliases(hass, "window", {"Aufzumelder": "contacts_open"})   # eigene Namen
```

- Namen werden über eine **„auch genannt“-Tabelle** aufgelöst (Himmelsrichtung → `azimuth`, Aufzumelder → `contacts_open` …). Eigene Integrationen können eigene Namen anmelden. Ein umbenanntes Feld behält seinen alten Namen als Alias; Abfragen nach Namen bleiben so über Versionen gültig.
- Änderungen: `api.async_subscribe(hass, callback, types=["window"])` meldet nur Änderungen der genannten Eigenschaften (Namen oder „auch genannt“); ohne `types` alle. Darunter liegt das Dispatcher-Signal `api.SIGNAL_UPDATED` mit `Update(types, area_ids)`.
- Zwei Versionen: `api.API_VERSION_CURRENT` steigt bei jeder neuen oder geänderten Funktion, `api.API_VERSION_COMPATIBLE` nur bei Brüchen (etwas fällt weg oder verhält sich anders). Nutzer warnen bei abweichender current-Version (beim ersten Start, dann einmal täglich) und arbeiten bei abweichender compatible-Version zusätzlich mit ihren gespeicherten Werten weiter, statt auszufallen. `api.check_version()` hilft dabei; ein Test sorgt dafür, dass die Versionen bei Änderungen steigen. Die alten typisierten Funktionen (`get_windows()` usw.) und der WebSocket-Befehl `list` sind seit 0.2.0 weg.
- WebSocket: `ha_room_properties/query` (nach Namen), `types`, `aliases`, `subscribe` (optional mit `types`).
- Nutzer setzen `after_dependencies: ["ha_room_properties"]` in ihr Manifest, prüfen `is_loaded()` und kommen mit „unbekannt“ zurecht.

## Lizenz

GPL-3.0
