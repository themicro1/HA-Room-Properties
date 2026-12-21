"""Names used in titles of subentries (forms are translated by Home Assistant)."""

from __future__ import annotations

from collections.abc import Iterable

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.translation import (
    async_get_cached_translations,
    async_get_translations,
)

from .const import DOMAIN

TYPE_LABELS = {
    "de": {
        "window": "Fenster",
        "shading": "Behang",
        "climate": "Heizen/Kühlen",
        "ventilation": "Lüftung",
        "room": "Raumdaten",
        "connection": "Raumverbindung",
        "air_treatment": "Luftbehandlung",
    },
    "en": {
        "window": "Window",
        "shading": "Shading",
        "climate": "Heating/cooling",
        "ventilation": "Ventilation",
        "room": "Room data",
        "connection": "Room connection",
        "air_treatment": "Air treatment",
    },
}
HOUSE = {"de": "Haus", "en": "House"}
UNASSIGNED = {"de": "ohne Bereich", "en": "no area"}


def language(code: str | None) -> str:
    """Return the language of the titles."""
    return "de" if (code or "").startswith("de") else "en"


# Form fields named in texts, e.g. "missing: direction". Their labels are
# the ones of the forms, so each name exists once, in the translations.
_FIELD_KEYS = {"area_ids": "areas", "floor_ids": "floors", "parent_id": "parent"}
_LABEL_PREFIX = "component.ha_room_properties.config.step.review_complete.data."


async def async_load_field_labels(hass: HomeAssistant) -> None:
    """Load the labels of the form fields into the cache."""
    await async_get_translations(hass, hass.config.language, "config", {DOMAIN})


@callback
def field_labels(hass: HomeAssistant, keys: Iterable[str]) -> str:
    """Return the labels of form fields, as shown in the forms."""
    cached = async_get_cached_translations(hass, hass.config.language, "config", DOMAIN)
    names = []
    for key in keys:
        key = _FIELD_KEYS.get(key, key)
        names.append(cached.get(_LABEL_PREFIX + key, key))
    return ", ".join(names)
