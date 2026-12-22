<p align="center"><a href="README.md"><img src="docs/images/flags/de.svg" height="14" alt=""> Deutsch</a> · <a href="README.en.md"><img src="docs/images/flags/gb.svg" height="14" alt=""> English</a></p>

<h1 align="center">Room Properties</h1>

<p align="center"><b>One place for everything a room has for good: windows, shading, heating and cooling, ventilation and more.</b></p>

<p align="center">
<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=themicro1&repository=HA-Room-Properties&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open in HACS"></a>
<a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=ha_room_properties"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add the integration to Home Assistant"></a>
</p>

<p align="center"><sub>The second button works only once the integration is installed via HACS and Home Assistant has been restarted.</sub></p>

## Why

Home Assistant knows areas, but no windows, no kind of heating and no ventilation per room. Every integration that needs them asks for them itself, and the same windows end up in three places.

**Room Properties** keeps them in one place. Other integrations read them from there. When set up, it collects what already exists and asks only for what is still missing, whichever integration was set up first.

## Principles

- **One source.** Other integrations only read; they may offer their own elements as suggestions. Room Properties reads entries of other integrations only to take values over, and never writes into them.
- **Nothing is overwritten silently.** What you entered or changed comes first. New or different values of a source come as suggestions.
- **Every value knows its source** (`user`, `import:<domain>`, `entity:<entity_id>`) and when it last changed (UTC).
- **Centrally defined properties.** Each kind of property is described once (fields, required values, defaults). Forms, questions, repairs and the interface are made from that. Own properties are defined in the panel under **Properties**; check the [list of properties and values](docs/PROPERTIES.md) first whether it exists.

## Properties

In the panel under **Properties** you switch each one on or off with a tick and add own ones. Every property opens the same way with **Edit**: fields with kind, unit, range and allowed values, plus your **defaults** (e.g. glazing or tilt for windows). A default applies as long as nothing is entered at an element. Built-in fields are fixed; own properties can be changed completely or deleted. Properties switched off keep their data.

The **sources** are set during setup and later at the integration under **Configure**.

| Property | Main fields |
|---|---|
| **Window** (several per area) | kind (window, window/balcony door, roof window), direction, tilt, opening (turn, tilt, turn and tilt, sliding, fixed), glazing or own U/g value, size, sill height, frame share, "sun reaches the window", sensors by role (open in general, sash open, sash tilted, combined sensor), window openers |
| **Shading** | kind (roller shutter, venetian blind, external venetian blind, roller blind, pleated blind, awning, vertical awning, curtain, shutters), mounting, entity, **windows behind it (one or more)**, shading factor Fc |
| **Heating/cooling** | emitter (underfloor, radiator, ceiling, wall, infrared, fan coil, split indoor unit, air, stove), generator, function (heat, cool, both), thermostat, mode entity, response, power |
| **Ventilation** | system (central, decentral push-pull pair, decentral continuous, exhaust, supply), role of the air in the room, phase in the pair, fan entity, heat and moisture recovery, airflow |
| **Room data** (once per area) | usage, floor area, ceiling height, heated/temperate/unheated |
| **Room connection** | joins two or more areas: open (one air space, e.g. kitchen–dining–living), door, overflow opening; optional door contacts |
| **Air treatment** | dehumidifier, humidifier, purifier with entity and capacity |
| **Own** | any fields: number, text, yes/no, choice, entity/entities |

### Scope

Heating/cooling, ventilation and own properties apply to **one room**, **several rooms or floors** or **the whole house**. With "Belongs to" elements hang together, e.g. three indoor units on the outdoor unit of an air conditioner, or the supply and extract of the rooms on the central ventilation unit. With floors, all their areas count, also ones added later.

**Links from both sides:** every link between elements can be kept at both ends. At a window you choose "Shading in front", at the shading "Windows behind it". At a group you choose "Belong to this", at a single element "Belongs to". Own properties can have a field "Link to elements", which can be kept from the other side too. Sensors and openers are no elements of their own and are entered at the window.

**Thermostat:** if an area has only one heating, the room thermostat is used and not asked for. With two or more in the same area each needs its own; if it is missing, a repair is raised.

## Installation

1. HACS → Integrations → ⋮ → Custom repositories → `https://github.com/themicro1/HA-Room-Properties`, type Integration.
2. Install "Room Properties" and restart Home Assistant.
3. Settings → Devices & services → Add integration → **Room Properties**.

Minimum version: Home Assistant 2026.10.

## Setup

Setup only asks for the default glazing and the properties in use, and shows how much was found. Everything else happens in two places:

**Panel "Room properties"** in the sidebar (admins only):

- Rooms by floor on the left; per room windows, shading, heating/cooling, ventilation etc. as cards. **Edit** shows "Add"; a click on a card opens the form.
- **House and groups:** what applies to several rooms, floors or the whole house.
- **Suggestions:** what the sources found. **Take everything clear** takes new elements and clear duplicates in one click. Unclear duplicates, guesses and other values are decided one by one: take, merge or ignore.
- **Missing values** and **Ignored** (ignored things can be allowed again there).
- On a phone you pick the room and view from a list at the top.

**Room card for dashboards:** `type: custom:room-properties-card`, `area: bath` (optional `types: [window, climate]`, `title`). Everyone sees the properties of the room, admins get **Edit** with the same form as in the panel. The card is also offered in the card picker.

Missing values are reported as a repair; "Learn more" opens the panel at the right place. Elements live in the integration's own storage (`.storage/ha_room_properties.<entry_id>`), no longer as entries under the integration. Updating from 0.1 moves them over by itself.

Which properties and values exist and what they may hold: **[list of properties and values](docs/PROPERTIES.md)**.

## Sources

| Source | Taken over |
|---|---|
| **HA HMIP Thermostate** | windows from `window_list` or `window_directions`, area of the room (also more areas), glazing (`null` = room or global), contacts, window openers and blinds (as shading pointing to the windows); per room one heating/cooling element from heating type, cooling and heating group |
| **Entities per area** | contacts (`binary_sensor` window/door/opening), combined sensors (e.g. a window handle with open/tilted/closed), blinds (`cover` shutter/blind/shade/awning/curtain), window openers (`cover` window). Contact and blind of the same window are joined by their names. Fans, humidifiers and thermostats only as guesses. |
| **customize attributes** | `azimuth`, `tilt`, `glazing`, `width`, `height` at contacts and blinds; names can be set at the integration under Configure → Attribute names |
| **Registered integrations** | What other integrations offer through `api.register_source()`, e.g. [Lüftungsknoten](https://github.com/themicro1/HA-Lueftungsknoten): one ventilation element per node with fan, operating mode and the entities for state, strength, room values, heat recovery and fault. New sources are on until you switch them off at the integration under **Configure**. |

When a source changes, **only empty fields** and values of **the same source** are taken over by themselves. Everything else shows up in the panel under **Suggestions** (and as the repair "N new suggestions"). Deleted elements and ignored suggestions go onto the ignore list and do not come back; the panel's **Ignored** view allows them again.

Floor plan integrations are not read yet. Other integrations register their elements themselves (`api.register_source()`, see [docs/API.md](docs/API.md#offering-elements-register_source)); how a built-in reader looks is described in `custom_components/ha_room_properties/sources/base.py`.

## Sensor per area

Every area with elements gets a sensor, e.g. `sensor.room_properties_bath`, on a device of its own in the area. State: what the room has, as text, e.g. "2× Window, 1× Shading". The link at the device opens the panel at this room, ready to edit (admins only). Attributes: `count` (number of elements), the elements by kind (`windows`, `shading`, `climate`, `ventilation`, …) with resolved values (e.g. U and g value). The attributes are not stored in the recorder.

## For developers

**API for other developers and AI agents:** [docs/API.md](docs/API.md). All names and allowed values: [docs/PROPERTIES.md](docs/PROPERTIES.md).

The easiest way is to ask **by name**, in your own words. Unknown names are no error; they come back as "unknown":

```python
from custom_components.ha_room_properties import api

if api.is_loaded(hass):
    for window in api.query(hass, "window", ["direction", "tilt", "shutter"], area_id="bath"):
        window["direction"], window["tilt"], window["shutter"]
        window["tilt sensor"]          # () if none entered, api.UNKNOWN if nobody knows the name
    api.get_value(hass, window.id, "opening contact")
    api.register_aliases(hass, "window", {"reed": "contacts_open"})   # your own names
```

- Names are resolved through an **"also called" table** (direction → `azimuth`, opening contact → `contacts_open` …). Integrations can register their own names. A renamed field keeps its old name as an alias, so asking by name keeps working across versions.
- Changes: `api.async_subscribe(hass, callback, types=["window"])` reports only changes of the named properties (names or aliases); without `types` all of them. Underneath is the dispatcher signal `api.SIGNAL_UPDATED` with `Update(types, area_ids)`.
- Two versions: `api.API_VERSION_CURRENT` is raised for every new or changed function, `api.API_VERSION_COMPATIBLE` only for breaking changes (something goes away or behaves differently). Consumers warn when current differs (on first start, then once a day) and, when compatible differs, also fall back to their stored values instead of failing. `api.check_version()` helps; a test makes sure the versions are raised on changes. The old typed functions (`get_windows()` etc.) and the WebSocket command `list` are gone since 0.2.0.
- WebSocket: `ha_room_properties/query` (by name), `types`, `aliases`, `subscribe` (optionally with `types`).
- Consumers put `after_dependencies: ["ha_room_properties"]` into their manifest, check `is_loaded()` and handle "unknown".

## License

GPL-3.0
