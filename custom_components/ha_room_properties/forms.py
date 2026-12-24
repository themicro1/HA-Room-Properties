"""Forms of the panel, made from the property types.

The panel draws them with Home Assistant's own form (ha-form): each field is
{"name", "selector", "required"} plus its label and description. Which fields
show depends on other values (shown_if); the panel applies that while typing.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any


from .const import (
    ATTR_AREA_IDS,
    ATTR_FLOOR_IDS,
    ATTR_NAME,
    ATTR_NOTES,
    ATTR_PARENT_ID,
    CARDINALITY_SINGLE,
    SCOPE_CENTRAL,
    SCOPE_GROUP,
    SCOPE_ROOM,
)
from .property_types import ENTITIES, SCOPE_REQUIRED, FieldSpec, PropertyType, clean_value

if TYPE_CHECKING:
    from .hub import RoomProperties
    from .model import Element

PREFIX = "component.ha_room_properties.selector."
ENVELOPE_KEYS = (ATTR_NAME, ATTR_AREA_IDS, ATTR_FLOOR_IDS, ATTR_PARENT_ID, ATTR_NOTES)


class Labels:
    """Labels of fields and options, from the translations ("selector")."""

    def __init__(self, strings: Mapping[str, str]) -> None:
        """Initialize."""
        self._strings = strings

    def field(self, ptype: PropertyType, spec: FieldSpec) -> str:
        """Return the label of a field."""
        if not ptype.builtin:
            return spec.label or spec.key
        return self._strings.get(f"{PREFIX}field.options.{spec.key}", spec.key)

    def raw(self, key: str, default: str) -> str:
        """Return a label of the selector translations by its key below "selector."."""
        return self._strings.get(f"{PREFIX}{key}", default)

    def envelope(self, key: str) -> str:
        """Return the label of name, areas, floors, parent or notes."""
        key = {"area_ids": "areas", "floor_ids": "floors", "parent_id": "parent"}.get(key, key)
        return self._strings.get(f"{PREFIX}field.options.{key}", key)

    def description(self, ptype: PropertyType, spec: FieldSpec) -> str | None:
        """Return the description of a field, if any."""
        if not ptype.builtin:
            return None
        return self._strings.get(f"{PREFIX}field_description.options.{spec.key}")

    def option(self, ptype: PropertyType, spec: FieldSpec, value: str) -> str:
        """Return the label of an option of a select field."""
        if not ptype.builtin:
            return value
        return self._strings.get(f"{PREFIX}{ptype.key}_{spec.key}.options.{value}", value)

    def scope(self, value: str) -> str:
        """Return the label of a scope."""
        return self._strings.get(f"{PREFIX}scope.options.{value}", value)


def _descendants(hub: RoomProperties, element_id: str) -> set[str]:
    found = {element_id}
    changed = True
    while changed:
        changed = False
        for element in hub.elements.values():
            if element.parent_id in found and element.id not in found:
                found.add(element.id)
                changed = True
    return found


def element_label(hub: RoomProperties, labels: Labels, element: Element) -> str:
    """Return the title of an element for a choice, with its kind.

    Names repeat across types (a blind named like its window), so a choice
    of elements shows the kind too: "Bad · Fenster – Rollladen".
    """
    title = hub.title(element)
    ptype = hub.all_types.get(element.type)
    spec = ptype.field("kind") if ptype else None
    if spec is not None and spec.kind == "select":
        kind = element.attributes.get("kind") or spec.default_value(hub.entry.options, ptype.key)
        if kind:
            return f"{title} – {labels.option(ptype, spec, kind)}"
    return title


def field_selector(hub: RoomProperties, ptype: PropertyType, spec: FieldSpec, labels: Labels) -> dict[str, Any]:
    """Return the selector of a field, as ha-form takes it."""
    match spec.kind:
        case "number":
            config: dict[str, Any] = {"step": spec.step or "any", "mode": "box"}
            if spec.min is not None:
                config["min"] = spec.min
            if spec.max is not None:
                config["max"] = spec.max
            if spec.unit:
                config["unit_of_measurement"] = spec.unit
            return {"number": config}
        case "bool":
            return {"boolean": {}}
        case "select":
            return {
                "select": {
                    "options": [{"value": o, "label": labels.option(ptype, spec, o)} for o in spec.options],
                    "mode": "dropdown",
                }
            }
        case "entity" | "entities":
            config = {"multiple": spec.kind == ENTITIES}
            if spec.domains:
                config["domain"] = list(spec.domains)
            if spec.device_classes and len(spec.domains) == 1:
                config["device_class"] = list(spec.device_classes)
            return {"entity": config}
        case "elements":
            options = [{"value": e.id, "label": element_label(hub, labels, e)} for e in hub.query(spec.element_type)]
            return {"select": {"options": options, "multiple": True, "mode": "dropdown"}}
        case _:
            return {"text": {}}


def type_view(hub: RoomProperties, ptype: PropertyType, labels: Labels, type_label: str) -> dict[str, Any]:
    """Return a type with its fields, for the panel."""
    fields = []
    for spec in ptype.fields:
        fields.append(
            {
                "name": spec.key,
                "label": labels.field(ptype, spec),
                "description": labels.description(ptype, spec),
                "selector": field_selector(hub, ptype, spec, labels),
                "required": spec.required,
                "required_if": list(spec.required_if) if spec.required_if else None,
                "shown_if": [spec.shown_if[0], list(spec.shown_if[1])] if spec.shown_if else None,
                "required_in": list(SCOPE_REQUIRED.get((ptype.key, spec.key), ())),
                "default": spec.default_value(hub.entry.options, ptype.key),
            }
        )
    return {
        "key": ptype.key,
        "label": type_label,
        "icon": ptype.icon,
        "builtin": ptype.builtin,
        "single": ptype.cardinality == CARDINALITY_SINGLE,
        "scopes": [{"value": s, "label": labels.scope(s)} for s in ptype.scopes],
        "min_areas": ptype.min_areas,
        "fields": fields,
        "envelope": {key: labels.envelope(key) for key in (*ENVELOPE_KEYS, "area", "scope")},
    }


def parents(hub: RoomProperties, type_key: str, element_id: str | None) -> list[dict[str, str]]:
    """Return what an element may belong to: groups and central ones of its type."""
    excluded = _descendants(hub, element_id) if element_id else set()
    return [
        {"value": e.id, "label": hub.title(e)}
        for e in hub.query(type_key)
        if e.scope in (SCOPE_GROUP, SCOPE_CENTRAL) and e.id not in excluded
    ]


def parse(ptype: PropertyType, scope: str, data: Mapping[str, Any]) -> dict[str, Any]:
    """Return the values the panel sent, cleaned: envelope and attributes.

    Only keys that were sent are returned; an empty value becomes None.
    """
    values: dict[str, Any] = {}
    if ATTR_NAME in data:
        values[ATTR_NAME] = str(data.get(ATTR_NAME) or "").strip() or None
    if ATTR_NOTES in data:
        values[ATTR_NOTES] = str(data.get(ATTR_NOTES) or "").strip() or None
    if ATTR_AREA_IDS in data:
        areas = [str(a) for a in data.get(ATTR_AREA_IDS) or [] if a]
        values[ATTR_AREA_IDS] = areas[:1] if scope == SCOPE_ROOM else sorted(set(areas))
        if scope == SCOPE_CENTRAL:
            values[ATTR_AREA_IDS] = []
    if ATTR_FLOOR_IDS in data:
        values[ATTR_FLOOR_IDS] = sorted({str(f) for f in data.get(ATTR_FLOOR_IDS) or [] if f}) if scope == SCOPE_GROUP else []
    if ATTR_PARENT_ID in data:
        values[ATTR_PARENT_ID] = data.get(ATTR_PARENT_ID) or None
    for spec in ptype.fields:
        if spec.key in data:
            values[spec.key] = clean_value(spec, data.get(spec.key))
    return values
