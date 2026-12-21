"""Forms made from the property types."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.helpers import selector as sel

from .const import (
    ATTR_AREA_IDS,
    ATTR_FLOOR_IDS,
    ATTR_NAME,
    ATTR_NOTES,
    ATTR_PARENT_ID,
    SCOPE_CENTRAL,
    SCOPE_GROUP,
    SCOPE_ROOM,
)
from .model import Element
from .property_types import (
    ENTITIES,
    SCOPE_REQUIRED,
    FieldSpec,
    PropertyType,
    clean_value,
)

if TYPE_CHECKING:
    from .hub import RoomProperties

AREA = "area"
AREAS = "areas"
FLOORS = "floors"
PARENT = "parent"


def schema_key(ptype: PropertyType, spec: FieldSpec) -> str:
    """Return the key of a field in a form.

    Fields of own types have no translation: their label is the key, so the
    form shows it.
    """
    return spec.key if ptype.builtin else (spec.label or spec.key)


def visible(ptype: PropertyType, values: Mapping[str, Any]) -> list[FieldSpec]:
    """Return the fields that apply to these values."""
    return [spec for spec in ptype.fields if spec.is_shown(values)]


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


def field_selector(
    hub: RoomProperties, ptype: PropertyType, spec: FieldSpec
) -> sel.Selector:
    """Return the selector of a field."""
    match spec.kind:
        case "number":
            config: dict[str, Any] = {
                "step": spec.step or "any",
                "mode": sel.NumberSelectorMode.BOX,
            }
            if spec.min is not None:
                config["min"] = spec.min
            if spec.max is not None:
                config["max"] = spec.max
            if spec.unit:
                config["unit_of_measurement"] = spec.unit
            return sel.NumberSelector(sel.NumberSelectorConfig(**config))
        case "bool":
            return sel.BooleanSelector()
        case "select":
            if ptype.builtin:
                return sel.SelectSelector(
                    sel.SelectSelectorConfig(
                        options=list(spec.options),
                        translation_key=f"{ptype.key}_{spec.key}",
                        mode=sel.SelectSelectorMode.DROPDOWN,
                    )
                )
            return sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=list(spec.options), mode=sel.SelectSelectorMode.DROPDOWN
                )
            )
        case "entity" | "entities":
            config: dict[str, Any] = {"multiple": spec.kind == ENTITIES}
            if spec.domains:
                config["domain"] = list(spec.domains)
            if spec.device_classes and len(spec.domains) == 1:
                config["device_class"] = list(spec.device_classes)
            return sel.EntitySelector(sel.EntitySelectorConfig(**config))
        case "elements":
            options = [
                sel.SelectOptionDict(value=e.id, label=hub.title(e))
                for e in hub.query(spec.element_type)
            ]
            return sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=options, multiple=True, mode=sel.SelectSelectorMode.DROPDOWN
                )
            )
        case _:
            return sel.TextSelector()


def place_schema(
    hub: RoomProperties,
    ptype: PropertyType,
    scope: str,
    element_id: str | None,
    *,
    required: bool,
) -> dict[Any, Any]:
    """Return the fields for name, area(s), floors and the parent."""
    fields: dict[Any, Any] = {vol.Optional(ATTR_NAME): sel.TextSelector()}
    marker = vol.Required if required else vol.Optional
    if scope == SCOPE_ROOM:
        fields[marker(AREA)] = sel.AreaSelector()
    elif scope == SCOPE_GROUP:
        fields[vol.Optional(AREAS)] = sel.AreaSelector(sel.AreaSelectorConfig(multiple=True))
        fields[vol.Optional(FLOORS)] = sel.FloorSelector(sel.FloorSelectorConfig(multiple=True))
    excluded = _descendants(hub, element_id) if element_id else set()
    parents = [
        sel.SelectOptionDict(value=e.id, label=hub.title(e))
        for e in hub.query(ptype.key)
        if e.scope in (SCOPE_GROUP, SCOPE_CENTRAL) and e.id not in excluded
    ]
    if parents:
        fields[vol.Optional(PARENT)] = sel.SelectSelector(
            sel.SelectSelectorConfig(options=parents, mode=sel.SelectSelectorMode.DROPDOWN)
        )
    return fields


def element_schema(
    hub: RoomProperties,
    ptype: PropertyType,
    scope: str,
    values: Mapping[str, Any],
    *,
    only: Iterable[str] | None = None,
    strict: bool = True,
    element_id: str | None = None,
) -> vol.Schema:
    """Return the form of an element.

    only: just these fields (envelope "area_ids" included), e.g. the missing ones.
    strict: required fields must be filled; else everything may stay empty.
    """
    wanted = set(only) if only is not None else None
    fields: dict[Any, Any] = {}
    place = place_schema(hub, ptype, scope, element_id, required=strict)
    for key, value in place.items():
        name = key.schema
        if wanted is None or (
            (name in (AREA, AREAS, FLOORS) and ATTR_AREA_IDS in wanted)
            or (name == ATTR_NAME and ATTR_NAME in wanted)
        ):
            fields[key] = value
    for spec in visible(ptype, values):
        if wanted is not None and spec.key not in wanted:
            continue
        key = schema_key(ptype, spec)
        # Conditionally required fields are checked by the flow: the condition
        # may change in the same form.
        required = spec.required or scope in SCOPE_REQUIRED.get((ptype.key, spec.key), ())
        marker = vol.Required if strict and required else vol.Optional
        default = spec.default_value(hub.entry.options)
        if default is not None and marker is vol.Required:
            fields[marker(key, default=default)] = field_selector(hub, ptype, spec)
        else:
            fields[marker(key)] = field_selector(hub, ptype, spec)
    if wanted is None:
        fields[vol.Optional(ATTR_NOTES)] = sel.TextSelector(sel.TextSelectorConfig(multiline=True))
    return vol.Schema(fields)


def form_values(ptype: PropertyType, element: Element | None, values: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return the current values of an element, keyed as in the form."""
    found: dict[str, Any] = {}
    source: Mapping[str, Any] = values if values is not None else (element.attributes if element else {})
    for spec in ptype.fields:
        if (value := source.get(spec.key)) is not None:
            found[schema_key(ptype, spec)] = value
    if element is not None:
        if element.name:
            found[ATTR_NAME] = element.name
        if element.notes:
            found[ATTR_NOTES] = element.notes
        if element.scope == SCOPE_ROOM and element.area_ids:
            found[AREA] = element.area_ids[0]
        elif element.scope == SCOPE_GROUP:
            if element.area_ids:
                found[AREAS] = list(element.area_ids)
            if element.floor_ids:
                found[FLOORS] = list(element.floor_ids)
        if element.parent_id:
            found[PARENT] = element.parent_id
    return found


def parse(
    ptype: PropertyType, scope: str, user_input: Mapping[str, Any], shown: Iterable[str] | None = None
) -> dict[str, Any]:
    """Return the values of a submitted form: envelope and attributes.

    shown: keys of the form; fields of the form left empty become None.
    """
    keys = set(shown) if shown is not None else set(user_input)
    values: dict[str, Any] = {}
    if ATTR_NAME in keys:
        values[ATTR_NAME] = (user_input.get(ATTR_NAME) or "").strip() or None
    if ATTR_NOTES in keys:
        values[ATTR_NOTES] = (user_input.get(ATTR_NOTES) or "").strip() or None
    if AREA in keys:
        area = user_input.get(AREA)
        values[ATTR_AREA_IDS] = [area] if area else []
    if AREAS in keys:
        values[ATTR_AREA_IDS] = sorted(user_input.get(AREAS) or [])
    if FLOORS in keys:
        values[ATTR_FLOOR_IDS] = sorted(user_input.get(FLOORS) or [])
    if PARENT in keys:
        values[ATTR_PARENT_ID] = user_input.get(PARENT) or None
    for spec in ptype.fields:
        key = schema_key(ptype, spec)
        if key in keys:
            values[spec.key] = clean_value(spec, user_input.get(key))
    return values


def schema_keys(schema: vol.Schema) -> list[str]:
    """Return the keys of a form."""
    return [str(k.schema) for k in schema.schema]

