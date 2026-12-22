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

- **One source.** Other integrations only read. Room Properties reads entries of other integrations only to take values over, and never writes into them.
- **Nothing is overwritten silently.** What you entered or changed comes first. New or different values of a source come as suggestions.
- **Every value knows its source** (`user`, `import:<domain>`, `entity:<entity_id>`) and when it last changed (UTC).
- **Centrally defined properties.** Each kind of property is described once (fields, required values, defaults). Forms, questions, repairs and the interface are made from that. Own properties are defined in the options.

## Properties

Each can be switched on and off in the options under **Properties → Switch on and off**. Properties switched off keep their data.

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

**Thermostat:** if an area has only one heating, the room thermostat is used and not asked for. With two or more in the same area each needs its own; if it is missing, a repair is raised.

## Installation

1. HACS → Integrations → ⋮ → Custom repositories → `https://github.com/themicro1/HA-Room-Properties`, type Integration.
2. Install "Room Properties" and restart Home Assistant.
3. Settings → Devices & services → Add integration → **Room Properties**.

Minimum version: Home Assistant 2026.10.

## Setup

1. **Overview:** how many elements were found and where (HA HMIP Thermostate, entities), how many are incomplete and how many may be duplicates. Also the default glazing and the properties in use.
2. **Duplicates:** all possible duplicates on one page, with what each source knows. Only elements of different sources in the same area with a similar direction (±10°), tilt and name are asked about. A pair is preselected when the area holds only these two.
3. **Choose:** what to take and what to ignore. Mere guesses (e.g. every fan as ventilation) are not preselected.
4. **Only what is missing:** per element only the missing required values. You may leave them empty; the element stays and is reported as a repair.

Afterwards every element is an entry of the integration ("Area · Name") and can be changed or deleted there. New ones are added with "Add window" etc.

## Sources

| Source | Taken over |
|---|---|
| **HA HMIP Thermostate** | windows from `window_list` or `window_directions`, area of the room (also more areas), glazing (`null` = room or global), contacts, window openers and blinds (as shading pointing to the windows); per room one heating/cooling element from heating type, cooling and heating group |
| **Entities per area** | contacts (`binary_sensor` window/door/opening), combined sensors (e.g. a window handle with open/tilted/closed), blinds (`cover` shutter/blind/shade/awning/curtain), window openers (`cover` window). Contact and blind of the same window are joined by their names. Fans, humidifiers and thermostats only as guesses. |
| **customize attributes** | `azimuth`, `tilt`, `glazing`, `width`, `height` at contacts and blinds; names can be set in the options |
| **Registered integrations** | What other integrations offer through `api.register_source()`, e.g. [Lüftungsknoten](https://github.com/themicro1/HA-Lueftungsknoten): one ventilation element per node with fan, operating mode and the entities for state, strength, room values, heat recovery and fault. New sources are on until you switch them off under **Options → Settings → Sources**. |

When a source changes, **only empty fields** and values of **the same source** are taken over by themselves. Everything else shows up as the repair "N new suggestions" and under **Options → Read again**. Deleted elements and ignored suggestions go onto the ignore list and do not come back; **Options → Ignore list** allows them again.

Floor plan integrations are not read yet. Other integrations register their elements themselves (`api.register_source()`, see [docs/API.md](docs/API.md#offering-elements-register_source)); how a built-in reader looks is described in `custom_components/ha_room_properties/sources/base.py`.

## Sensor per area

Every area with elements gets a sensor, e.g. `sensor.room_properties_bath`. State: number of elements. Attributes: the elements by kind (`windows`, `shading`, `climate`, `ventilation`, …) with resolved values (e.g. U and g value). The attributes are not stored in the recorder.

## For developers

**API for other developers and AI agents:** [docs/API.md](docs/API.md).

```python
from custom_components.ha_room_properties import api

if api.is_loaded(hass):
    for window in api.get_windows(hass, area_id="bath"):
        window.azimuth, window.tilt, window.u_value, window.covers, window.contacts_sash_tilted
    heating = api.get_climate(hass, area_id="bath")    # with groups and the house
    own = api.get_elements(hass, "custom_smoke_detector")
```

- Every function also exists as `async_get_…`. Results are frozen dataclasses with defaults and derived values resolved.
- Changes: dispatcher signal `api.SIGNAL_UPDATED` (`ha_room_properties_updated`) with `Update(types, area_ids)`.
- `api.API_VERSION` is raised only when a field changes meaning or goes away.
- WebSocket: `ha_room_properties/list` (optional `element_type`, `area_id`), `ha_room_properties/types`, `ha_room_properties/subscribe`.
- Users put `after_dependencies: ["ha_room_properties"]` into their manifest and check `is_loaded()`.

## License

GPL-3.0
