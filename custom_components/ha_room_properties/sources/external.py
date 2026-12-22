"""Sources other integrations register themselves (api.register_source).

An integration that knows about rooms (e.g. the ventilation nodes of a house)
registers a callable that returns its elements as plain data. Room Properties
turns them into candidates and merges them like those of its own readers: new
elements are suggestions, missing values are filled in, values the user
entered are never changed.

The registry lives in hass.data, so an integration may register before Room
Properties is set up; the hub picks the sources up when it starts and
subscribes to later registrations.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback

from ..const import DOMAIN, SCOPE_ROOM, SCOPES, SOURCE_IMPORT
from ..property_types import all_types
from ..query import resolve_field, resolve_type
from .base import CERTAIN, CONFIDENCES, Candidate, FieldValue, SourceReader

_LOGGER = logging.getLogger(__name__)

DATA_SOURCES = f"{DOMAIN}_external_sources"


@dataclass(frozen=True, slots=True)
class SourceElement:
    """An element as another integration knows it (public, see api.py)."""

    # Stable key, unique within the source, e.g. the MAC of a device
    key: str
    # Type of the element by any of its names, e.g. "ventilation" or "Lüftung"
    type: str
    area_ids: tuple[str, ...] = ()
    name: str | None = None
    # Values by name, like api.query(): {"fan_entity": "fan.x", "Raumfeuchte": "sensor.y"}
    values: Mapping[str, Any] = field(default_factory=dict)
    scope: str = SCOPE_ROOM
    # "certain", "likely" or "guess": how sure the source is
    confidence: str = CERTAIN
    # Shown to the user when a new element is suggested
    label: str = ""
    # Entities that are parts of this element (not elements of their own)
    members: tuple[str, ...] = ()


@dataclass(slots=True)
class _Registration:
    key: str
    name: str
    get_elements: Callable[[HomeAssistant], list[SourceElement]]
    listeners: list[Callable[[], None]] = field(default_factory=list)


def _registry(hass: HomeAssistant) -> dict[str, _Registration]:
    return hass.data.setdefault(DATA_SOURCES, {})


def _hub_listeners(hass: HomeAssistant) -> list[Callable[[], None]]:
    return hass.data.setdefault(f"{DATA_SOURCES}_listeners", [])


@callback
def register(
    hass: HomeAssistant,
    key: str,
    name: str,
    get_elements: Callable[[HomeAssistant], list[SourceElement]],
) -> CALLBACK_TYPE:
    """Register a source; returns a callable that removes it again."""
    if not key or ":" in key:
        raise ValueError(f"Invalid source key: {key!r}")
    registry = _registry(hass)
    registry[key] = _Registration(key, name, get_elements)
    for listener in list(_hub_listeners(hass)):
        listener()

    @callback
    def unregister() -> None:
        if registry.get(key) is not None and registry[key].get_elements is get_elements:
            del registry[key]
            for listener in list(_hub_listeners(hass)):
                listener()

    return unregister


@callback
def changed(hass: HomeAssistant, key: str) -> None:
    """Tell Room Properties that the elements of a source changed."""
    registration = _registry(hass).get(key)
    if registration is None:
        return
    for listener in list(registration.listeners):
        listener()


@callback
def on_registrations_changed(hass: HomeAssistant, listener: Callable[[], None]) -> CALLBACK_TYPE:
    """Call listener when a source is registered or removed (used by the hub)."""
    listeners = _hub_listeners(hass)
    listeners.append(listener)

    @callback
    def remove() -> None:
        if listener in listeners:
            listeners.remove(listener)

    return remove


def names(hass: HomeAssistant) -> dict[str, str]:
    """Return key -> name of the registered sources."""
    return {key: reg.name for key, reg in _registry(hass).items()}


def to_candidate(
    hass: HomeAssistant | None, options: Mapping[str, Any], source: str, element: SourceElement
) -> Candidate | None:
    """Return the candidate of an element of a registered source, None for an unknown type.

    Type and value names are resolved like the names of api.query(); names
    nobody knows are dropped.
    """
    types = all_types(options)
    type_key = resolve_type(hass, element.type)
    if type_key not in types:
        _LOGGER.debug("Source %s: unknown type %r", source, element.type)
        return None
    known = {spec.key for spec in types[type_key].fields}
    origin = f"{SOURCE_IMPORT}{source}"
    confidence = element.confidence if element.confidence in CONFIDENCES else CERTAIN
    values: dict[str, FieldValue] = {}
    for name, value in element.values.items():
        if value is None:
            continue
        if (key := resolve_field(hass, type_key, name, known)) is None:
            _LOGGER.debug("Source %s: unknown name %r of %s", source, name, type_key)
            continue
        values[key] = FieldValue(value, origin)
    if element.area_ids:
        values["area_ids"] = FieldValue(list(element.area_ids), origin)
    if element.name:
        values["name"] = FieldValue(element.name, origin)
    return Candidate(
        source_key=f"{source}:{element.key}",
        type=type_key,
        origin=source,
        values=values,
        scope=element.scope if element.scope in SCOPES else SCOPE_ROOM,
        confidence=confidence,
        label=element.label or element.name or element.key,
        members=tuple(element.members),
    )


class ExternalReader(SourceReader):
    """Reader for one registered source."""

    def __init__(self, key: str) -> None:
        """Initialize."""
        self.key = key

    def available(self, hass: HomeAssistant) -> bool:
        """Return if the source is still registered."""
        return self.key in _registry(hass)

    def candidates(self, hass: HomeAssistant, options: Mapping[str, Any]) -> list[Candidate]:
        """Return the elements of the source as candidates."""
        registration = _registry(hass).get(self.key)
        if registration is None:
            return []
        try:
            elements = registration.get_elements(hass)
        except Exception:  # noqa: BLE001 - another integration must not break the scan
            _LOGGER.exception("Source %s failed", self.key)
            return []
        found: list[Candidate] = []
        for element in elements:
            if not isinstance(element, SourceElement) or not element.key:
                continue
            if (candidate := to_candidate(hass, options, self.key, element)) is not None:
                found.append(candidate)
        return found

    def subscribe(self, hass: HomeAssistant, on_change: Callable[[], None]) -> CALLBACK_TYPE:
        """Call on_change when the source reports a change."""
        registration = _registry(hass).get(self.key)
        if registration is None:
            return lambda: None
        registration.listeners.append(on_change)

        @callback
        def remove() -> None:
            if on_change in registration.listeners:
                registration.listeners.remove(on_change)

        return remove


def readers(hass: HomeAssistant) -> list[ExternalReader]:
    """Return a reader for each registered source."""
    return [ExternalReader(key) for key in sorted(_registry(hass))]
