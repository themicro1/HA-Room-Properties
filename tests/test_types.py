"""Property types: required fields, defaults, derived values, own types."""

from custom_components.ha_room_properties.property_types import (
    BUILTIN_TYPES,
    all_types,
    clean_attributes,
    custom_type,
    enabled_types,
    missing_fields,
    resolved,
)

WINDOW = BUILTIN_TYPES["window"]


def test_window_required() -> None:
    # Tilt and glazing have defaults.
    assert missing_fields(WINDOW, "room", {}) == ["azimuth"]
    assert missing_fields(WINDOW, "room", {"azimuth": 90, "tilt": 90, "glazing": "triple"}) == []
    # Own glazing needs U and g value.
    assert missing_fields(
        WINDOW, "room", {"azimuth": 90, "tilt": 90, "glazing": "custom"}
    ) == ["u_value", "g_value"]


def test_window_resolved() -> None:
    values = resolved(WINDOW, {"azimuth": 181, "tilt": 26}, {"glazing": "triple"})
    assert values["glazing"] == "triple"
    assert (values["u_value"], values["g_value"]) == (0.6, 0.5)
    assert values["kind"] == "roof_window"
    assert values["sun"] is True
    assert values["openable"] is True
    fixed = resolved(WINDOW, {"azimuth": 1, "opening": "fixed", "width_m": 1, "height_m": 2}, {})
    assert fixed["kind"] == "window"
    assert fixed["openable"] is False
    assert fixed["frame_ratio"] == 0.3
    assert fixed["glazing"] == "double"


def test_clean_attributes() -> None:
    cleaned = clean_attributes(
        WINDOW, {"azimuth": "361", "tilt": 200, "glazing": "nonsense", "unknown": 1, "contacts_open": "binary_sensor.a"}
    )
    assert cleaned == {"azimuth": 1.0, "contacts_open": ["binary_sensor.a"]}


def test_climate_emitter_only_in_a_room() -> None:
    climate = BUILTIN_TYPES["climate"]
    assert missing_fields(climate, "room", {"function": "heat"}) == ["emitter"]
    assert missing_fields(climate, "central", {"function": "heat"}) == []


def test_custom_type_and_switching() -> None:
    options = {
        "custom_types": [
            {
                "key": "custom_smoke_detector",
                "name": "Rauchmelder",
                "cardinality": "multiple",
                "scopes": ["room"],
                "fields": [
                    {"key": "entity", "label": "Entität", "kind": "entity", "required": True},
                    {"key": "tested", "label": "Geprüft am", "kind": "text"},
                    {"key": "bad", "label": "Bad", "kind": "elements"},
                ],
            }
        ],
        "enabled_types": ["window", "custom_smoke_detector"],
    }
    types = all_types(options)
    assert "custom_smoke_detector" in types and len(types) == len(BUILTIN_TYPES) + 1
    assert set(enabled_types(options)) == {"window", "custom_smoke_detector"}
    own = custom_type(options["custom_types"][0])
    # Only simple kinds are allowed for own types.
    assert [f.key for f in own.fields] == ["entity", "tested"]
    assert missing_fields(own, "room", {}) == ["entity"]
    assert enabled_types({}) == all_types({})
