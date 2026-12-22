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

- **Eine Quelle.** Andere Integrationen lesen nur. Raumeigenschaften liest fremde Einträge nur, um daraus zu übernehmen, und schreibt nie hinein.
- **Nichts wird still überschrieben.** Was du eingegeben oder geändert hast, geht vor. Neue oder abweichende Werte aus einer Quelle kommen als Vorschlag.
- **Jede Angabe kennt ihre Herkunft** (`user`, `import:<domain>`, `entity:<entity_id>`) und den Zeitpunkt ihrer letzten Änderung (UTC).
- **Zentral definierte Eigenschaften.** Jede Art von Eigenschaft ist einmal beschrieben (Felder, Pflichtangaben, Vorgaben). Daraus entstehen Formulare, Rückfragen, Reparaturen und die Schnittstelle. Eigene Eigenschaften legst du in den Optionen an.

## Eigenschaften

Alle lassen sich in den Optionen unter **Eigenschaften → An- und abwählen** einzeln an- und abschalten. Abgeschaltete behalten ihre Daten.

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

**Thermostat:** Hat ein Bereich nur eine Heizung, gilt der Raumthermostat und wird nicht abgefragt. Ab zwei Heizungen im selben Bereich braucht jede ihren eigenen; fehlt er, meldet die Integration eine Reparatur.

## Installation

1. HACS → Integrationen → ⋮ → Benutzerdefinierte Repositories → `https://github.com/themicro1/HA-Room-Properties`, Typ Integration.
2. „Raumeigenschaften“ installieren und Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Raumeigenschaften**.

Mindestversion: Home Assistant 2026.10.

## Einrichten

1. **Übersicht:** wie viele Elemente gefunden wurden und woher (HA HMIP Thermostate, Entitäten), wie viele unvollständig sind und wie viele doppelt sein könnten. Dazu die Standard-Verglasung und die Eigenschaften in Gebrauch.
2. **Doppelte klären:** alle möglichen Doppelten auf einer Seite, mit dem, was jede Quelle weiß. Gefragt wird nur bei Elementen verschiedener Quellen im selben Bereich mit ähnlicher Richtung (±10°), Neigung und Namen. Vorausgewählt ist ein Paar, wenn es im Bereich nur diese beiden gibt.
3. **Auswählen:** was übernommen und was ignoriert wird. Nur Vermutetes (z. B. jeder Lüfter als Lüftung) ist nicht vorausgewählt.
4. **Nur Fehlendes:** je Element nur die fehlenden Pflichtangaben. Leer lassen geht; das Element bleibt und wird als Reparatur gemeldet.

Danach ist jedes Element ein Eintrag unter der Integration („Bereich · Name“) und lässt sich dort bearbeiten oder löschen. Neue legst du mit „Fenster hinzufügen“ usw. an.

## Quellen

| Quelle | Was übernommen wird |
|---|---|
| **HA HMIP Thermostate** | Fenster aus `window_list` bzw. `window_directions`, Bereich des Raums (auch weitere Bereiche), Verglasung (`null` = Raum bzw. global), Kontakte, Fensterantriebe und Rollläden (als Behang mit Verweis auf die Fenster); je Raum ein Element Heizen/Kühlen aus Heizart, Kühlen und Heizungsgruppe |
| **Entitäten je Bereich** | Kontakte (`binary_sensor` window/door/opening), Kombisensoren (z. B. Fenstergriff mit offen/gekippt/zu), Rollläden usw. (`cover` shutter/blind/shade/awning/curtain), Fensterantriebe (`cover` window). Kontakt und Rollladen desselben Fensters werden über ihre Namen zusammengefasst. Lüfter, Befeuchter und Thermostate nur als Vermutung. |
| **customize-Attribute** | `azimuth`, `tilt`, `glazing`, `width`, `height` an Kontakten und Rollläden; Namen in den Optionen einstellbar |
| **Angemeldete Integrationen** | Was andere Integrationen über `api.register_source()` anbieten, z. B. [Lüftungsknoten](https://github.com/themicro1/HA-Lueftungsknoten): je Knoten ein Element Lüftung mit Lüfter, Betriebsart und den Entitäten für Zustand, Stärke, Raumwerte, WRG und Störung. Neue Quellen sind eingeschaltet, bis du sie unter **Optionen → Einstellungen → Quellen** abschaltest. |

Ändert sich eine Quelle, werden **nur leere Felder** und Werte **derselben Quelle** von selbst übernommen. Alles andere erscheint als Reparatur „N neue Vorschläge“ und unter **Optionen → Neu einlesen**. Gelöschte Elemente und ignorierte Vorschläge kommen auf die Ignorierliste und kommen nicht wieder; unter **Optionen → Ignorierliste** lassen sie sich wieder zulassen.

Grundriss-Integrationen sind noch nicht angebunden. Andere Integrationen melden ihre Elemente selbst an (`api.register_source()`, siehe [docs/API.md](docs/API.md#offering-elements-register_source)); wie ein eingebauter Leser aussieht, steht in `custom_components/ha_room_properties/sources/base.py`.

## Sensor je Bereich

Für jeden Bereich mit Elementen gibt es einen Sensor, z. B. `sensor.raumeigenschaften_bad`. Zustand: Anzahl der Elemente. Attribute: die Elemente nach Art (`windows`, `shading`, `climate`, `ventilation`, …), mit aufgelösten Werten (z. B. U- und g-Wert). Die Attribute werden nicht im Recorder gespeichert.

```jinja
{{ state_attr('sensor.raumeigenschaften_bad', 'windows') | map(attribute='tilt') | list }}
```

## Für Entwickler

**API für fremde Entwickler und KIs:** [docs/API.md](docs/API.md) (englisch).

```python
from custom_components.ha_room_properties import api

if api.is_loaded(hass):
    for window in api.get_windows(hass, area_id="bad"):
        window.azimuth, window.tilt, window.u_value, window.covers, window.contacts_sash_tilted
    heating = api.get_climate(hass, area_id="bad")      # mit Gruppen und Haus
    own = api.get_elements(hass, "custom_rauchmelder")   # jede Eigenschaft
```

- Alle Funktionen gibt es auch als `async_get_…`. Rückgabe sind unveränderliche Dataclasses, Vorgaben und abgeleitete Werte sind aufgelöst.
- Änderungen: Dispatcher-Signal `api.SIGNAL_UPDATED` (`ha_room_properties_updated`) mit `Update(types, area_ids)`.
- `api.API_VERSION` steigt nur, wenn ein Feld seine Bedeutung ändert oder wegfällt.
- WebSocket: `ha_room_properties/list` (optional `element_type`, `area_id`), `ha_room_properties/types`, `ha_room_properties/subscribe`.
- Nutzer setzen `after_dependencies: ["ha_room_properties"]` in ihr Manifest und prüfen `is_loaded()`.

## Lizenz

GPL-3.0
