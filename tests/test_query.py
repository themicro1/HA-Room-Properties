"""Asking for properties by name."""

from homeassistant.core import HomeAssistant

from custom_components.ha_room_properties import api

from .conftest import add_element, add_entity, setup_entry


async def _house(hass: HomeAssistant, areas) -> None:
    add_entity(hass, "binary_sensor.bad_kontakt", areas["Bad"], name="Kontakt", device_class="window")
    add_entity(hass, "cover.bad_rollladen", areas["Bad"], name="Rollladen", state="open", device_class="shutter")
    entry = await setup_entry(hass)
    window = add_element(
        entry,
        {"type": "window", "scope": "room", "area_ids": [areas["Bad"]], "name": "Dachfenster",
         "attributes": {"azimuth": 181, "tilt": 35, "contacts_open": ["binary_sensor.bad_kontakt"]}},
    )
    add_element(
        entry,
        {"type": "shading", "scope": "room", "area_ids": [areas["Bad"]], "name": "Rollladen",
         "attributes": {"kind": "roller_shutter", "cover_entity": "cover.bad_rollladen", "window_ids": [window]}},
    )
    await hass.async_block_till_done()
    return window


async def test_by_name_and_alias(hass: HomeAssistant, areas) -> None:
    await _house(hass, areas)
    found = api.query(hass, "Fenster", ["Himmelsrichtung", "Neigung", "Rollladen", "Öffnungskontakt"], area_id=areas["Bad"])
    assert len(found) == 1
    window = found[0]
    assert window["Himmelsrichtung"] == 181
    assert window["Neigung"] == 35
    assert window["Rollladen"] == ("cover.bad_rollladen",)
    assert window["Öffnungskontakt"] == ("binary_sensor.bad_kontakt",)
    assert window.resolved["Himmelsrichtung"] == "azimuth"
    assert window.unknown == ()


async def test_unknown_is_soft(hass: HomeAssistant, areas) -> None:
    window_id = await _house(hass, areas)
    window = api.query(hass, "window", ["azimuth", "Kippsensor", "Farbe des Rahmens"])[0]
    assert window["azimuth"] == 181
    # Known name, nothing entered
    assert window["Kippsensor"] == ()
    assert "Kippsensor" in window.missing
    # Nobody knows it: UNKNOWN, no exception
    assert window["Farbe des Rahmens"] is api.UNKNOWN
    assert not window["Farbe des Rahmens"]
    assert window.unknown == ("Farbe des Rahmens",)
    assert api.query(hass, "Raumschiff") == []
    assert api.get_value(hass, "nope", "azimuth") is api.UNKNOWN
    assert api.get_value(hass, window_id, "aufzumelder") == ("binary_sensor.bad_kontakt",)


async def test_registered_names(hass: HomeAssistant, areas) -> None:
    window_id = await _house(hass, areas)
    assert api.get_value(hass, window_id, "Sensor A") is api.UNKNOWN
    api.register_aliases(hass, "Fenster", {"Sensor A": "contacts_open"})
    assert api.get_value(hass, window_id, "Sensor A") == ("binary_sensor.bad_kontakt",)


async def test_websocket(hass: HomeAssistant, areas, ws) -> None:
    await _house(hass, areas)
    result, _ = await ws("query", element_type="Rollladen", fields=["Fenster", "Antrieb", "Unsinn"])
    assert result["element_type"] == "shading"
    element = result["elements"][0]
    assert element["values"]["Antrieb"] == "cover.bad_rollladen"
    assert element["values"]["Unsinn"] is None
    assert element["unknown"] == ["Unsinn"]
    aliases, _ = await ws("aliases")
    assert "himmelsrichtung" in aliases["fields"]["window"]["azimuth"]


def test_only_query_is_public() -> None:
    assert api.check_version(api.API_VERSION_CURRENT, api.API_VERSION_COMPATIBLE) == "ok"
    assert api.check_version(api.API_VERSION_CURRENT - 1, api.API_VERSION_COMPATIBLE) == "newer"
    assert api.check_version(api.API_VERSION_CURRENT, api.API_VERSION_COMPATIBLE - 1) == "incompatible"
    for old in ("get_windows", "get_shading", "get_climate", "get_ventilation", "get_elements", "Window"):
        assert not hasattr(api, old)
    assert all(hasattr(api, name) for name in api.__all__)


def test_own_defaults_resolve() -> None:
    from custom_components.ha_room_properties.property_types import BUILTIN_TYPES, resolved

    window = BUILTIN_TYPES["window"]
    assert resolved(window, {}, {})["tilt"] == 90
    assert resolved(window, {}, {"field_defaults": {"window": {"tilt": 80}}})["tilt"] == 80
    assert resolved(window, {"tilt": 30}, {"field_defaults": {"window": {"tilt": 80}}})["tilt"] == 30


async def test_subscribe_by_type(hass: HomeAssistant, areas) -> None:
    entry = await setup_entry(hass)
    windows: list = []
    every: list = []
    remove = api.async_subscribe(hass, windows.append, ["Fenster", "Unsinn"])
    api.async_subscribe(hass, every.append)
    add_element(entry, {"type": "climate", "scope": "room", "area_ids": [areas["Bad"]], "attributes": {"climate_entity": "climate.bad"}})
    await hass.async_block_till_done()
    # Only those who asked for heating hear of a new thermostat
    assert windows == [] and len(every) == 1
    add_element(entry, {"type": "window", "scope": "room", "area_ids": [areas["Bad"]], "attributes": {"azimuth": 90, "tilt": 90}})
    await hass.async_block_till_done()
    assert len(windows) == 1 and "window" in windows[0].types
    remove()
