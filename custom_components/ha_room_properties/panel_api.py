"""WebSocket commands of the panel and the card: elements, changes, suggestions.

Reading (state) is for every user, as the card shows the rooms to everyone;
everything else is for admins. Consumers read with api.py or the query command in websocket.py.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.translation import async_get_translations

from . import type_admin
from .const import (
    ATTR_AREA_IDS,
    ATTR_FLOOR_IDS,
    CONF_GLAZING,
    DOMAIN,
    SCOPE_GROUP,
)
from . import links
from .forms import Labels, element_label, parents, parse, type_view
from .hub import RoomProperties
from .labels import TYPE_LABELS, language
from .model import Element, new_element, user_values
from .property_types import missing_fields
from .suggestions import ACTIONS, SuggestionError, Suggestions

P = f"{DOMAIN}/panel"


@callback
def async_register_panel_commands(hass: HomeAssistant) -> None:
    """Register the commands of the panel."""
    for command in (
        ws_state, ws_save, ws_delete, ws_suggestions, ws_answer, ws_accept_all, ws_unignore, ws_rescan,
        ws_types, ws_type_enable, ws_type_save, ws_type_delete, ws_type_defaults,
    ):  # fmt: skip
        websocket_api.async_register_command(hass, command)


def _hub(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg_id: int) -> RoomProperties | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg_id, "not_loaded", "Room Properties is not set up")
        return None
    return entries[0].runtime_data


def element_view(hub: RoomProperties, element: Element) -> dict[str, Any]:
    """Return an element for the panel: stored data, title and what is missing."""
    from . import views

    return {
        **element.to_data(),
        "title": hub.title(element),
        "missing": hub.missing(element),
        "resolved": views.view(hub, element),
        "parents": parents(hub, element.type, element.id),
        # The other end of links kept by other elements, by link name
        "links": links.current(hub, element),
    }


async def _labels(hass: HomeAssistant, lang: str) -> Labels:
    return Labels(await async_get_translations(hass, lang, "selector", {DOMAIN}))


@websocket_api.websocket_command({vol.Required("type"): f"{P}/state", vol.Optional("language"): str})
@websocket_api.async_response
async def ws_state(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Return the types and all elements; for every user, the card shows them."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    lang = msg.get("language") or hass.config.language
    labels = await _labels(hass, lang)
    names = TYPE_LABELS[language(lang)]
    type_label = {t.key: names.get(t.key) if t.builtin else (t.name or t.key) for t in hub.types.values()}
    types = [type_view(hub, t, labels, type_label[t.key]) for t in hub.types.values()]
    for view in types:
        view["links"] = []
        for back in links.backs(hub, view["key"]):
            source = hub.types[back.source_type]
            spec = source.field(back.field)
            field_label = labels.field(source, spec) if spec else ""
            view["links"].append(
                {
                    "name": back.name,
                    "label": links.label(hub, back, language(lang), type_label[back.source_type], field_label),
                    "options": links.choices(hub, back, None, lambda e: element_label(hub, labels, e)),
                }
            )
    connection.send_result(
        msg["id"],
        {
            "types": types,
            "elements": [element_view(hub, e) for e in hub.elements.values() if e.type in hub.types],
            "suggestions": len(hub.open_questions()),
            "glazing": hub.entry.options.get(CONF_GLAZING),
            "new_parents": {t.key: parents(hub, t.key, None) for t in hub.types.values()},
        },
    )


def _check(hub: RoomProperties, element: Element) -> str | None:
    ptype = hub.types[element.type]
    if element.scope == SCOPE_GROUP and not element.floor_ids and len(element.area_ids) < ptype.min_areas:
        return "areas_needed"
    if ptype.cardinality == "single" and element.area_ids:
        for other in hub.query(ptype.key, include_shared=False):
            if other.id != element.id and set(other.area_ids) & set(element.area_ids):
                return "already_defined"
    if missing_fields(ptype, element.scope, element.attributes) and any(
        spec.required_if and spec.is_required(element.attributes) and element.attributes.get(spec.key) is None
        for spec in ptype.fields
    ):
        # E.g. own glazing: U and g value are needed then.
        return "fields_missing"
    return None


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{P}/save",
        vol.Optional("element_id"): str,
        vol.Required("element_type"): str,
        vol.Required("scope"): str,
        vol.Required("values"): dict,
        vol.Optional("links"): dict,
    }
)
@callback
def ws_save(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Add or change an element; what the user enters is marked as theirs."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    ptype = hub.types.get(msg["element_type"])
    if ptype is None or msg["scope"] not in ptype.scopes:
        connection.send_error(msg["id"], "invalid", "Unknown type or scope")
        return
    if element_id := msg.get("element_id"):
        element = hub.get(element_id)
        if element is None or element.type != ptype.key:
            connection.send_error(msg["id"], "not_found", "Unknown element")
            return
    else:
        element = new_element(ptype.key, ptype.version)
    values = parse(ptype, msg["scope"], msg["values"])
    if msg["scope"] != element.scope:
        values.setdefault(ATTR_AREA_IDS, [])
        values.setdefault(ATTR_FLOOR_IDS, [])
    element = user_values(replace(element, scope=msg["scope"]), values)
    if error := _check(hub, element):
        connection.send_error(msg["id"], error, error)
        return
    hub.async_save(element)
    if msg.get("links"):
        links.apply(hub, element, msg["links"])
    connection.send_result(msg["id"], element_view(hub, element))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{P}/delete", vol.Required("element_id"): str})
@callback
def ws_delete(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Delete an element; its sources go on the ignore list."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    hub.async_remove(msg["element_id"])
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{P}/suggestions"})
@callback
def ws_suggestions(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Return the open suggestions and the ignore list."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    connection.send_result(msg["id"], Suggestions(hub).view())


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{P}/answer",
        vol.Required("suggestion_id"): str,
        vol.Required("action"): vol.In(ACTIONS),
        vol.Optional("area_id"): str,
    }
)
@websocket_api.async_response
async def ws_answer(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Take, merge or ignore a suggestion; returns the suggestions left."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    try:
        Suggestions(hub).answer(msg["suggestion_id"], msg["action"], area_id=msg.get("area_id"))
    except SuggestionError:
        connection.send_error(msg["id"], "outdated", "The suggestion is no longer open")
        return
    await hub.async_scan()
    connection.send_result(msg["id"], Suggestions(hub).view())


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{P}/accept_all"})
@websocket_api.async_response
async def ws_accept_all(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Take every clear suggestion; returns the suggestions left."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    Suggestions(hub).accept_all()
    await hub.async_scan()
    connection.send_result(msg["id"], Suggestions(hub).view())


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{P}/unignore", vol.Required("index"): int})
@websocket_api.async_response
async def ws_unignore(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Take an entry off the ignore list; its suggestion comes back."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    hub.unignore(msg["index"])
    await hub.async_scan()
    connection.send_result(msg["id"], Suggestions(hub).view())


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{P}/rescan"})
@websocket_api.async_response
async def ws_rescan(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Read the sources now."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    await hub.async_scan()
    connection.send_result(msg["id"], Suggestions(hub).view())


# Property types and settings


def _choices(labels: Labels, table: str, values: list[str]) -> list[dict[str, str]]:
    return [{"value": v, "label": labels.raw(f"{table}.options.{v}", v)} for v in values]


async def _types_view(hass: HomeAssistant, hub: RoomProperties, lang: str) -> dict[str, Any]:
    from .const import CUSTOM_PREFIX
    from .property_types import (
        CARDINALITY_MULTIPLE,
        CARDINALITY_SINGLE,
        CUSTOM_FIELD_KINDS,
    )

    labels = await _labels(hass, lang)
    names = TYPE_LABELS[language(lang)]
    options = hub.entry.options
    enabled = set(type_admin.enabled_keys(options))
    definitions = {d["key"]: d for d in type_admin.custom_definitions(options)}
    used = {}
    for element in hub.elements.values():
        used[element.type] = used.get(element.type, 0) + 1
    kind_labels = {k: labels.raw(f"field_kind.options.{k}", k) for k in ("number", "text", "bool", "select", "entity", "entities", "elements")}
    types = []
    for key, ptype in hub.all_types.items():
        label = names.get(key) if ptype.builtin else (ptype.name or key)
        view = type_view(hub, ptype, labels, label)
        fields = []
        for spec, field in zip(ptype.fields, view["fields"], strict=True):
            select = field["selector"].get("select") or {}
            fields.append(
                {
                    "name": spec.key,
                    "label": field["label"],
                    "description": field["description"],
                    "kind": spec.kind,
                    "kind_label": kind_labels.get(spec.kind, labels.raw("field_kind.options.elements", spec.kind)),
                    "unit": spec.unit,
                    "min": spec.min,
                    "max": spec.max,
                    "required": spec.required,
                    "allowed": [o["label"] for o in select.get("options", [])] if spec.kind == "select" else [],
                    "domains": list(spec.domains),
                    "selector": field["selector"],
                    "can_default": type_admin.can_default(spec),
                    "builtin_default": type_admin.builtin_default(ptype, spec),
                    "own_default": type_admin.own_default(options, ptype, spec),
                }
            )
        types.append(
            {
                "key": key,
                "label": label,
                "icon": ptype.icon,
                "builtin": ptype.builtin,
                "enabled": key in enabled,
                "field_count": len(ptype.fields),
                "fields": fields,
                "elements": used.get(key, 0),
                "definition": definitions.get(key) if key.startswith(CUSTOM_PREFIX) else None,
            }
        )
    return {
        "types": types,
        "kinds": _choices(labels, "field_kind", list(CUSTOM_FIELD_KINDS)),
        # What an own links field may point to
        "element_types": [
            {"value": key, "label": names.get(key) if ptype.builtin else (ptype.name or key)}
            for key, ptype in hub.all_types.items()
        ],
        "cardinality": _choices(labels, "cardinality", [CARDINALITY_MULTIPLE, CARDINALITY_SINGLE]),
        "scopes": [{"value": s, "label": labels.scope(s)} for s in type_admin.SCOPES],
    }


async def _apply(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], change: Any
) -> None:
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    try:
        options = change(dict(hub.entry.options))
    except type_admin.TypeDefinitionError as err:
        connection.send_error(msg["id"], str(err), str(err))
        return
    if isinstance(options, tuple):
        options = options[0]
    hass.config_entries.async_update_entry(hub.entry, options=options)
    hub.async_entry_updated()
    connection.send_result(msg["id"], await _types_view(hass, hub, msg.get("language") or hass.config.language))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{P}/types", vol.Optional("language"): str})
@websocket_api.async_response
async def ws_types(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Return every type, switched on or not, and the settings."""
    if (hub := _hub(hass, connection, msg["id"])) is None:
        return
    connection.send_result(msg["id"], await _types_view(hass, hub, msg.get("language") or hass.config.language))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{P}/type_enable",
        vol.Required("key"): str,
        vol.Required("enabled"): bool,
        vol.Optional("language"): str,
    }
)
@websocket_api.async_response
async def ws_type_enable(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Switch a type on or off; its elements stay stored."""
    await _apply(hass, connection, msg, lambda o: type_admin.set_enabled(o, msg["key"], msg["enabled"]))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{P}/type_save", vol.Required("definition"): dict, vol.Optional("language"): str}
)
@websocket_api.async_response
async def ws_type_save(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Add or change an own type."""
    await _apply(hass, connection, msg, lambda o: type_admin.save_custom(o, msg["definition"]))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{P}/type_delete", vol.Required("key"): str, vol.Optional("language"): str}
)
@websocket_api.async_response
async def ws_type_delete(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Remove an own type; its elements stay stored but hidden."""
    await _apply(hass, connection, msg, lambda o: type_admin.delete_custom(o, msg["key"]))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{P}/type_defaults",
        vol.Required("key"): str,
        vol.Required("defaults"): dict,
        vol.Optional("language"): str,
    }
)
@websocket_api.async_response
async def ws_type_defaults(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Set the user's defaults of a type's fields; an empty value removes one."""
    await _apply(hass, connection, msg, lambda o: type_admin.save_defaults(o, msg["key"], msg["defaults"]))
