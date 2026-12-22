"""WebSocket commands, for cards and other integrations."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import (
    API_VERSION_COMPATIBLE,
    API_VERSION_CURRENT,
    DOMAIN,
    SIGNAL_SUGGESTIONS,
)
from .panel_api import async_register_panel_commands

# Sent with every result; "api_version" is the current version
VERSIONS = {"api_version": API_VERSION_CURRENT, "api_compatible": API_VERSION_COMPATIBLE}


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_types)
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_query)
    websocket_api.async_register_command(hass, ws_aliases)
    websocket_api.async_register_command(hass, ws_version)
    async_register_panel_commands(hass)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/types"})
@callback
def ws_types(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the types switched on, with their fields."""
    from . import api

    connection.send_result(msg["id"], {**VERSIONS, "types": api.get_types(hass)})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/subscribe", vol.Optional("types"): [str]}
)
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the types and areas of every change; {"suggestions": true} when read again.

    With types (names or aliases) only changes of those types are sent.
    """
    from . import api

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
        api.async_subscribe(hass, _updated, msg.get("types")),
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
            **VERSIONS,
            "element_type": query.resolve_type(hass, element_type) if element_type else None,
            "elements": [r.as_dict() for r in found],
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/aliases"})
@callback
def ws_aliases(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Return the "also called" table."""
    from . import query

    connection.send_result(msg["id"], {**VERSIONS, **query.aliases_view(hass)})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/version"})
@callback
def ws_version(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Return the current and the compatible API version."""
    connection.send_result(msg["id"], {"current": API_VERSION_CURRENT, "compatible": API_VERSION_COMPATIBLE})
