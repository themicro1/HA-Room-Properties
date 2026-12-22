# Room Properties – API for developers and AI agents

This document is the contract for anyone who wants to **read** room properties
(windows, shading, heating/cooling, ventilation, room data, connections, air
treatment, user-defined properties) from the Home Assistant integration
`ha_room_properties`. It is written so that both people and AI coding agents
can build a consumer from it without reading the source.

Language of all keys and values: English. Display names are translated in the
UI only.

## TL;DR

```python
from custom_components.ha_room_properties import api   # only this module is public

if api.is_loaded(hass):                       # always check first
    # By name, in your own words; unknown names come back as api.UNKNOWN, never raise
    for w in api.query(hass, "window", ["direction", "tilt", "shutter"], area_id="bath"):
        w["direction"], w["tilt"], w["shutter"], w.unknown, w.missing
    windows = api.get_windows(hass, area_id="bath")        # list[api.Window]
    heating = api.get_climate(hass, area_id="bath")        # incl. group/house elements
    anything = api.get_elements(hass, "custom_smoke_detector")
async_dispatcher_connect(hass, api.SIGNAL_UPDATED, on_update)  # Update(types, area_ids)
```

- **Read only.** Never write into the config entry or the storage
  (`.storage/ha_room_properties.<entry_id>`) of `ha_room_properties`. Users
  change data in its panel or room card; sources are read by the integration
  itself.
- **Ask by name, expect "unknown".** Names you ask for are resolved through
  the "also called" table; a name nobody knows gives `api.UNKNOWN` (falsy),
  an unknown type or element an empty result. Nothing raises. Your code must
  handle `UNKNOWN`, `None` (known, not entered) and empty tuples.
- All names, units and allowed values: [PROPERTIES.md](PROPERTIES.md).
- Put `"after_dependencies": ["ha_room_properties"]` into your `manifest.json`
  so you are set up after it when both exist. Do **not** make it a hard
  `dependency`: your integration must work without it.
- Check `api.API_VERSION >= 1`. It is raised only when a field changes meaning
  or disappears. New fields and new types do not raise it.
- Without Python: use the **sensor per area** (templates) or the **WebSocket**
  commands (cards, external tools).

## Concepts

| Term | Meaning |
|---|---|
| Area | A Home Assistant area (`area_id`). Room Properties never uses room names as keys. |
| Property type | A kind of property, e.g. `window`. Defined once, centrally, with its fields. Users can switch types off and define their own (`custom_*`). |
| Element | One instance of a type, e.g. one window. Has a fixed `id` (uuid4 hex) that never changes. |
| Scope | `room` (exactly one area), `group` (several areas and/or floors), `central` (the whole house). |
| Parent | `parent_id` links an element to a superior one of the same type, e.g. a split indoor unit to its outdoor unit, a room's air terminal to the central ventilation unit. |

**Area resolution.** In every result, `area_ids` are the areas an element
*serves*: for `room` its area, for `group` its areas plus all areas of its
floors (also areas added later), for `central` all areas. A query with
`area_id=X` returns `room` elements of X and, unless `include_shared=False`,
all `group`/`central` elements serving X.

**Resolved values.** Results contain defaults and derived values, e.g. U and g
value of a glazing key, `kind` of a window from its tilt, `openable` from
`opening`, `response` of a heating from its emitter.

**Incomplete elements.** Elements may lack required values (the user is told
via a repair). They are still returned, with `complete=False`. Consumers should
skip or handle them, e.g. a window without `azimuth`.

## Python API

All functions are `@callback` (call from the event loop, no `await`); each also
exists as `async_get_…` with the same arguments.

| Function | Returns |
|---|---|
| `is_loaded(hass)` | `True` if the integration is set up and running |
| `get_windows(hass, *, area_id=None)` | `list[Window]` |
| `get_shading(hass, *, area_id=None)` | `list[Shading]` |
| `get_climate(hass, *, area_id=None, include_shared=True)` | `list[Climate]` |
| `get_ventilation(hass, *, area_id=None, include_shared=True)` | `list[Ventilation]` |
| `get_elements(hass, type_key=None, *, area_id=None, include_shared=True)` | `list[Element]`, any type incl. `room`, `connection`, `air_treatment`, `custom_*` |
| `get_types(hass)` | the enabled types with their fields (see `types` below) |

When not loaded, every getter returns `[]`. Results are frozen dataclasses with
`as_dict()`; sorted by title.

### `Window`

| Attribute | Type | Notes |
|---|---|---|
| `id`, `area_id`, `name`, `title` | str | `title` = "Area · Name" |
| `kind` | str | `window`, `door` (window/balcony door), `roof_window` |
| `azimuth` | float or None | degrees, 0 = north, clockwise; None = incomplete |
| `tilt` | float | against the horizontal, 90 = vertical |
| `opening` | str or None | `turn`, `tilt`, `turn_tilt`, `sliding`, `fixed`, `other` |
| `openable` | bool | False for `fixed` |
| `glazing` | str | key of the table below, or `custom` |
| `u_value`, `g_value` | float | from the table, or own values for `custom` |
| `width_m`, `height_m`, `sill_height_m` | float or None | opening size, sill height |
| `frame_ratio` | float or None | 0–1; 0.3 if size known and nothing set |
| `area_m2`, `glass_area_m2` | property | from size and frame ratio |
| `sun` | bool | False: no direct sun (basement, built over, shaded) |
| `contacts` | tuple[str] | all sensors below, de-duplicated |
| `contacts_open` | tuple[str] | `binary_sensor`, "open" in general |
| `contacts_sash_open` | tuple[str] | `binary_sensor`, sash opened |
| `contacts_sash_tilted` | tuple[str] | `binary_sensor`, sash tilted |
| `contacts_combined` | tuple[str] | one sensor for open/tilted/closed (e.g. window handle; `sensor` or `binary_sensor`) |
| `actuators` | tuple[str] | `cover` with device class `window` (window openers) |
| `covers` | tuple[str] | `cover` entities of the shading in front of it |
| `shading_ids` | tuple[str] | ids of those shading elements |
| `notes`, `complete`, `changed` | | `changed`: last change, ISO 8601 UTC |

Glazing table (U in W/(m²·K), g):

| Key | U | g |
|---|---|---|
| `single` | 5.8 | 0.85 |
| `box_window` | 2.5 | 0.75 |
| `old_double` | 2.8 | 0.75 |
| `double` (default) | 1.1 | 0.60 |
| `triple` | 0.6 | 0.50 |
| `solar_double` | 1.1 | 0.35 |
| `solar_triple` | 0.6 | 0.30 |

### `Shading`

`id`, `area_id`, `name`, `title`, `kind` (`roller_shutter`, `venetian_blind`,
`raffstore`, `roller_blind`, `pleated_blind`, `awning`, `vertical_awning`,
`curtain`, `shutters`, `other`), `mounting` (`external`, `internal`,
`integrated`), `cover_entity`, `window_ids` (one shading can cover **several**
windows), `shading_factor` (Fc, 0–1), `notes`, `complete`, `changed`.

### `Climate`

`id`, `scope`, `area_ids`, `floor_ids`, `parent_id`, `name`, `title`,
`emitter`, `generator`, `function` (`heat`, `cool`, `both`; properties
`heats`, `cools`), `climate_entity`, `mode_entity`, `response` (`slow`,
`medium`, `fast`), `power_kw`, `notes`, `complete`, `changed`.

**Thermostat rule:** if an area has exactly one `room` climate element without
its own `climate_entity`, the API returns the single `climate` entity of that
area. With two or more in one area each must name its own; otherwise
`climate_entity` is None and the element is incomplete.

### `Ventilation`

`id`, `scope`, `area_ids`, `floor_ids`, `parent_id`, `name`, `title`,
`system` (`central`, `decentral_pushpull`, `decentral_continuous`, `exhaust`,
`supply`, `other`), `air_role` (`supply`, `extract`, `overflow`, `both`),
`phase` (`a`/`b`: push-pull units of the same phase run together, the other
phase opposite), `fan_entity`, `mode_entity`, `heat_recovery`,
`heat_recovery_efficiency` (%), `moisture_recovery`, `airflow_m3h`,
`airflow_max_m3h`, `notes`, `complete`, `changed`.

### `Element` (any type)

`id`, `type`, `scope`, `area_ids`, `floor_ids`, `parent_id`, `name`, `title`,
`notes`, `attributes` (all fields of the type, resolved), `complete`,
`changed`. Fields of user-defined types have slug keys made from their label
(e.g. label "Geprüft am" → `geprueft_am`); use `get_types()` to discover them.

### Changes

```python
from homeassistant.helpers.dispatcher import async_dispatcher_connect

@callback
def on_update(update: api.Update) -> None:
    # update.types: frozenset[str], update.area_ids: frozenset[str]
    if "window" in update.types and my_area in update.area_ids:
        recalculate()

entry.async_on_unload(async_dispatcher_connect(hass, api.SIGNAL_UPDATED, on_update))
```

Also listen to `SIGNAL_CONFIG_ENTRY_CHANGED` (from `homeassistant.config_entries`)
for domain `ha_room_properties` to notice when it is loaded, unloaded or
removed, and fall back to your own data then.

### Recommended consumer pattern

1. Keep your own data as a fallback. Do not delete it when Room Properties
   appears.
2. If `api.is_loaded(hass)`: read from the API and show "managed in Room
   Properties" in your own editor.
3. While Room Properties is configured but not loaded yet (startup), use the
   last values you received (cache them in your own `Store`).
4. If it is removed, offer the user (repair) to take the last values over.
   Never overwrite silently.

HA HMIP Thermostate (`custom_components/ha_hmip_thermostate/room_properties.py`)
implements exactly this and is a working reference.

## Abfrage nach Namen / Query by name

The names are the contract, not the Python classes. Ask for the values you
need, under the names you use, and get them back under those names.

```python
found = api.query(
    hass,
    "Fenster",                                   # type by key or alias: window, fenster, roof_window …
    ["Himmelsrichtung", "Neigung", "Rollladen", "Kippsensor", "Rahmenfarbe"],
    area_id="bath",                              # optional; element_id=… for one element
)
w = found[0]                                     # api.Result
w["Himmelsrichtung"]   # 181.0              (resolved to azimuth)
w["Rollladen"]         # ("cover.bath_shutter",)  (resolved to covers)
w["Kippsensor"]        # ()                 known, nothing entered → in w.missing
w["Rahmenfarbe"]       # api.UNKNOWN        nobody knows the name → in w.unknown
w.resolved             # {"Himmelsrichtung": "azimuth", "Rollladen": "covers", "Kippsensor": "contacts_sash_tilted"}
w.known("Rahmenfarbe") # False
api.query(hass, "window")          # all values of every window, by API name
api.get_value(hass, w.id, "Öffnungskontakt")    # one value, UNKNOWN if element or name unknown
```

**Resolution order:** API field name → names registered at runtime →
built-in "also called" table → `UNKNOWN`. Names are compared after
normalizing: case-insensitive, `ä ö ü ß` as `ae oe ue ss`, everything that is
not a letter or digit as `_` ("Öffnungs-Kontakt" = `oeffnungs_kontakt`).

**Your own names:** `api.register_aliases(hass, "window", {"Aufzumelder": "contacts_open"})`.
Registered names win over the built-in table, never over field names. Call it
in your `async_setup_entry`; nothing is stored.

**Version safety:** a field that is renamed keeps its old name as an alias,
so queries by name keep working. New fields and types never break a query.

**`Result`:** `id`, `type`, `title`, `area_ids`, `values` (asked name →
value), `unknown`, `missing`, `resolved`, `get(name, default)`, `known(name)`,
`as_dict()` (`UNKNOWN` becomes `null`, see `unknown`).

## Field reference of the built-in types

The full list with labels, units, allowed values and aliases is
[PROPERTIES.md](PROPERTIES.md), generated from the type definitions.
`entities` fields hold lists of entity ids, `elements` fields lists of
element ids.

### `window`

Cardinality: `multiple` per area · scopes: `room`

| Field | Kind | Unit / values | Required | Default |
|---|---|---|---|---|
| `kind` | select | `window`, `door`, `roof_window` | no |  |
| `azimuth` | number | ° | yes |  |
| `tilt` | number | ° | yes | `90.0` |
| `opening` | select | `turn`, `tilt`, `turn_tilt`, `sliding`, `fixed`, `other` | no |  |
| `glazing` | select | `single`, `box_window`, `old_double`, `double`, `triple`, `solar_double`, `solar_triple`, `custom` | yes | global glazing |
| `u_value` | number | W/(m²·K) | if `glazing` = `custom` |  |
| `g_value` | number |  | if `glazing` = `custom` |  |
| `width_m` | number | m | no |  |
| `height_m` | number | m | no |  |
| `sill_height_m` | number | m | no |  |
| `frame_ratio` | number |  | no |  |
| `sun` | bool |  | no | `True` |
| `contacts_open` | entities | domains: binary_sensor | no |  |
| `contacts_sash_open` | entities | domains: binary_sensor | no |  |
| `contacts_sash_tilted` | entities | domains: binary_sensor | no |  |
| `contacts_combined` | entities | domains: sensor, binary_sensor | no |  |
| `actuators` | entities | domains: cover | no |  |

### `shading`

Cardinality: `multiple` per area · scopes: `room`

| Field | Kind | Unit / values | Required | Default |
|---|---|---|---|---|
| `kind` | select | `roller_shutter`, `venetian_blind`, `raffstore`, `roller_blind`, `pleated_blind`, `awning`, `vertical_awning`, `curtain`, `shutters`, `other` | yes | `roller_shutter` |
| `mounting` | select | `external`, `internal`, `integrated` | no |  |
| `cover_entity` | entity | domains: cover | no |  |
| `window_ids` | elements |  | no |  |
| `shading_factor` | number |  | no |  |

### `climate`

Cardinality: `multiple` per area · scopes: `room`, `group`, `central`

| Field | Kind | Unit / values | Required | Default |
|---|---|---|---|---|
| `emitter` | select | `underfloor`, `radiator`, `ceiling`, `wall`, `infrared`, `fan_coil`, `split`, `air`, `stove`, `other` | in scope `room` |  |
| `generator` | select | `heat_pump_air`, `heat_pump_ground`, `heat_pump_water`, `gas`, `oil`, `pellet`, `wood`, `district`, `electric`, `solar_thermal`, `other` | no |  |
| `function` | select | `heat`, `cool`, `both` | yes | `heat` |
| `climate_entity` | entity | domains: climate | no |  |
| `mode_entity` | entity | domains: select, input_select, switch, input_boolean, climate | no |  |
| `response` | select | `slow`, `medium`, `fast` | no |  |
| `power_kw` | number | kW | no |  |

### `ventilation`

Cardinality: `multiple` per area · scopes: `room`, `group`, `central`

| Field | Kind | Unit / values | Required | Default |
|---|---|---|---|---|
| `system` | select | `central`, `decentral_pushpull`, `decentral_continuous`, `exhaust`, `supply`, `other` | yes |  |
| `air_role` | select | `supply`, `extract`, `overflow`, `both` | no |  |
| `phase` | select | `a`, `b` | no |  |
| `fan_entity` | entity | domains: fan, select, number, switch, climate | no |  |
| `mode_entity` | entity | domains: select, input_select, fan | no |  |
| `heat_recovery` | bool |  | no |  |
| `heat_recovery_efficiency` | number | % | no |  |
| `moisture_recovery` | bool |  | no |  |
| `airflow_m3h` | number | m³/h | no |  |
| `airflow_max_m3h` | number | m³/h | no |  |

### `room`

Cardinality: `single` per area · scopes: `room`

| Field | Kind | Unit / values | Required | Default |
|---|---|---|---|---|
| `usage` | select | `living`, `dining`, `kitchen`, `bedroom`, `children`, `bath`, `toilet`, `office`, `hallway`, `stairs`, `storage`, `utility`, `technical`, `basement`, `garage`, `other` | no |  |
| `floor_area_m2` | number | m² | no |  |
| `ceiling_height_m` | number | m | no |  |
| `conditioned` | select | `heated`, `temperate`, `unheated` | no | `heated` |

### `connection`

Cardinality: `multiple` per area · scopes: `group` · at least 2 areas

| Field | Kind | Unit / values | Required | Default |
|---|---|---|---|---|
| `kind` | select | `open`, `door`, `overflow` | yes | `door` |
| `contacts` | entities | domains: binary_sensor | no |  |

### `air_treatment`

Cardinality: `multiple` per area · scopes: `room`, `group`

| Field | Kind | Unit / values | Required | Default |
|---|---|---|---|---|
| `device` | select | `dehumidifier`, `humidifier`, `purifier`, `other` | yes |  |
| `entity` | entity | domains: humidifier, fan, switch, climate | no |  |
| `capacity_l_day` | number | l/d | no |  |
| `airflow_m3h` | number | m³/h | no |  |

## Sensor per area (templates, no Python)

Every area with at least one element has a sensor (entity id e.g.
`sensor.raumeigenschaften_bad` in a German, `sensor.room_properties_bath` in an
English installation; find it by attribute `area_id`).

- State: number of elements serving the area (incl. group and house).
- Attributes: `area_id` and one list per type: `windows`, `shading`,
  `climate`, `ventilation`, `room`, `connections`, `air_treatment`,
  `custom_*`; each item is the `as_dict()` of the result above.
- The attributes are excluded from the recorder.

```jinja
{% set s = states.sensor | selectattr('attributes.area_id', 'eq', area_id('Bad')) | first %}
{{ s.attributes.windows | selectattr('tilt', 'lt', 75) | map(attribute='u_value') | list }}
```

## WebSocket

| Command | Arguments | Result |
|---|---|---|
| `ha_room_properties/list` | `element_type` (optional), `area_id` (optional) | `{"api_version": 1, "elements": [ … ]}` |
| `ha_room_properties/types` | – | `{"api_version": 1, "types": [ … ]}` |
| `ha_room_properties/query` | `element_type`, `fields`, `area_id`, `element_id`, `include_shared` (all optional) | `{"api_version": 1, "element_type": "window", "elements": [Result.as_dict(), …]}` |
| `ha_room_properties/aliases` | – | the "also called" table: `types`, `fields`, `registered` |
| `ha_room_properties/subscribe` | – | events `{"types": [...], "area_ids": [...]}` on every change, `{"suggestions": true}` when sources were read again |

The `ha_room_properties/panel/*` commands belong to the panel and the room
card. They are internal and may change.

```json
{"id": 8, "type": "ha_room_properties/query", "element_type": "Rollladen", "fields": ["Fenster", "Antrieb", "Farbe"]}
```

```json
{"id": 8, "type": "result", "success": true, "result": {"api_version": 1, "element_type": "shading", "elements": [
  {"id": "9c1e…", "type": "shading", "title": "Bath · Shutter", "area_ids": ["bath"],
   "values": {"Fenster": ["3f2a…"], "Antrieb": "cover.bath_shutter", "Farbe": null},
   "unknown": ["Farbe"], "missing": [], "resolved": {"Fenster": "window_ids", "Antrieb": "cover_entity"}}]}}
```

```json
{"id": 7, "type": "ha_room_properties/list", "element_type": "window", "area_id": "bath"}
```

```json
{"id": 7, "type": "result", "success": true, "result": {"api_version": 1, "elements": [
  {"id": "3f2a…", "type": "window", "area_id": "bath", "name": "Roof window", "title": "Bath · Roof window",
   "kind": "roof_window", "azimuth": 181.0, "tilt": 26.0, "opening": "turn_tilt", "openable": true,
   "glazing": "triple", "u_value": 0.6, "g_value": 0.5, "width_m": 0.78, "height_m": 1.18,
   "sill_height_m": null, "frame_ratio": 0.3, "sun": true,
   "contacts": ["binary_sensor.bath_roof_window"], "contacts_open": ["binary_sensor.bath_roof_window"],
   "contacts_sash_open": [], "contacts_sash_tilted": [], "contacts_combined": [], "actuators": [],
   "covers": ["cover.bath_roof_window_shutter"], "shading_ids": ["9c1e…"],
   "notes": null, "complete": true, "changed": "2026-12-21T12:00:00+00:00"}]}}
```

## Notes for AI agents

- Import only `custom_components.ha_room_properties.api`. Everything else is
  internal and may change without notice.
- Never assume a type is enabled: `get_types()` lists the enabled ones;
  disabled types return no elements.
- Keys are stable English identifiers; do not translate or rename them.
  When you ask by name, any alias from [PROPERTIES.md](PROPERTIES.md) works.
- Unknown is soft: handle `api.UNKNOWN` / `"unknown"` lists instead of
  expecting exceptions; degrade gracefully when a value is missing.
- Angles: `azimuth` 0–359.9 clockwise from north; `tilt` 0 = horizontal,
  90 = vertical. Lengths in m, areas in m², power in kW, airflow in m³/h,
  efficiency in %.
- `id`s are stable; titles and names are not (users rename areas and elements).
- Treat `complete=False` elements as possibly missing required values.
- Do not write test data with real names of people or rooms of a user's home.
