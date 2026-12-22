"""Managing the property types and the settings: switching on and off, own types.

Pure functions on the options of the config entry; the panel and the options
flow both use them. Elements of a switched-off or removed type stay stored.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .const import (
    CONF_ATTRIBUTE_NAMES,
    CONF_CUSTOM_TYPES,
    CONF_ENABLED_TYPES,
    CONF_GLAZING,
    CONF_NAME_WORDS,
    CONF_SOURCES,
    CONF_SOURCES_OFFERED,
    CUSTOM_PREFIX,
    DEFAULT_ATTRIBUTE_NAMES,
    SCOPE_CENTRAL,
    SCOPE_GROUP,
    SCOPE_ROOM,
)
from .property_types import (
    BUILTIN_TYPES,
    CARDINALITY_MULTIPLE,
    CARDINALITY_SINGLE,
    CUSTOM_FIELD_KINDS,
    ENTITIES,
    ENTITY,
    SELECT,
    all_types,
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


def save_settings(
    options: Mapping[str, Any], data: Mapping[str, Any], reader_keys: list[str] | None = None
) -> dict[str, Any]:
    """Return options with new settings; only the keys sent change."""
    new = dict(options)
    if CONF_GLAZING in data:
        new[CONF_GLAZING] = data[CONF_GLAZING]
    if CONF_ATTRIBUTE_NAMES in data:
        current = {**DEFAULT_ATTRIBUTE_NAMES, **(options.get(CONF_ATTRIBUTE_NAMES) or {})}
        sent = data[CONF_ATTRIBUTE_NAMES] or {}
        # Only the names sent change; an empty name means: do not read it
        new[CONF_ATTRIBUTE_NAMES] = {
            key: str(sent[key] or "").strip() if key in sent else current[key] for key in DEFAULT_ATTRIBUTE_NAMES
        }
    if CONF_SOURCES in data:
        new[CONF_SOURCES] = list(data[CONF_SOURCES] or [])
        if reader_keys is not None:
            # Sources registered later are on until switched off
            new[CONF_SOURCES_OFFERED] = list(reader_keys)
    if CONF_NAME_WORDS in data:
        new[CONF_NAME_WORDS] = str(data[CONF_NAME_WORDS] or "")
    return new


def settings_of(options: Mapping[str, Any], reader_keys: list[str]) -> dict[str, Any]:
    """Return the current settings as the panel shows them."""
    from .sources import is_enabled
    return {
        CONF_GLAZING: options.get(CONF_GLAZING),
        CONF_ATTRIBUTE_NAMES: {**DEFAULT_ATTRIBUTE_NAMES, **(options.get(CONF_ATTRIBUTE_NAMES) or {})},
        CONF_SOURCES: [key for key in reader_keys if is_enabled(key, options)],
        CONF_NAME_WORDS: options.get(CONF_NAME_WORDS, ""),
    }


def is_builtin(key: str) -> bool:
    """Return if a type is built in."""
    return key in BUILTIN_TYPES
