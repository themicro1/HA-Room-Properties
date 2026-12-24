"""Reading HA HMIP Thermostate and the entities; merging."""

from dataclasses import replace

from custom_components.ha_room_properties import merge
from custom_components.ha_room_properties.model import Element, new_element, user_values, with_values
from custom_components.ha_room_properties.property_types import BUILTIN_TYPES
from custom_components.ha_room_properties.sources.entities import EntityReader
from custom_components.ha_room_properties.sources.hmip import HmipReader

from .conftest import add_entity, hmip_entry

NOW = "2026-12-21T12:00:00+00:00"


def _rooms(areas):
    return [
        {
            "title": "Bad",
            "data": {
                "climate": "climate.bad",
                "area": areas["Bad"],
                "heating_type": "underfloor",
                "cooling": False,
                "window_list": [
                    {
                        "azimuth": 181,
                        "tilt": 26,
                        "glazing": "triple",
                        "name": "Dachfenster",
                        "entities": ["cover.bad_rollladen", "binary_sensor.bad_dachfenster"],
                    },
                    {"azimuth": 91, "tilt": 90, "glazing": None},
                ],
            },
        },
        {
            "title": "Büro",
            "data": {
                "climate": "climate.buero",
                "area": areas["Büro"],
                "heating_type": "radiator",
                # Before window_list: directions as text, one glazing
                "window_directions": "1, 181/35",
                "glazing": "double",
            },
        },
    ]


async def test_hmip_reader(hass, areas) -> None:
    add_entity(hass, "cover.bad_rollladen", areas["Bad"], state="open", device_class="shutter")
    add_entity(hass, "binary_sensor.bad_dachfenster", areas["Bad"], device_class="window")
    hmip_entry(hass, _rooms(areas))
    found = HmipReader().candidates(hass, {})
    windows = [c for c in found if c.type == "window"]
    assert len(windows) == 4
    roof = next(c for c in windows if c.value("name") == "Dachfenster")
    assert roof.value("azimuth") == 181 and roof.value("tilt") == 26
    assert roof.value("contacts_open") == ["binary_sensor.bad_dachfenster"]
    assert roof.value("area_ids") == [areas["Bad"]]
    # glazing None: the global glazing of HA HMIP Thermostate
    east = next(c for c in windows if c.value("azimuth") == 91)
    assert east.value("glazing") == "triple"
    # window_directions with the glazing of the room
    office = [c for c in windows if c.value("area_ids") == [areas["Büro"]]]
    assert sorted((c.value("azimuth"), c.value("tilt"), c.value("glazing")) for c in office) == [
        (1.0, 90.0, "double"),
        (181.0, 35.0, "double"),
    ]
    shading = next(c for c in found if c.type == "shading")
    assert shading.value("cover_entity") == "cover.bad_rollladen"
    assert shading.value("kind") == "roller_shutter"
    assert shading.links["window_ids"] == (roof.source_key,)
    climate = {c.value("climate_entity"): c for c in found if c.type == "climate"}
    assert climate["climate.bad"].value("emitter") == "underfloor"
    assert climate["climate.bad"].value("function") == "heat"
    assert climate["climate.buero"].value("function") == "both"


async def test_entity_reader_groups_contact_and_blind(hass, areas) -> None:
    add_entity(hass, "binary_sensor.wohnen_terrassentuer", areas["Wohnen"], name="Wohnen Terrassentür Kontakt", device_class="door")
    add_entity(hass, "cover.wohnen_terrassentuer", areas["Wohnen"], name="Wohnen Terrassentür Rollladen", state="open", device_class="shutter", azimuth=181)
    add_entity(hass, "sensor.wohnen_fenstergriff", areas["Wohnen"], name="Wohnen Fenster Griff", state="closed", options=["closed", "tilted", "open"])
    add_entity(hass, "fan.wohnen_luefter", areas["Wohnen"], name="Lüfter", state="on")
    found = EntityReader().candidates(hass, {})
    windows = [c for c in found if c.type == "window"]
    assert len(windows) == 2
    door = next(c for c in windows if c.value("contacts_open"))
    assert door.value("kind") == "door"
    assert door.value("name") == "Terrassentür"
    handle = next(c for c in windows if c.value("contacts_combined"))
    assert handle.value("contacts_combined") == ["sensor.wohnen_fenstergriff"]
    shading = next(c for c in found if c.type == "shading")
    assert shading.links["window_ids"] == (door.source_key,)
    fan = next(c for c in found if c.type == "ventilation")
    assert fan.confidence == "guess"
    # A door with a blind is likely a window door.
    assert door.confidence == "likely"


async def test_entity_reader_needs_device_class(hass, areas) -> None:
    # Binary sensors without a device class are no windows; a door contact
    # alone may be an inner door: only a guess.
    add_entity(hass, "binary_sensor.buero_irgendwas", areas["Büro"], name="Irgendwas")
    add_entity(hass, "binary_sensor.buero_tuer", areas["Büro"], name="Bürotür", device_class="door")
    found = EntityReader().candidates(hass, {})
    assert [(c.source_key, c.confidence) for c in found] == [("entity:binary_sensor.buero_tuer", "guess")]


async def test_hmip_more_areas(hass, areas) -> None:
    rooms = _rooms(areas)
    rooms[0]["data"]["more_areas"] = [areas["Wohnen"]]
    hmip_entry(hass, rooms)
    found = HmipReader().candidates(hass, {})
    roof = next(c for c in found if c.value("name") == "Dachfenster")
    # Several areas: the main one is only likely, the user is asked.
    assert roof.values["area_ids"].confidence == "likely"


def _types():
    return BUILTIN_TYPES


async def test_merge_same_window_by_entity(hass, areas) -> None:
    add_entity(hass, "cover.bad_rollladen", areas["Bad"], name="Bad Dachfenster Rollladen", state="open", device_class="shutter")
    add_entity(hass, "binary_sensor.bad_dachfenster", areas["Bad"], name="Bad Dachfenster Kontakt", device_class="window", width=0.8, height=1.2)
    hmip_entry(hass, _rooms(areas))
    candidates = [*HmipReader().candidates(hass, {}), *EntityReader().candidates(hass, {})]
    result = merge.plan(_types(), [], candidates, [], NOW)
    windows = [d for d in result.drafts.values() if d.type == "window"]
    assert len(windows) == 4
    roof = next(d for d in windows if d.name == "Dachfenster")
    # From HA HMIP Thermostate and from the attributes of the contact
    assert roof.attributes["azimuth"] == 181
    assert roof.attributes["width_m"] == 0.8
    assert roof.source_of("azimuth") == "import:ha_hmip_thermostate"
    assert roof.source_of("width_m") == "entity:binary_sensor.bad_dachfenster"
    assert len(roof.sources) == 2
    shadings = [d for d in result.drafts.values() if d.type == "shading"]
    assert len(shadings) == 1
    assert shadings[0].attributes["window_ids"] == [roof.id]


def _stored(**attributes) -> Element:
    element = new_element("window")
    element = with_values(element, {"area_ids": ["bad"], **attributes}, "import:ha_hmip_thermostate", NOW)
    return element


def test_user_beats_import() -> None:
    element = user_values(_stored(azimuth=180.0, tilt=90.0), {"azimuth": 175.0}, NOW)
    element = replace(element, sources=("src",))
    candidate = _candidate(azimuth=181.0, tilt=26.0)
    result = merge.plan(_types(), [element], [candidate], [], NOW)
    kinds = {(p.kind, p.field) for p in result.proposals}
    # Own value: only a suggestion. Same source, newer value: taken.
    assert ("conflict", "azimuth") in kinds
    assert ("update", "tilt") in kinds
    applied = merge.apply(element, result.automatic, NOW)
    assert applied.attributes["azimuth"] == 175.0
    assert applied.attributes["tilt"] == 26.0


def _candidate(key="src", **values):
    from custom_components.ha_room_properties.sources.base import Candidate, FieldValue

    return Candidate(
        source_key=key,
        type="window",
        origin="ha_hmip_thermostate",
        values={k: FieldValue(v, "import:ha_hmip_thermostate") for k, v in {"area_ids": ["bad"], **values}.items()},
    )


def test_other_source_is_a_suggestion_and_can_be_ignored() -> None:
    element = replace(_stored(azimuth=180.0, tilt=90.0, glazing="triple"), sources=("src",))
    from custom_components.ha_room_properties.sources.base import Candidate, FieldValue

    other = Candidate(
        source_key="entity:binary_sensor.x",
        type="window",
        origin="entities",
        values={
            "glazing": FieldValue("double", "entity:binary_sensor.x"),
            "contacts_open": FieldValue(["binary_sensor.x"], "entity:binary_sensor.x"),
        },
    )
    # Not the same window: no shared entity yet.
    element = with_values(element, {"contacts_open": ["binary_sensor.x"]}, "import:ha_hmip_thermostate", NOW)
    result = merge.plan(_types(), [element], [other], [], NOW)
    assert [(p.kind, p.field) for p in result.proposals if p.kind != "link"] == [("conflict", "glazing")]
    ignored = [merge.ignore_entry("entity:binary_sensor.x", NOW, "glazing", "double")]
    result = merge.plan(_types(), [element], [other], ignored, NOW)
    assert [p.kind for p in result.proposals] == ["link"]


def test_ignored_source_does_not_come_back() -> None:
    candidate = _candidate("gone", azimuth=90.0)
    assert merge.plan(_types(), [], [candidate], [], NOW).drafts
    assert not merge.plan(_types(), [], [candidate], [merge.ignore_entry("gone", NOW)], NOW).drafts


def test_maybe_same_is_asked() -> None:
    stored = replace(_stored(azimuth=180.0, tilt=90.0), sources=("hand",))
    candidate = _candidate("new", azimuth=185.0, tilt=90.0)
    result = merge.plan(_types(), [stored], [candidate], [], NOW)
    assert {p.kind for p in result.proposals} == {"new", "same"}
    far = _candidate("far", azimuth=90.0, tilt=90.0)
    assert {p.kind for p in merge.plan(_types(), [stored], [far], [], NOW).proposals} == {"new"}


async def test_wall_thermostat_of_a_room_is_no_heating(hass, areas) -> None:
    from custom_components.ha_room_properties.sources import read_all

    rooms = _rooms(areas)
    rooms[0]["data"]["control_thermostat"] = "climate.bad_wandthermostat"
    add_entity(hass, "climate.bad_wandthermostat", areas["Bad"], state="auto")
    add_entity(hass, "climate.buero_klima", areas["Büro"], state="cool")
    hmip_entry(hass, rooms)
    keys = {c.source_key for c in read_all(hass, {}) if c.type == "climate"}
    assert "entity:climate.bad_wandthermostat" not in keys
    # Another climate entity of an area stays a suggestion.
    assert "entity:climate.buero_klima" in keys


async def test_fan_on_blind_actuator_is_no_shading(hass, areas) -> None:
    from custom_components.ha_room_properties.sources.helpers import role_of

    from .conftest import add_entity

    from custom_components.ha_room_properties.sources.helpers import shading_kind

    # Blind actuators report "blind" also for fans and roller shutters
    add_entity(hass, "cover.kueche_luefter_steuerung", areas["Küche"], name="Küche Luefter Steuerung", device_class="blind")
    add_entity(hass, "cover.kueche_rolladen", areas["Küche"], name="Küche Rolladen Fenster", device_class="blind")
    add_entity(hass, "cover.kueche_lamellen", areas["Küche"], name="Küche Lamellen", device_class="blind")
    assert role_of(hass, "cover.kueche_luefter_steuerung") is None
    assert role_of(hass, "cover.kueche_rolladen") == "cover"
    assert shading_kind(hass, "cover.kueche_rolladen") == "roller_shutter"
    assert shading_kind(hass, "cover.kueche_lamellen") == "venetian_blind"


def test_part_of_own_list_is_not_asked() -> None:
    # The user added a second contact; the source still knows only the first one
    element = user_values(_stored(contacts_open=["binary_sensor.a"]), {"contacts_open": ["binary_sensor.a", "binary_sensor.b"]}, NOW)
    element = replace(element, sources=("src",))
    result = merge.plan(_types(), [element], [_candidate(contacts_open=["binary_sensor.a"])], [], NOW)
    assert not [p for p in result.proposals if p.field == "contacts_open"]
    # Something the user does not have is still asked
    result = merge.plan(_types(), [element], [_candidate(contacts_open=["binary_sensor.c"])], [], NOW)
    assert [(p.kind, p.field) for p in result.proposals if p.field == "contacts_open"] == [("conflict", "contacts_open")]


def test_own_name_is_kept_without_asking() -> None:
    element = user_values(_stored(name="Fenster"), {"name": "Fenster links"}, NOW)
    element = replace(element, sources=("src",))
    result = merge.plan(_types(), [element], [_candidate(name="Fenster")], [], NOW)
    assert not [p for p in result.proposals if p.field == "name"]
    assert element.name == "Fenster links"
