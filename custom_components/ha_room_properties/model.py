"""Stored form of an element and changes with their source."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any

from .const import (
    ATTR_AREA_IDS,
    ATTR_ATTRIBUTES,
    ATTR_CHANGED,
    ATTR_FLOOR_IDS,
    ATTR_ID,
    ATTR_META,
    ATTR_NAME,
    ATTR_NOTES,
    ATTR_PARENT_ID,
    ATTR_SCOPE,
    ATTR_SOURCES,
    ATTR_TYPE,
    ATTR_TYPE_VERSION,
    SCOPE_ROOM,
    SOURCE_USER,
)

# Fields of the envelope that are changed like attributes, with a source
ENVELOPE = (ATTR_NAME, ATTR_AREA_IDS, ATTR_FLOOR_IDS, ATTR_PARENT_ID, ATTR_NOTES)


def utcnow() -> str:
    """Return the time as stored: UTC, ISO 8601, seconds."""
    return datetime.now(UTC).replace(microsecond=0).isoformat()


@dataclass(frozen=True, slots=True)
class Element:
    """One element of a property type, e.g. a window."""

    id: str
    type: str
    scope: str = SCOPE_ROOM
    area_ids: tuple[str, ...] = ()
    floor_ids: tuple[str, ...] = ()
    parent_id: str | None = None
    name: str | None = None
    notes: str | None = None
    attributes: Mapping[str, Any] = field(default_factory=dict)
    # Keys of the sources the element was taken from
    sources: tuple[str, ...] = ()
    # Per field: {"source": ..., "changed": ...}
    meta: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    changed: str | None = None
    type_version: int = 1
    # The subentry it is stored in, None while it is only planned
    subentry_id: str | None = None

    @classmethod
    def from_data(
        cls, data: Mapping[str, Any], subentry_id: str | None = None
    ) -> Element:
        """Return the element stored in a subentry."""
        return cls(
            id=data[ATTR_ID],
            type=data[ATTR_TYPE],
            scope=data.get(ATTR_SCOPE, SCOPE_ROOM),
            area_ids=tuple(data.get(ATTR_AREA_IDS) or ()),
            floor_ids=tuple(data.get(ATTR_FLOOR_IDS) or ()),
            parent_id=data.get(ATTR_PARENT_ID),
            name=data.get(ATTR_NAME),
            notes=data.get(ATTR_NOTES),
            attributes=MappingProxyType(dict(data.get(ATTR_ATTRIBUTES) or {})),
            sources=tuple(data.get(ATTR_SOURCES) or ()),
            meta=MappingProxyType(
                {k: dict(v) for k, v in (data.get(ATTR_META) or {}).items()}
            ),
            changed=data.get(ATTR_CHANGED),
            type_version=int(data.get(ATTR_TYPE_VERSION, 1)),
            subentry_id=subentry_id,
        )

    def to_data(self) -> dict[str, Any]:
        """Return the element as stored in its subentry."""
        data: dict[str, Any] = {
            ATTR_ID: self.id,
            ATTR_TYPE: self.type,
            ATTR_TYPE_VERSION: self.type_version,
            ATTR_SCOPE: self.scope,
            ATTR_AREA_IDS: list(self.area_ids),
            ATTR_FLOOR_IDS: list(self.floor_ids),
            ATTR_PARENT_ID: self.parent_id,
            ATTR_NAME: self.name,
            ATTR_NOTES: self.notes,
            ATTR_ATTRIBUTES: dict(self.attributes),
            ATTR_SOURCES: list(self.sources),
            ATTR_META: {k: dict(v) for k, v in self.meta.items()},
            ATTR_CHANGED: self.changed,
        }
        return data

    def value(self, key: str) -> Any:
        """Return a field of the envelope or an attribute."""
        if key in ENVELOPE:
            value = getattr(self, key)
            return list(value) if isinstance(value, tuple) else value
        return self.attributes.get(key)

    def source_of(self, key: str) -> str | None:
        """Return where a value came from."""
        meta = self.meta.get(key)
        return meta.get("source") if meta else None


def new_element(type_key: str, type_version: int = 1, element_id: str | None = None) -> Element:
    """Return an empty element with a new id."""
    return Element(id=element_id or uuid.uuid4().hex, type=type_key, type_version=type_version)


def _normal(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return sorted(value) if all(isinstance(v, str) for v in value) else list(value)
    return value


def same_value(a: Any, b: Any) -> bool:
    """Return if two stored values are equal, lists in any order."""
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) < 1e-6
        except (TypeError, ValueError):
            return False
    return _normal(a) == _normal(b)


def with_values(
    element: Element,
    values: Mapping[str, Any],
    source: str,
    now: str | None = None,
) -> Element:
    """Return the element with values set, each marked with its source.

    Only values that change are marked. None removes a value.
    """
    now = now or utcnow()
    attributes = dict(element.attributes)
    meta = {k: dict(v) for k, v in element.meta.items()}
    envelope: dict[str, Any] = {}
    changed = False
    for key, value in values.items():
        if same_value(element.value(key), value):
            continue
        changed = True
        if key in ENVELOPE:
            envelope[key] = tuple(value or ()) if key in (ATTR_AREA_IDS, ATTR_FLOOR_IDS) else value
        elif value is None:
            attributes.pop(key, None)
        else:
            attributes[key] = value
        if value is None or value == [] or value == ():
            meta.pop(key, None)
        else:
            meta[key] = {"source": source, "changed": now}
    if not changed:
        return element
    return replace(
        element,
        attributes=MappingProxyType(attributes),
        meta=MappingProxyType(meta),
        changed=now,
        **envelope,
    )


def with_sources(element: Element, sources: list[str] | tuple[str, ...]) -> Element:
    """Return the element with more source keys."""
    merged = tuple(dict.fromkeys((*element.sources, *sources)))
    return element if merged == element.sources else replace(element, sources=merged)


def user_values(element: Element, values: Mapping[str, Any], now: str | None = None) -> Element:
    """Return the element with values entered by the user."""
    return with_values(element, values, SOURCE_USER, now)
