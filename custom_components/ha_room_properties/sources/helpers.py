"""Small helpers shared by the readers."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from ..property_types import CONTACT_CLASSES, SHADING_CLASSES

# Device class of a blind -> kind of shading
SHADING_KIND = {
    "shutter": "roller_shutter",
    "blind": "venetian_blind",
    "shade": "roller_blind",
    "awning": "awning",
    "curtain": "curtain",
}


# Words in a name that tell the kind better than the device class
# (blind actuators report "blind" for roller shutters too); most specific first
SHADING_WORDS = (
    ("raffstore", "raffstore"),
    ("jalousie", "venetian_blind"),
    ("plissee", "pleated_blind"),
    ("senkrechtmarkise", "vertical_awning"),
    ("markise", "awning"),
    ("klappladen", "shutters"),
    ("fensterladen", "shutters"),
    ("vorhang", "curtain"),
    ("rollladen", "roller_shutter"),
    ("rolladen", "roller_shutter"),
    ("rolllade", "roller_shutter"),
    ("rollo", "roller_blind"),
    ("shutter", "roller_shutter"),
    ("venetian", "venetian_blind"),
    ("awning", "awning"),
    ("curtain", "curtain"),
)


def shading_kind(hass: HomeAssistant, entity_id: str) -> str:
    """Return the kind of a shading: from its name, else its device class."""
    name = f"{entity_id} {entity_name(hass, entity_id)}".lower()
    for word, kind in SHADING_WORDS:
        if word in name:
            return kind
    return SHADING_KIND.get(device_class_of(hass, entity_id) or "", "roller_shutter")


def device_class_of(hass: HomeAssistant, entity_id: str) -> str | None:
    """Return the device class of an entity, from its state or the registry."""
    if (state := hass.states.get(entity_id)) is not None and (
        device_class := state.attributes.get("device_class")
    ):
        return str(device_class)
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    return entry.device_class or entry.original_device_class


def is_combined_sensor(hass: HomeAssistant, entity_id: str) -> bool:
    """Return if a sensor reports open, tilted and closed in one state."""
    if not entity_id.startswith("sensor."):
        return False
    state = hass.states.get(entity_id)
    options = [str(o).casefold() for o in (state.attributes.get("options") or [])] if state else []
    return any("tilt" in o for o in options)


def role_of(hass: HomeAssistant, entity_id: str, *, strict: bool = False) -> str | None:
    """Return the field of a window or blind an entity belongs to.

    "contacts_open", "contacts_combined", "actuators", "cover" or None.
    strict: a contact needs a device class window, door or opening (else
    every binary sensor of an area would be a window).
    """
    domain = entity_id.split(".", 1)[0]
    device_class = device_class_of(hass, entity_id)
    if domain == "binary_sensor":
        allowed = CONTACT_CLASSES if strict else (*CONTACT_CLASSES, None)
        return "contacts_open" if device_class in allowed else None
    if domain == "sensor":
        return "contacts_combined" if is_combined_sensor(hass, entity_id) else None
    if domain == "cover":
        if device_class == "window":
            return "actuators"
        if device_class in (*SHADING_CLASSES, None) and _looks_like_fan(entity_name(hass, entity_id)):
            # Fans are often wired to blind actuators (which report "blind"); they are no shading
            return None
        return "cover" if device_class in (*SHADING_CLASSES, None) else None
    return None


# Words in the name of a cover that make it a fan, whatever its device class
FAN_WORDS = ("lüfter", "luefter", "lufter", "ventilator", "lüftung", "lueftung", "fan")


def _looks_like_fan(name: str) -> bool:
    words = name.lower().replace("_", " ")
    return any(word in words for word in FAN_WORDS)


def area_of(hass: HomeAssistant, entity_id: str) -> str | None:
    """Return the area of an entity or of its device."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    if entry.area_id:
        return entry.area_id
    device = dr.async_get(hass).async_get(entry.device_id) if entry.device_id else None
    return device.area_id if device else None


def area_name(hass: HomeAssistant, area_id: str | None) -> str:
    """Return the name of an area, or its id."""
    if not area_id:
        return "?"
    area = ar.async_get(hass).async_get_area(area_id)
    return area.name if area else area_id


def entity_name(hass: HomeAssistant, entity_id: str) -> str:
    """Return the name shown for an entity."""
    if (state := hass.states.get(entity_id)) is not None and state.name:
        return state.name
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and (entry.name or entry.original_name):
        return entry.name or entry.original_name or entity_id
    return entity_id.split(".", 1)[-1].replace("_", " ")
