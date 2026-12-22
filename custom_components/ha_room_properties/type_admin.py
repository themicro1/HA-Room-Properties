"""Managing the property types and the settings: switching on and off, own types.

Pure functions on the options of the config entry; the panel and the options
flow both use them. Elements of a switched-off or removed type stay stored.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .const import (
    CONF_CUSTOM_TYPES,
    CONF_ENABLED_TYPES,
    CONF_FIELD_DEFAULTS,
    CONF_GLAZING,
    CUSTOM_PREFIX,
    SCOPE_CENTRAL,
    SCOPE_GROUP,
    SCOPE_ROOM,
)
from .const import DEFAULT_GLAZING as DEFAULT_GLAZING_VALUE
from .property_types import (
    BUILTIN_TYPES,
    CARDINALITY_MULTIPLE,
    CARDINALITY_SINGLE,
    CUSTOM_FIELD_KINDS,
    ELEMENTS,
    ENTITIES,
    ENTITY,
    SELECT,
    FieldSpec,
    PropertyType,
    all_types,
    clean_value,
    slug,
)

SCOPES = (SCOPE_ROOM, SCOPE_GROUP, SCOPE_CENTRAL)


class TypeDefinitionError(ValueError):
    """A definition that cannot be stored; the message is an error key."""


def enabled_keys(options: Mapping[str, Any]) -> list[str]:
    """Return the keys of the types switched on."""
    enabled = options.get(CONF_ENABLED_TYPES)
    return list(enabled) if enabled is not None else list(all_types(options))


def custom_definitions(options: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return the stored own types."""
    return [dict(t) for t in options.get(CONF_CUSTOM_TYPES, [])]


def set_enabled(options: Mapping[str, Any], key: str, enabled: bool) -> dict[str, Any]:
    """Return options with a type switched on or off."""
    if key not in all_types(options):
        raise TypeDefinitionError("unknown_type")
    keys = [k for k in enabled_keys(options) if k != key]
    if enabled:
        keys.append(key)
    order = list(all_types(options))
    return {**options, CONF_ENABLED_TYPES: sorted(set(keys), key=order.index)}


def _clean_field(item: Mapping[str, Any], taken: set[str]) -> dict[str, Any]:
    label = str(item.get("label") or "").strip()
    if not label:
        raise TypeDefinitionError("label_needed")
    kind = item.get("kind") or "text"
    if kind not in CUSTOM_FIELD_KINDS:
        raise TypeDefinitionError("invalid_kind")
    key = item.get("key") or slug(label)
    if key in taken:
        raise TypeDefinitionError("field_exists")
    field: dict[str, Any] = {"key": key, "label": label, "kind": kind, "required": bool(item.get("required"))}
    if unit := str(item.get("unit") or "").strip():
        field["unit"] = unit
    options = item.get("options") or []
    if isinstance(options, str):
        options = options.split(",")
    options = [str(o).strip() for o in options if str(o).strip()]
    if kind == SELECT:
        if not options:
            raise TypeDefinitionError("options_needed")
        field["options"] = options
    if kind in (ENTITY, ENTITIES):
        domains = item.get("domains") or []
        if isinstance(domains, str):
            domains = domains.split(",")
        field["domains"] = [str(d).strip() for d in domains if str(d).strip()]
    if kind == ELEMENTS:
        # Links to elements of one type; that type shows them the other way round too
        element_type = str(item.get("element_type") or "").strip()
        if not element_type:
            raise TypeDefinitionError("element_type_needed")
        field["element_type"] = element_type
    return field


def save_custom(options: Mapping[str, Any], data: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
    """Return options with an own type added or changed, and its key."""
    name = str(data.get("name") or "").strip()
    if not name:
        raise TypeDefinitionError("name_needed")
    types = custom_definitions(options)
    key = data.get("key")
    if key:
        if not any(t["key"] == key for t in types):
            raise TypeDefinitionError("unknown_type")
    else:
        taken = set(all_types(options))
        key = base = f"{CUSTOM_PREFIX}{slug(name)}"
        number = 2
        while key in taken:
            key = f"{base}_{number}"
            number += 1
    fields: list[dict[str, Any]] = []
    taken_fields: set[str] = set()
    for item in data.get("fields") or []:
        field = _clean_field(item, taken_fields)
        taken_fields.add(field["key"])
        fields.append(field)
    scopes = [s for s in data.get("scopes") or [SCOPE_ROOM] if s in SCOPES] or [SCOPE_ROOM]
    cardinality = data.get("cardinality") or CARDINALITY_MULTIPLE
    if cardinality not in (CARDINALITY_MULTIPLE, CARDINALITY_SINGLE):
        raise TypeDefinitionError("invalid_cardinality")
    definition = {
        "key": key,
        "name": name,
        "cardinality": cardinality,
        "scopes": scopes,
        "icon": data.get("icon") or "mdi:tag-outline",
        "fields": fields,
    }
    types = [t for t in types if t["key"] != key] + [definition]
    new = {**options, CONF_CUSTOM_TYPES: types}
    if not data.get("key"):
        new[CONF_ENABLED_TYPES] = [*enabled_keys(options), key]
    return new, key


def delete_custom(options: Mapping[str, Any], key: str) -> dict[str, Any]:
    """Return options without an own type; its elements stay stored but hidden."""
    types = custom_definitions(options)
    if not any(t["key"] == key for t in types):
        raise TypeDefinitionError("unknown_type")
    return {
        **options,
        CONF_CUSTOM_TYPES: [t for t in types if t["key"] != key],
        CONF_ENABLED_TYPES: [k for k in enabled_keys(options) if k != key],
    }


def is_builtin(key: str) -> bool:
    """Return if a type is built in."""
    return key in BUILTIN_TYPES


# Kinds a default can be set for; entities and links belong to one element
DEFAULT_KINDS = ("number", "text", "bool", "select")


def can_default(spec: FieldSpec) -> bool:
    """Return if the user may set a default for a field."""
    return spec.kind in DEFAULT_KINDS and not spec.identity


def builtin_default(ptype: PropertyType, spec: FieldSpec) -> Any:
    """Return the default a field has without the user's."""
    if ptype.key == "window" and spec.key == "glazing":
        return DEFAULT_GLAZING_VALUE
    return None if callable(spec.default) else spec.default


def own_default(options: Mapping[str, Any], ptype: PropertyType, spec: FieldSpec) -> Any:
    """Return the user's default of a field, None if none."""
    if ptype.key == "window" and spec.key == "glazing":
        return options.get(CONF_GLAZING)
    return (options.get(CONF_FIELD_DEFAULTS) or {}).get(ptype.key, {}).get(spec.key)


def save_defaults(options: Mapping[str, Any], key: str, values: Mapping[str, Any]) -> dict[str, Any]:
    """Return options with the user's defaults of a type; an empty value removes one."""
    ptype = all_types(options).get(key)
    if ptype is None:
        raise TypeDefinitionError("unknown_type")
    new = dict(options)
    defaults = {t: dict(v) for t, v in (options.get(CONF_FIELD_DEFAULTS) or {}).items()}
    own = defaults.get(key, {})
    for name, value in values.items():
        spec = ptype.field(name)
        if spec is None or not can_default(spec):
            raise TypeDefinitionError("invalid_default")
        value = clean_value(spec, value)
        if key == "window" and name == "glazing":
            # The default glazing is the setting the sources use as well
            new[CONF_GLAZING] = value or DEFAULT_GLAZING_VALUE
            continue
        if value is None:
            own.pop(name, None)
        else:
            own[name] = value
    if own:
        defaults[key] = own
    else:
        defaults.pop(key, None)
    new[CONF_FIELD_DEFAULTS] = defaults
    return new
