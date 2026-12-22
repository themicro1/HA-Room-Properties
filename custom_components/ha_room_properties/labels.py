"""Names used in titles and lists (forms get their labels from the translations)."""

from __future__ import annotations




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
