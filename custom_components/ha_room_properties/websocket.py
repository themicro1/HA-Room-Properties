"""WebSocket commands, for cards and other integrations."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import API_VERSION, DOMAIN, SIGNAL_SUGGESTIONS, SIGNAL_UPDATED
from .panel_api import async_register_panel_commands


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_list)
    websocket_api.async_register_command(hass, ws_types)
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_query)
    websocket_api.async_register_command(hass, ws_aliases)
    async_register_panel_commands(hass)


def _list(hass: HomeAssistant, type_key: str | None, area_id: str | None) -> list[dict[str, Any]]:
    from . import api

    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        return []
    hub = entries[0].runtime_data
    return [api.view(hub, e) for e in hub.query(type_key, area_id)]


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/list",
        vol.Optional("element_type"): str,
        vol.Optional("area_id"): str,
    }
)
@callback
def ws_list(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the elements, optionally of one type and one area."""
    connection.send_result(
        msg["id"],
        {
            "api_version": API_VERSION,
            "elements": _list(hass, msg.get("element_type"), msg.get("area_id")),
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/types"})
@callback
def ws_types(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the types switched on, with their fields."""
    from . import api

    connection.send_result(msg["id"], {"api_version": API_VERSION, "types": api.get_types(hass)})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the types and areas of every change; {"suggestions": true} when read again."""

    @callback
    def _updated(update: Any) -> None:
        connection.send_message(
            websocket_api.event_message(
                msg["id"],
                {"types": sorted(update.types), "area_ids": sorted(update.area_ids)},
            )
        )

    @callback
    def _suggestions() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {"suggestions": True}))

    remove = [
        async_dispatcher_connect(hass, SIGNAL_UPDATED, _updated),
        async_dispatcher_connect(hass, SIGNAL_SUGGESTIONS, _suggestions),
    ]

    @callback
    def _unsubscribe() -> None:
        for unsubscribe in remove:
            unsubscribe()

    connection.subscriptions[msg["id"]] = _unsubscribe
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/query",
        vol.Optional("element_type"): str,
        vol.Optional("fields"): [str],
        vol.Optional("area_id"): str,
        vol.Optional("element_id"): str,
        vol.Optional("include_shared", default=True): bool,
    }
)
@callback
def ws_query(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Return elements with the values asked for by name; unknown names come back in "unknown"."""
    from . import query

    found = query.query(
        hass,
        msg.get("element_type"),
        msg.get("fields"),
        area_id=msg.get("area_id"),
        element_id=msg.get("element_id"),
        include_shared=msg["include_shared"],
    )
    element_type = msg.get("element_type")
    connection.send_result(
        msg["id"],
        {
            "api_version": API_VERSION,
            "element_type": query.resolve_type(hass, element_type) if element_type else None,
            "elements": [r.as_dict() for r in found],
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/aliases"})
@callback
def ws_aliases(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Return the "also called" table."""
    from . import query

    connection.send_result(msg["id"], {"api_version": API_VERSION, **query.aliases_view(hass)})
