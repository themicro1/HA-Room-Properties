"""Public interface for other integrations.

Use only what is in this module. Check is_loaded() first:

    from custom_components.ha_room_properties import api

    if api.is_loaded(hass):
        windows = api.get_windows(hass, area_id="bath")

Changes are sent with the dispatcher signal SIGNAL_UPDATED; the payload is an
Update with the types and area ids concerned:

    async_dispatcher_connect(hass, api.SIGNAL_UPDATED, on_update)

All values are resolved: defaults, U and g value of the glazing, the
thermostat of a room with a single heating. API_VERSION is raised only when a
field changes meaning or goes away.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import API_VERSION, DOMAIN, ENTRY_VERSION, SCOPE_ROOM, SIGNAL_UPDATED
from .hub import RoomProperties, Update
from .model import Element as StoredElement
from .property_types import CONTACT_ROLES, resolved
from .sources import external as _external
from .sources.entities import IGNORED_PLATFORMS
from .sources.external import SourceElement

SCHEMA_VERSION = ENTRY_VERSION

# Fields of Ventilation that name the entity of one property of the unit
VENTILATION_ENTITY_FIELDS = (
    "state_entity",
    "strength_entity",
    "temperature_entity",
    "humidity_entity",
    "co2_entity",
    "heat_recovery_entity",
    "problem_entity",
    "room_logic_entity",
)

__all__ = [
    "API_VERSION",
    "SCHEMA_VERSION",
    "SIGNAL_UPDATED",
    "Climate",
    "Element",
    "Shading",
    "SourceElement",
    "Update",
    "Ventilation",
    "Window",
    "async_get_climate",
    "async_get_elements",
    "async_get_shading",
    "async_get_types",
    "async_get_ventilation",
    "async_get_windows",
    "get_climate",
    "get_elements",
    "get_shading",
    "get_types",
    "get_ventilation",
    "get_windows",
    "is_loaded",
    "register_source",
    "source_changed",
]


@dataclass(frozen=True, slots=True)
class Element:
    """Any element, also of types the user defined."""

    id: str
    type: str
    scope: str
    # Areas it serves; for a group with floors their areas, for the house all
    area_ids: tuple[str, ...]
    floor_ids: tuple[str, ...]
    parent_id: str | None
    name: str | None
    title: str
    notes: str | None
    attributes: Mapping[str, Any]
    complete: bool
    changed: str | None

    def as_dict(self) -> dict[str, Any]:
        """Return the element as plain data."""
        data = asdict(self)
        data["attributes"] = dict(self.attributes)
        return data


@dataclass(frozen=True, slots=True)
class Window:
    """A window, roof window or window door of one area."""

    id: str
    area_id: str | None
    name: str | None
    title: str
    kind: str
    azimuth: float | None
    tilt: float
    opening: str | None
    openable: bool
    glazing: str
    u_value: float | None
    g_value: float | None
    width_m: float | None
    height_m: float | None
    sill_height_m: float | None
    frame_ratio: float | None
    sun: bool
    # Every sensor, and by what it reports
    contacts: tuple[str, ...]
    contacts_open: tuple[str, ...]
    contacts_sash_open: tuple[str, ...]
    contacts_sash_tilted: tuple[str, ...]
    contacts_combined: tuple[str, ...]
    actuators: tuple[str, ...]
    # Entities of the blinds in front of it, and their elements
    covers: tuple[str, ...]
    shading_ids: tuple[str, ...]
    notes: str | None
    complete: bool
    changed: str | None

    @property
    def area_m2(self) -> float | None:
        """Return the size of the opening."""
        if self.width_m and self.height_m:
            return self.width_m * self.height_m
        return None

    @property
    def glass_area_m2(self) -> float | None:
        """Return the area of the glass, without the frame."""
        if (area := self.area_m2) is None:
            return None
        return area * (1 - (self.frame_ratio or 0))

    def as_dict(self) -> dict[str, Any]:
        """Return the window as plain data."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Shading:
    """A blind, shutter, awning or curtain, in front of one or more windows."""

    id: str
    area_id: str | None
    name: str | None
    title: str
    kind: str
    mounting: str | None
    cover_entity: str | None
    window_ids: tuple[str, ...]
    shading_factor: float | None
    notes: str | None
    complete: bool
    changed: str | None

    def as_dict(self) -> dict[str, Any]:
        """Return the blind as plain data."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Climate:
    """Heating or cooling of a room, a group of rooms or the house."""

    id: str
    scope: str
    area_ids: tuple[str, ...]
    floor_ids: tuple[str, ...]
    parent_id: str | None
    name: str | None
    title: str
    emitter: str | None
    generator: str | None
    function: str
    # Its thermostat; in a room with only this one, the thermostat of the room
    climate_entity: str | None
    mode_entity: str | None
    response: str | None
    power_kw: float | None
    notes: str | None
    complete: bool
    changed: str | None

    @property
    def heats(self) -> bool:
        """Return if it can heat."""
        return self.function in ("heat", "both")

    @property
    def cools(self) -> bool:
        """Return if it can cool."""
        return self.function in ("cool", "both")

    def as_dict(self) -> dict[str, Any]:
        """Return as plain data."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Ventilation:
    """A ventilation unit or the part of a system serving a room."""

    id: str
    scope: str
    area_ids: tuple[str, ...]
    floor_ids: tuple[str, ...]
    parent_id: str | None
    name: str | None
    title: str
    system: str | None
    air_role: str | None
    phase: str | None
    fan_entity: str | None
    mode_entity: str | None
    heat_recovery: bool | None
    heat_recovery_efficiency: float | None
    moisture_recovery: bool | None
    airflow_m3h: float | None
    airflow_max_m3h: float | None
    notes: str | None
    complete: bool
    changed: str | None
    # Where the unit shows what it does and measures (0.2.0)
    state_entity: str | None = None
    strength_entity: str | None = None
    temperature_entity: str | None = None
    humidity_entity: str | None = None
    co2_entity: str | None = None
    heat_recovery_entity: str | None = None
    problem_entity: str | None = None
    room_logic_entity: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return as plain data."""
        return asdict(self)


def _hub(hass: HomeAssistant) -> RoomProperties | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


@callback
def register_source(
    hass: HomeAssistant,
    key: str,
    name: str,
    get_elements: Callable[[HomeAssistant], list[SourceElement]],
) -> CALLBACK_TYPE:
    """Offer elements another integration knows about; returns the unregister callable.

    key: stable id of the source, usually the domain of the integration (no ":").
    get_elements: called on every scan (from the event loop) and returns
    SourceElement items. Room Properties merges them like its own sources: new
    elements are suggested, missing values filled in, user values never changed.
    Call source_changed() when the elements change. Works before Room
    Properties is set up; unregister when your config entry unloads.
    """
    return _external.register(hass, key, name, get_elements)


@callback
def source_changed(hass: HomeAssistant, key: str) -> None:
    """Tell Room Properties that the elements of a registered source changed."""
    _external.changed(hass, key)


@callback
def is_loaded(hass: HomeAssistant) -> bool:
    """Return if the room properties are set up and running."""
    return _hub(hass) is not None


def _values(hub: RoomProperties, element: StoredElement) -> dict[str, Any]:
    ptype = hub.all_types[element.type]
    return resolved(ptype, element.attributes, hub.entry.options)


def _tuple(value: Any) -> tuple[str, ...]:
    return tuple(value or ())


def _element(hub: RoomProperties, element: StoredElement) -> Element:
    return Element(
        id=element.id,
        type=element.type,
        scope=element.scope,
        area_ids=tuple(sorted(hub.areas_of(element))),
        floor_ids=element.floor_ids,
        parent_id=element.parent_id if element.parent_id in hub.elements else None,
        name=element.name,
        title=hub.title(element),
        notes=element.notes,
        attributes=_values(hub, element),
        complete=not hub.missing(element),
        changed=element.changed,
    )


def _window(hub: RoomProperties, element: StoredElement) -> Window:
    values = _values(hub, element)
    shadings = [
        s
        for s in hub.query("shading")
        if element.id in (s.attributes.get("window_ids") or [])
    ]
    contacts = tuple(dict.fromkeys(e for role in CONTACT_ROLES for e in values.get(role) or ()))
    return Window(
        id=element.id,
        area_id=element.area_ids[0] if element.area_ids else None,
        name=element.name,
        title=hub.title(element),
        kind=values.get("kind") or "window",
        azimuth=values.get("azimuth"),
        tilt=values.get("tilt") if values.get("tilt") is not None else 90.0,
        opening=values.get("opening"),
        openable=bool(values.get("openable", True)),
        glazing=values.get("glazing"),
        u_value=values.get("u_value"),
        g_value=values.get("g_value"),
        width_m=values.get("width_m"),
        height_m=values.get("height_m"),
        sill_height_m=values.get("sill_height_m"),
        frame_ratio=values.get("frame_ratio"),
        sun=values.get("sun") is not False,
        contacts=contacts,
        contacts_open=_tuple(values.get("contacts_open")),
        contacts_sash_open=_tuple(values.get("contacts_sash_open")),
        contacts_sash_tilted=_tuple(values.get("contacts_sash_tilted")),
        contacts_combined=_tuple(values.get("contacts_combined")),
        actuators=_tuple(values.get("actuators")),
        covers=tuple(c for s in shadings if (c := s.attributes.get("cover_entity"))),
        shading_ids=tuple(s.id for s in shadings),
        notes=element.notes,
        complete=not hub.missing(element),
        changed=element.changed,
    )


def _shading(hub: RoomProperties, element: StoredElement) -> Shading:
    values = _values(hub, element)
    return Shading(
        id=element.id,
        area_id=element.area_ids[0] if element.area_ids else None,
        name=element.name,
        title=hub.title(element),
        kind=values.get("kind") or "other",
        mounting=values.get("mounting"),
        cover_entity=values.get("cover_entity"),
        window_ids=tuple(w for w in values.get("window_ids") or () if w in hub.elements),
        shading_factor=values.get("shading_factor"),
        notes=element.notes,
        complete=not hub.missing(element),
        changed=element.changed,
    )


def _room_thermostat(hub: RoomProperties, element: StoredElement) -> str | None:
    """Return the thermostat of a room that has only this heating."""
    if element.scope != SCOPE_ROOM or not element.area_ids:
        return None
    area_id = element.area_ids[0]
    others = [
        e for e in hub.query("climate", area_id, include_shared=False) if e.id != element.id
    ]
    if others:
        return None
    registry = er.async_get(hub.hass)
    devices = dr.async_get(hub.hass)
    found = []
    for entry in registry.entities.values():
        if (
            entry.domain != "climate"
            or entry.disabled_by is not None
            or entry.platform in IGNORED_PLATFORMS
        ):
            continue
        area = entry.area_id
        if area is None and entry.device_id and (device := devices.async_get(entry.device_id)):
            area = device.area_id
        if area == area_id:
            found.append(entry.entity_id)
    return found[0] if len(found) == 1 else None


def _climate(hub: RoomProperties, element: StoredElement) -> Climate:
    values = _values(hub, element)
    return Climate(
        id=element.id,
        scope=element.scope,
        area_ids=tuple(sorted(hub.areas_of(element))),
        floor_ids=element.floor_ids,
        parent_id=element.parent_id if element.parent_id in hub.elements else None,
        name=element.name,
        title=hub.title(element),
        emitter=values.get("emitter"),
        generator=values.get("generator"),
        function=values.get("function") or "heat",
        climate_entity=values.get("climate_entity") or _room_thermostat(hub, element),
        mode_entity=values.get("mode_entity"),
        response=values.get("response"),
        power_kw=values.get("power_kw"),
        notes=element.notes,
        complete=not hub.missing(element),
        changed=element.changed,
    )


def _ventilation(hub: RoomProperties, element: StoredElement) -> Ventilation:
    values = _values(hub, element)
    return Ventilation(
        id=element.id,
        scope=element.scope,
        area_ids=tuple(sorted(hub.areas_of(element))),
        floor_ids=element.floor_ids,
        parent_id=element.parent_id if element.parent_id in hub.elements else None,
        name=element.name,
        title=hub.title(element),
        system=values.get("system"),
        air_role=values.get("air_role"),
        phase=values.get("phase"),
        fan_entity=values.get("fan_entity"),
        mode_entity=values.get("mode_entity"),
        heat_recovery=values.get("heat_recovery"),
        heat_recovery_efficiency=values.get("heat_recovery_efficiency"),
        moisture_recovery=values.get("moisture_recovery"),
        airflow_m3h=values.get("airflow_m3h"),
        airflow_max_m3h=values.get("airflow_max_m3h"),
        notes=element.notes,
        complete=not hub.missing(element),
        changed=element.changed,
        **{key: values.get(key) for key in VENTILATION_ENTITY_FIELDS},
    )


@callback
def get_elements(
    hass: HomeAssistant,
    type_key: str | None = None,
    *,
    area_id: str | None = None,
    include_shared: bool = True,
) -> list[Element]:
    """Return elements of a type (or all), optionally of one area.

    include_shared: with an area, also elements of a group or the house that
    serve it.
    """
    if (hub := _hub(hass)) is None:
        return []
    return [_element(hub, e) for e in hub.query(type_key, area_id, include_shared=include_shared)]


@callback
def get_windows(hass: HomeAssistant, *, area_id: str | None = None) -> list[Window]:
    """Return the windows, optionally of one area."""
    if (hub := _hub(hass)) is None:
        return []
    return [_window(hub, e) for e in hub.query("window", area_id)]


@callback
def get_shading(hass: HomeAssistant, *, area_id: str | None = None) -> list[Shading]:
    """Return the blinds, optionally of one area."""
    if (hub := _hub(hass)) is None:
        return []
    return [_shading(hub, e) for e in hub.query("shading", area_id)]


@callback
def get_climate(
    hass: HomeAssistant, *, area_id: str | None = None, include_shared: bool = True
) -> list[Climate]:
    """Return heating and cooling, optionally of one area."""
    if (hub := _hub(hass)) is None:
        return []
    return [
        _climate(hub, e)
        for e in hub.query("climate", area_id, include_shared=include_shared)
    ]


@callback
def get_ventilation(
    hass: HomeAssistant, *, area_id: str | None = None, include_shared: bool = True
) -> list[Ventilation]:
    """Return ventilation, optionally of one area."""
    if (hub := _hub(hass)) is None:
        return []
    return [
        _ventilation(hub, e)
        for e in hub.query("ventilation", area_id, include_shared=include_shared)
    ]


def type_definition(ptype: Any) -> dict[str, Any]:
    """Return a type as plain data."""
    return {
        "key": ptype.key,
        "version": ptype.version,
        "builtin": ptype.builtin,
        "name": ptype.name,
        "cardinality": ptype.cardinality,
        "scopes": list(ptype.scopes),
        "icon": ptype.icon,
        "fields": [
            {
                "key": f.key,
                "kind": f.kind,
                "required": f.required,
                "unit": f.unit,
                "options": list(f.options),
                "label": f.label,
            }
            for f in ptype.fields
        ],
    }


@callback
def get_types(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return the types switched on, with their fields."""
    if (hub := _hub(hass)) is None:
        return []
    return [type_definition(t) for t in hub.types.values()]


async def async_get_elements(
    hass: HomeAssistant,
    type_key: str | None = None,
    *,
    area_id: str | None = None,
    include_shared: bool = True,
) -> list[Element]:
    """Return elements, see get_elements."""
    return get_elements(hass, type_key, area_id=area_id, include_shared=include_shared)


async def async_get_windows(hass: HomeAssistant, *, area_id: str | None = None) -> list[Window]:
    """Return the windows, see get_windows."""
    return get_windows(hass, area_id=area_id)


async def async_get_shading(hass: HomeAssistant, *, area_id: str | None = None) -> list[Shading]:
    """Return the blinds, see get_shading."""
    return get_shading(hass, area_id=area_id)


async def async_get_climate(
    hass: HomeAssistant, *, area_id: str | None = None, include_shared: bool = True
) -> list[Climate]:
    """Return heating and cooling, see get_climate."""
    return get_climate(hass, area_id=area_id, include_shared=include_shared)


async def async_get_ventilation(
    hass: HomeAssistant, *, area_id: str | None = None, include_shared: bool = True
) -> list[Ventilation]:
    """Return ventilation, see get_ventilation."""
    return get_ventilation(hass, area_id=area_id, include_shared=include_shared)


async def async_get_types(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return the types, see get_types."""
    return get_types(hass)


def as_dict(item: Any) -> dict[str, Any]:
    """Return an element of any kind as plain data."""
    return item.as_dict()


# For the sensor and the WebSocket: the typed view of each built-in type
VIEWS = {
    "window": _window,
    "shading": _shading,
    "climate": _climate,
    "ventilation": _ventilation,
}


def view(hub: RoomProperties, element: StoredElement) -> dict[str, Any]:
    """Return an element as plain data, typed where a view exists."""
    data = VIEWS.get(element.type, _element)(hub, element).as_dict()
    data.setdefault("type", element.type)
    return data

