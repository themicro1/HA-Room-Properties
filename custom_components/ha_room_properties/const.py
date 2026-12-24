"""Constants."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "ha_room_properties"
NAME: Final = "Room Properties"
VERSION: Final = "0.4.2"
# Version of the public API (api.py). Raised when a field changes meaning or
# goes away; new fields keep it.
# Raised for every new or changed function, also optional extensions
API_VERSION_CURRENT: Final = 4
# Raised only for breaking changes: something goes away or behaves differently
API_VERSION_COMPATIBLE: Final = 3
# Version of the stored data of the config entry
ENTRY_VERSION: Final = 1
# 2: elements in their own storage, no more subentries
ENTRY_MINOR_VERSION: Final = 2

# Sent on every change with an Update (types and area ids concerned)
SIGNAL_UPDATED: Final = f"{DOMAIN}_updated"
# Sent when the suggestions of the sources were read again
SIGNAL_SUGGESTIONS: Final = f"{DOMAIN}_suggestions"
# Version of the stored elements (.storage)
STORAGE_VERSION: Final = 1
# Path of the panel in the side bar
PROPERTIES_URL: Final = "https://github.com/themicro1/HA-Room-Properties/blob/main/docs/PROPERTIES.md"
PANEL_URL: Final = "room-properties"

# Scopes of an element
SCOPE_ROOM: Final = "room"
SCOPE_GROUP: Final = "group"
SCOPE_CENTRAL: Final = "central"
SCOPES: Final = (SCOPE_ROOM, SCOPE_GROUP, SCOPE_CENTRAL)

CARDINALITY_SINGLE: Final = "single"
CARDINALITY_MULTIPLE: Final = "multiple"

CUSTOM_PREFIX: Final = "custom_"

# Sources of a value
SOURCE_USER: Final = "user"
SOURCE_IMPORT: Final = "import:"
SOURCE_ENTITY: Final = "entity:"

# Stored element
ATTR_ID: Final = "id"
ATTR_TYPE: Final = "type"
ATTR_TYPE_VERSION: Final = "type_version"
ATTR_SCOPE: Final = "scope"
ATTR_AREA_IDS: Final = "area_ids"
ATTR_FLOOR_IDS: Final = "floor_ids"
ATTR_PARENT_ID: Final = "parent_id"
ATTR_NAME: Final = "name"
ATTR_NOTES: Final = "notes"
ATTR_ATTRIBUTES: Final = "attributes"
ATTR_SOURCES: Final = "sources"
ATTR_META: Final = "meta"
ATTR_CHANGED: Final = "changed"
# Fields of the envelope that carry a source in meta
ENVELOPE_FIELDS: Final = (ATTR_AREA_IDS, ATTR_FLOOR_IDS, ATTR_NAME)

# Global options
CONF_GLAZING: Final = "glazing"
CONF_ATTRIBUTE_NAMES: Final = "attribute_names"
CONF_NAME_WORDS: Final = "name_words"
CONF_ENABLED_TYPES: Final = "enabled_types"
CONF_CUSTOM_TYPES: Final = "custom_types"
# The user's defaults per type and field: {"window": {"tilt": 90}}
CONF_FIELD_DEFAULTS: Final = "field_defaults"
CONF_IGNORED: Final = "ignored"
CONF_SOURCES: Final = "sources"
# Take clear new elements of a source without asking
CONF_AUTO_ADD: Final = "auto_add"
# Section of the setup and options holding the attribute names
SECTION_ATTRIBUTES: Final = "attributes"
# The sources offered when CONF_SOURCES was saved (later ones are on by default)
CONF_SOURCES_OFFERED: Final = "sources_offered"

# customize attributes read from contacts and blinds: field -> attribute
DEFAULT_ATTRIBUTE_NAMES: Final = {
    "azimuth": "azimuth",
    "tilt": "tilt",
    "glazing": "glazing",
    "width_m": "width",
    "height_m": "height",
}

# Kinds of glazing: U value in W/m²K and g value. Same keys and values as in
# HA HMIP Thermostate, so both understand each other.
GLAZING: Final = {
    "single": (5.8, 0.85),
    "box_window": (2.5, 0.75),
    "old_double": (2.8, 0.75),
    "double": (1.1, 0.60),
    "triple": (0.6, 0.50),
    "solar_double": (1.1, 0.35),
    "solar_triple": (0.6, 0.30),
}
GLAZING_CUSTOM: Final = "custom"
DEFAULT_GLAZING: Final = "double"
# Share of the frame in the opening, when the size is known but not the frame
DEFAULT_FRAME_RATIO: Final = 0.3
# Below this tilt a window counts as a roof window
ROOF_TILT: Final = 75.0

# Merging
# Directions this close may be the same window
SAME_AZIMUTH: Final = 10.0
SAME_TILT: Final = 10.0

# Repairs
ISSUE_INCOMPLETE: Final = "incomplete"
ISSUE_SUGGESTIONS: Final = "suggestions"
