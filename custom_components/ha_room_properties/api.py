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

Two versions: API_VERSION_CURRENT is raised for every new or changed
function, also for optional extensions. API_VERSION_COMPATIBLE is raised only
for breaking changes (something goes away or behaves differently). Compare
both with the versions you were built for, see check_version():

    match api.check_version(CURRENT, COMPATIBLE):
        case "newer": warn (first start, then once a day), keep working
        case "incompatible": warn as well and work with your stored values
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import API_VERSION_COMPATIBLE, API_VERSION_CURRENT, SIGNAL_UPDATED
from .hub import Update
from .sources import external as _external
from .sources.external import SourceElement
from .query import (
    UNKNOWN,
    Result,
    get_value,
    normalize,
    query,
    register_aliases,
    resolve_type,
)
from .views import hub_of, type_definition

__all__ = [
    "API_VERSION_COMPATIBLE",
    "API_VERSION_CURRENT",
    "SIGNAL_UPDATED",
    "UNKNOWN",
    "Result",
    "SourceElement",
    "Update",
    "async_query",
    "async_subscribe",
    "check_version",
    "get_types",
    "get_value",
    "is_loaded",
    "normalize",
    "query",
    "register_aliases",
    "register_source",
    "resolve_type",
    "source_changed",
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


@callback
def register_source(
    hass: HomeAssistant,
    key: str,
    name: str,
    get_elements: Callable[[HomeAssistant], list[SourceElement]],
) -> CALLBACK_TYPE:
    """Offer elements another integration knows about; returns the unregister callable.

    key: stable id of the source, usually the domain of the integration (no ":").
    get_elements: called on every scan (from the event loop) and returns
    SourceElement items; type and values by name like query().
    Room Properties merges them like its own sources: clear new elements
    (one area, no possible duplicate) are taken when the user allows it
    ("auto_add", on by default), others are suggested; missing values are
    filled in, user values never changed. Call
    source_changed() when the elements change. Works before Room Properties is
    set up; unregister when your config entry unloads.
    """
    return _external.register(hass, key, name, get_elements)


@callback
def source_changed(hass: HomeAssistant, key: str) -> None:
    """Tell Room Properties that the elements of a registered source changed."""
    _external.changed(hass, key)


def check_version(built_for_current: int, built_for_compatible: int) -> str:
    """Compare the versions a consumer was built for with these.

    "ok": same current version.
    "newer": the current version differs, the compatible one matches; warn, keep working.
    "incompatible": the compatible version differs; warn and use stored values.
    """
    if built_for_compatible != API_VERSION_COMPATIBLE:
        return "incompatible"
    if built_for_current != API_VERSION_CURRENT:
        return "newer"
    return "ok"


@callback
def async_subscribe(
    hass: HomeAssistant,
    on_update: Callable[[Update], None],
    types: Iterable[str] | None = None,
) -> CALLBACK_TYPE:
    """Call on_update when elements of the given types change; return the unsubscribe.

    types are names as in query, aliases included; unknown ones are left out.
    Without types every change is sent. Call it in the event loop; on_update
    runs there too.
    """
    wanted = None if types is None else {key for name in types if (key := resolve_type(hass, name)) is not None}

    @callback
    def _updated(update: Update) -> None:
        if wanted is None or wanted & update.types:
            on_update(update)

    return async_dispatcher_connect(hass, SIGNAL_UPDATED, _updated)
