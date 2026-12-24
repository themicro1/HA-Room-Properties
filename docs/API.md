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
    heating = api.query(hass, "Heizung", ["Thermostat", "Wärmeübergabe"], area_id="bath")  # incl. group/house
    own = api.query(hass, "custom_smoke_detector")        # all values of an own type
unsub = api.async_subscribe(hass, on_update, types=["window"])  # only window changes
```

- **Read only.** Never write into the config entry or the storage
  (`.storage/ha_room_properties.<entry_id>`) of `ha_room_properties`. Users
  change data in its panel or room card; sources are read by the integration
  itself. An integration that knows elements itself may **offer** them with
  `register_source()`; Room Properties merges them, you never write
  directly (see [Offering elements](#offering-elements-register_source)).
- **Ask by name, expect "unknown".** Names you ask for are resolved through
  the "also called" table; a name nobody knows gives `api.UNKNOWN` (falsy),
  an unknown type or element an empty result. Nothing raises. Your code must
  handle `UNKNOWN`, `None` (known, not entered) and empty tuples.
- All names, units and allowed values: [PROPERTIES.md](PROPERTIES.md).
- Put `"after_dependencies": ["ha_room_properties"]` into your `manifest.json`
  so you are set up after it when both exist. Do **not** make it a hard
  `dependency`: your integration must work without it.
- **Two versions.** `api.API_VERSION_CURRENT` is raised for every new or
  changed function, also for optional extensions. `api.API_VERSION_COMPATIBLE`
  is raised only for breaking changes (something goes away or behaves
  differently). See [Versions](#versions). Version 2 (0.2.0) removed the typed
  getters of version 1; ask by name instead. Current 3 (0.3.0) added
  `async_subscribe()` and `types` for the WebSocket `subscribe`; compatible
  stays 2.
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

| Function | Returns |
|---|---|
| `is_loaded(hass)` | `True` if the integration is set up and running |
| `query(hass, element_type=None, fields=None, *, area_id=None, element_id=None, include_shared=True)` | `list[Result]`, see [Query by name](#abfrage-nach-namen--query-by-name); `fields=None` gives all values |
| `async_query(…)` | the same, as a coroutine |
| `async_subscribe(hass, on_update, types=None)` | calls `on_update(Update)` on changes of these types (names or aliases; all without `types`); returns the unsubscribe. Since API 3 |
| `get_value(hass, element_id, name)` | one value, or `UNKNOWN` |
| `register_aliases(hass, element_type, {your_name: api_name})` | adds your own names |
| `resolve_type(hass, name)` | the type key of a name (`"Rollladen"` → `"shading"`), or None |
| `normalize(name)` | a name as it is compared |
| `check_version(current, compatible)` | `"ok"`, `"newer"` or `"incompatible"`, see [Versions](#versions) |
| `get_types(hass)` | the enabled types with their fields (names, kinds, units, options) |
| `register_source(hass, key, name, get_elements)` | offer your own elements, see [Offering elements](#offering-elements-register_source); returns the unregister callable |
| `source_changed(hass, key)` | tell Room Properties that your elements changed |

`query`, `get_value`, `get_types` and `is_loaded` are `@callback` (call from
the event loop, no `await`). When not loaded, `query` returns `[]` and
`get_value` returns `UNKNOWN`. Results are sorted by title.

## Values by type

The names below are the API names; every alias in
[PROPERTIES.md](PROPERTIES.md) works as well. Lists of entities are tuples in
Python and lists in JSON.

### `window`

| Name | Type | Notes |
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
| `area_m2`, `glass_area_m2` | float or None | derived from size and frame ratio |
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

### `shading`

`id`, `area_id`, `name`, `title`, `kind` (`roller_shutter`, `venetian_blind`,
`raffstore`, `roller_blind`, `pleated_blind`, `awning`, `vertical_awning`,
`curtain`, `shutters`, `other`), `mounting` (`external`, `internal`,
`integrated`), `cover_entity`, `window_ids` (one shading can cover **several**
windows), `shading_factor` (Fc, 0–1), `notes`, `complete`, `changed`.

### `climate`

`id`, `scope`, `area_ids`, `floor_ids`, `parent_id`, `name`, `title`,
`emitter`, `generator`, `function` (`heat`, `cool`, `both`; derived
`heats`, `cools`), `climate_entity`, `mode_entity`, `response` (`slow`,
`medium`, `fast`), `power_kw`, `notes`, `complete`, `changed`.

**Thermostat rule:** if an area has exactly one `room` climate element without
its own `climate_entity`, the query returns the single `climate` entity of that
area. With two or more in one area each must name its own; otherwise
`climate_entity` is None and the element is incomplete.

### `ventilation`

`id`, `scope`, `area_ids`, `floor_ids`, `parent_id`, `name`, `title`,
`system` (`central`, `decentral_pushpull`, `decentral_continuous`, `exhaust`,
`supply`, `other`), `air_role` (`supply`, `extract`, `overflow`, `both`),
`phase` (`a`/`b`: push-pull units of the same phase run together, the other
phase opposite), `fan_entity`, `mode_entity`, `heat_recovery`,
`heat_recovery_efficiency` (%), `moisture_recovery`, `airflow_m3h`,
`airflow_max_m3h`, `notes`, `complete`, `changed`.

Where the unit shows what it does and measures (entity ids, all optional):
`state_entity` (Zustand: what runs now), `strength_entity` (Stärke: current
strength, %), `temperature_entity` and `humidity_entity` (Raumtemperatur,
Raumfeuchte: room values the unit measures), `co2_entity`,
`heat_recovery_entity` (measured heat recovery, %), `problem_entity`
(Störung: `binary_sensor`, on = fault), `room_logic_entity` (Raumlogik: what
the unit's own room automation does).

### Other and own types

`id`, `type`, `scope`, `area_ids`, `floor_ids`, `parent_id`, `name`, `title`,
`notes`, `complete`, `changed`, and every field of the type, resolved. Fields
of user-defined types have slug keys made from their label (e.g. label
"Geprüft am" → `geprueft_am`), so asking for "Geprüft am" finds them; use
`get_types()` to discover them.

### Changes

```python
@callback
def on_update(update: api.Update) -> None:
    # update.types: frozenset[str], update.area_ids: frozenset[str]
    if my_area in update.area_ids:
        recalculate()

# Only the types you use: an integration without windows is not woken for them.
# Names and aliases work as in query(); unknown names are left out.
entry.async_on_unload(api.async_subscribe(hass, on_update, types=["window", "shading"]))
```

Changes arrive no matter where they were made: in the panel, on a room card,
or in a source such as HA HMIP Thermostate (a window added there is taken over
and then reported here). `api.SIGNAL_UPDATED` is the dispatcher signal
underneath, for every change.

Also listen to `SIGNAL_CONFIG_ENTRY_CHANGED` (from `homeassistant.config_entries`)
for domain `ha_room_properties` to notice when it is loaded, unloaded or
removed, and fall back to your own data then.

### Recommended consumer pattern

1. Keep your own data as a fallback. Do not delete it when Room Properties
   appears.
2. If `api.is_loaded(hass)`: ask by name with `api.query()` and show "managed
   in Room Properties" in your own editor. Treat `UNKNOWN`, `None` and empty
   lists as "not known here" and fall back to your own value.
3. While Room Properties is configured but not loaded yet (startup), use the
   last values you received (cache them in your own `Store`).
4. If it is removed, offer the user (repair) to take the last values over.
   Never overwrite silently.



## Offering elements (`register_source`)

An integration that knows elements of rooms (e.g. ventilation units it
controls) offers them instead of writing anything:

```python
from custom_components.ha_room_properties import api

def elements(hass) -> list[api.SourceElement]:
    return [
        api.SourceElement(
            key="90:64:9b:00:00:01",            # stable within your source
            type="ventilation",
            area_ids=("bath",),
            name="Bath fan",
            values={"system": "decentral_pushpull", "fan_entity": "fan.bath",
                    "humidity_entity": "sensor.bath_humidity"},
            members=("fan.bath",),               # parts: no elements of their own
        )
    ]

remove = api.register_source(hass, "my_domain", "My integration", elements)
entry.async_on_unload(remove)
api.source_changed(hass, "my_domain")          # after your data changed
```

- `key` of the source: usually your domain, without `:`. Each element's source
  key becomes `<source>:<element key>`.
- `type` and the names in `values` are resolved like the names of `query()`:
  API name, "also called" name or a name added with `register_aliases()`
  (`"Lüftung"`, `{"Raumfeuchte": …}` work). Names nobody knows and unknown
  types are dropped silently (debug log). `None` = not known.
- Merged like the built-in sources: a clear new element (`certain`, exactly
  one area, no possible duplicate) is **taken directly** while the user's
  setting "Take clear findings without asking" is on (default); otherwise it
  is a **suggestion** the user takes in the panel. An element with the same identity (e.g. the same
  `fan_entity`) is linked and its empty fields are filled; values the user
  entered are never changed.
- `confidence`: `certain` (default), `likely` or `guess`.
- Works before Room Properties is set up. `get_elements` is called from the
  event loop on every scan; keep it fast and do not raise.
- Sources registered later are on until the user switches them off at the
  integration under Configure → Sources.

## Versions

| Constant | Raised when | What a consumer does when it differs from what it was built for |
|---|---|---|
| `API_VERSION_CURRENT` | anything new or changed, also optional extensions (a new function, a new optional argument, a new WebSocket key) | **warn**, keep working |
| `API_VERSION_COMPATIBLE` | something goes away or behaves differently | **warn** and **work with your stored values** instead of failing |

Warn on the first start and then once a day, never more often. A consumer
must never stop working because of a version difference.

```python
from datetime import timedelta
from homeassistant.helpers.event import async_track_time_interval

BUILT_FOR_CURRENT = 5      # the versions you tested against
BUILT_FOR_COMPATIBLE = 3

def _check(hass) -> str:
    try:
        from custom_components.ha_room_properties import api
        if not api.is_loaded(hass):
            return "absent"
        return api.check_version(BUILT_FOR_CURRENT, BUILT_FOR_COMPATIBLE)
    except Exception:                      # import or anything else: treat as incompatible
        return "incompatible"

async def async_setup_entry(hass, entry):
    def warn(_now=None):
        state = _check(hass)
        if state in ("newer", "incompatible"):
            _LOGGER.warning("Room Properties API differs (%s), built for %s/%s", state,
                            BUILT_FOR_CURRENT, BUILT_FOR_COMPATIBLE)
            # optionally a repair issue for the user
    warn()                                                   # first start
    entry.async_on_unload(async_track_time_interval(hass, warn, timedelta(days=1)))

def windows(hass):
    if _check(hass) in ("ok", "newer"):
        found = api.query(hass, "window", ["azimuth", "tilt", "covers"])
        cache.save(found)                  # your own Store
        return found
    return cache.last()                    # incompatible or absent: stored values
```

`api.check_version(current, compatible)` returns `"ok"`, `"newer"` or
`"incompatible"`. Every WebSocket result carries `api_version` (current) and
`api_compatible`; `ha_room_properties/version` returns both.

History: current 2 / compatible 2: query by name. Current 3: `register_source()`,
`source_changed()`, `SourceElement` and the entity fields of `ventilation`
(`state_entity` … `room_logic_entity`), `async_subscribe()` and `types` for the WebSocket
`subscribe`; nothing breaking, compatible stays 2. Current 4 / compatible 3: the state of the sensor per area is
now a text, the number moved to the attribute `count` (breaking for templates
that used the state as a number); the sensor sits on a device per area. Current 5: new values of `climate.generator`
(`heat_pump_air_air`, `chp`, `hybrid`); `heat_pump_air` means air-to-water.

The rules are checked by a test: `tests/api_contract.json` records the public
functions and WebSocket commands. A change without raising the right version
fails the tests.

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
| `state_entity` | entity | domains: sensor, select, input_select | no |  |
| `strength_entity` | entity | domains: sensor, number | no |  |
| `temperature_entity` | entity | domains: sensor (temperature) | no |  |
| `humidity_entity` | entity | domains: sensor (humidity) | no |  |
| `co2_entity` | entity | domains: sensor (carbon_dioxide) | no |  |
| `heat_recovery_entity` | entity | domains: sensor | no |  |
| `problem_entity` | entity | domains: binary_sensor | no |  |
| `room_logic_entity` | entity | domains: sensor | no |  |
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

Every area with at least one element has a sensor on a device of its own
(entity id e.g. `sensor.raumeigenschaften_bad` in a German,
`sensor.room_properties_bath` in an English installation; find it by
attribute `area_id`). The device sits in the area and links to the panel at
this area, ready to edit (admins only).

- State: what the area has, as text for people, e.g.
  `2× Fenster, 1× Behang, 1× Heizen/Kühlen`, in the language of Home
  Assistant, at most 255 characters. Do not parse it. Since API 4 (compatible
  3); before, the state was the number of elements.
- Attribute `count`: number of elements serving the area (incl. group and
  house).
- Further attributes: `area_id` and one list per type: `windows`, `shading`,
  `climate`, `ventilation`, `room`, `connections`, `air_treatment`,
  `custom_*`; each item holds all values of one element by API name (see
  "Values by type").
- The attributes are excluded from the recorder.

```jinja
{% set s = states.sensor | selectattr('attributes.area_id', 'eq', area_id('Bad')) | first %}
{{ s.attributes.windows | selectattr('tilt', 'lt', 75) | map(attribute='u_value') | list }}
```

## WebSocket

| Command | Arguments | Result |
|---|---|---|
| `ha_room_properties/types` | – | `{"api_version": 5, "api_compatible": 3, "types": [ … ]}` |
| `ha_room_properties/query` | `element_type`, `fields`, `area_id`, `element_id`, `include_shared` (all optional) | `{"api_version": 5, "api_compatible": 3, "element_type": "window", "elements": [Result.as_dict(), …]}` |
| `ha_room_properties/aliases` | – | the "also called" table: `types`, `fields`, `registered` |
| `ha_room_properties/version` | – | `{"current": 5, "compatible": 3}` |
| `ha_room_properties/subscribe` | `types` (optional, names or aliases; since API 3) | events `{"types": [...], "area_ids": [...]}` on every change, `{"suggestions": true}` when sources were read again |

The `ha_room_properties/panel/*` commands belong to the panel and the room
card. They are internal and may change.

```json
{"id": 8, "type": "ha_room_properties/query", "element_type": "Rollladen", "fields": ["Fenster", "Antrieb", "Farbe"]}
```

```json
{"id": 8, "type": "result", "success": true, "result": {"api_version": 5, "api_compatible": 3, "element_type": "shading", "elements": [
  {"id": "9c1e…", "type": "shading", "title": "Bath · Shutter", "area_ids": ["bath"],
   "values": {"Fenster": ["3f2a…"], "Antrieb": "cover.bath_shutter", "Farbe": null},
   "unknown": ["Farbe"], "missing": [], "resolved": {"Fenster": "window_ids", "Antrieb": "cover_entity"}}]}}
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
