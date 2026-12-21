"""Diagnostics."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION
from .hub import RoomPropertiesConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: RoomPropertiesConfigEntry
) -> dict[str, Any]:
    """Return the options, every element and the waiting suggestions."""
    hub = entry.runtime_data
    return {
        "version": VERSION,
        "options": dict(entry.options),
        "types": sorted(hub.types),
        "elements": [
            {
                "title": hub.title(e),
                "missing": hub.missing(e),
                "data": e.to_data(),
            }
            for e in hub.elements.values()
        ],
        "suggestions": [
            {
                "kind": p.kind,
                "element": p.element_id,
                "source_key": p.source_key,
                "field": p.field,
                "value": p.value,
                "source": p.source,
                "label": p.label,
            }
            for p in hub.open_questions()
        ],
    }
