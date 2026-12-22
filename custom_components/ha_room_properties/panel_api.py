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

from .const import (
    ATTR_AREA_IDS,
    ATTR_FLOOR_IDS,
    CONF_GLAZING,
    DOMAIN,
    SCOPE_GROUP,
)
from .forms import Labels, parents, parse, type_view
from .hub import RoomProperties
from .labels import TYPE_LABELS, language
from .model import Element, new_element, user_values
from .property_types import missing_fields
from .suggestions import ACTIONS, SuggestionError, Suggestions

P = f"{DOMAIN}/panel"


@callback
def async_register_panel_commands(hass: HomeAssistant) -> None:
    """Register the commands of the panel."""
    for command in (ws_state, ws_save, ws_delete, ws_suggestions, ws_answer, ws_accept_all, ws_unignore, ws_rescan):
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
    types = [
        type_view(hub, t, labels, names.get(t.key) if t.builtin else (t.name or t.key))
        for t in hub.types.values()
    ]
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
