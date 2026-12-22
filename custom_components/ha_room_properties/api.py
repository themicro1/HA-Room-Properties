"""Public interface for other integrations: ask for room properties by name.

Use only what is in this module. Check is_loaded() first:

    from custom_components.ha_room_properties import api

    if api.is_loaded(hass):
        for window in api.query(hass, "Fenster", ["Himmelsrichtung", "Neigung", "Rollladen"], area_id="bath"):
            window["Himmelsrichtung"]     # 181.0; None if known but not entered
            window["Kippsensor"]          # () if none entered
            window["Rahmenfarbe"]         # api.UNKNOWN if nobody knows the name, never an exception
        api.get_value(hass, window.id, "Öffnungskontakt")

Names are resolved through the "also called" table (docs/PROPERTIES.md);
integrations can add their own with register_aliases(). Unknown types,
elements and names are soft: empty results or UNKNOWN, no exceptions.

Changes are sent with the dispatcher signal SIGNAL_UPDATED; the payload is an
Update with the types and area ids concerned:

    async_dispatcher_connect(hass, api.SIGNAL_UPDATED, on_update)

API_VERSION is raised only when a name changes meaning or goes away; a
renamed field keeps its old name as an alias.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from homeassistant.core import HomeAssistant, callback

from .const import API_VERSION, SIGNAL_UPDATED
from .hub import Update
from .query import UNKNOWN, Result, get_value, normalize, query, register_aliases, resolve_type
from .views import hub_of, type_definition

__all__ = [
    "API_VERSION",
    "SIGNAL_UPDATED",
    "UNKNOWN",
    "Result",
    "Update",
    "async_query",
    "get_types",
    "get_value",
    "is_loaded",
    "normalize",
    "query",
    "register_aliases",
    "resolve_type",
]


@callback
def is_loaded(hass: HomeAssistant) -> bool:
    """Return if the room properties are set up and running."""
    return hub_of(hass) is not None


@callback
def get_types(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return the types switched on, with their fields (names, kinds, units, options)."""
    if (hub := hub_of(hass)) is None:
        return []
    return [type_definition(t) for t in hub.types.values()]


async def async_query(
    hass: HomeAssistant,
    element_type: str | None = None,
    fields: Iterable[str] | None = None,
    *,
    area_id: str | None = None,
    element_id: str | None = None,
    include_shared: bool = True,
) -> list[Result]:
    """Return elements with the values asked for by name, see query."""
    return query(
        hass, element_type, fields, area_id=area_id, element_id=element_id, include_shared=include_shared
    )
