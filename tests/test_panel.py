"""Setting up, the panel commands and the options."""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import floor_registry as fr

from custom_components.ha_room_properties.const import DOMAIN

from .conftest import add_entity, hmip_entry, setup_entry, typed
from .test_sources import _rooms


async def _set_up(hass: HomeAssistant) -> config_entries.ConfigEntry:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"glazing": "triple", "enabled_types": ["window", "shading", "climate", "room"], "auto_add": False,
         "attributes": {"azimuth": "azimuth", "tilt": "tilt", "glazing": "glazing", "width_m": "width", "height_m": "height"}}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    await entry.runtime_data.async_scan()
    return entry


async def test_setup_then_take_all(hass: HomeAssistant, areas, ws) -> None:
    add_entity(hass, "cover.bad_rollladen", areas["Bad"], name="Bad Dachfenster Rollladen", state="open", device_class="shutter")
    add_entity(hass, "binary_sensor.bad_dachfenster", areas["Bad"], name="Bad Dachfenster Kontakt", device_class="window")
    hmip_entry(hass, _rooms(areas))
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["description_placeholders"]["found"] == "7"  # 4 windows, 1 blind, 2 heatings
    entry = await _set_up(hass)
    # Nothing is taken unasked; the panel shows the suggestions.
    assert entry.runtime_data.elements == {}
    view, _ = await ws("panel/suggestions")
    assert len(view["suggestions"]) == 7
    view, _ = await ws("panel/accept_all")
    assert view["suggestions"] == []
    windows = typed(hass, "window")
    assert len(windows) == 4
    roof = next(w for w in windows if w.name == "Dachfenster")
    assert roof.covers == ("cover.bad_rollladen",)
    assert roof.u_value == 0.6


async def test_duplicates_clear_and_unclear(hass: HomeAssistant, areas, ws) -> None:
    # A roof window motor without direction; the thermostat room knows only the direction.
    add_entity(hass, "cover.buero_dachfenster", areas["Büro"], name="Dachfenster", state="closed", device_class="window")
    add_entity(hass, "climate.buero", areas["Büro"], state="auto")
    # Two windows known by direction, one contact without: which one is it?
    add_entity(hass, "binary_sensor.wohnen_fenster", areas["Wohnen"], name="Fenster", device_class="window")
    hmip_entry(
        hass,
        [
            # No area chosen: the room is where its thermostat is.
            {"title": "Büro", "data": {"climate": "climate.buero", "heating_type": "underfloor",
              "window_list": [{"azimuth": 1, "tilt": 26, "glazing": "triple"}]}},
            {"title": "Wohnen", "data": {"climate": "climate.wohnen", "area": areas["Wohnen"], "heating_type": "underfloor",
              "window_list": [{"azimuth": 91, "tilt": 90}, {"azimuth": 181, "tilt": 90}]}},
        ],
    )
    await _set_up(hass)
    view, _ = await ws("panel/suggestions")
    pairs = [s for s in view["suggestions"] if "same_as" in s]
    assert len(pairs) == 2
    clear = next(s for s in pairs if s["clear"])
    assert {clear["element"]["origins"][0], clear["same_as"]["origins"][0]} == {"Home Assistant", "HA HMIP Thermostate"}
    view, _ = await ws("panel/accept_all")
    # Left: the unclear contact; the two windows of the living room are taken.
    assert [s["element"]["details"] for s in view["suggestions"]] == [["binary_sensor.wohnen_fenster"]]
    roof = typed(hass, "window", areas["Büro"])
    assert [(w.azimuth, w.tilt, w.actuators) for w in roof] == [(1, 26, ("cover.buero_dachfenster",))]
    # Kept apart: the contact becomes a window of its own.
    view, _ = await ws("panel/answer", suggestion_id=view["suggestions"][0]["id"], action="accept")
    assert view["suggestions"] == []
    assert len(typed(hass, "window", areas["Wohnen"])) == 3


async def test_ignore_and_allow_again(hass: HomeAssistant, areas, ws) -> None:
    hmip_entry(hass, _rooms(areas))
    await _set_up(hass)
    view, _ = await ws("panel/suggestions")
    count = len(view["suggestions"])
    view, _ = await ws("panel/answer", suggestion_id=view["suggestions"][0]["id"], action="ignore")
    assert len(view["suggestions"]) == count - 1
    assert len(view["ignored"]) >= 1
    view, _ = await ws("panel/unignore", index=0)
    assert len(view["suggestions"]) == count


async def test_save_change_delete(hass: HomeAssistant, areas, ws) -> None:
    entry = await setup_entry(hass)
    values = {"name": "Fenster", "area_ids": [areas["Büro"]], "azimuth": 91, "tilt": 90, "glazing": "custom", "opening": "turn_tilt"}
    # Own glazing: U and g value are needed then.
    _, error = await ws("panel/save", element_type="window", scope="room", values=values)
    assert error["code"] == "fields_missing"
    element, _ = await ws("panel/save", element_type="window", scope="room", values={**values, "u_value": 0.8, "g_value": 0.4})
    assert element["title"] == "Büro · Fenster"
    window = typed(hass, "window")[0]
    assert (window.u_value, window.g_value, window.opening) == (0.8, 0.4, "turn_tilt")
    await ws("panel/save", element_id=element["id"], element_type="window", scope="room", values={"azimuth": 95})
    assert typed(hass, "window")[0].azimuth == 95
    assert entry.runtime_data.get(element["id"]).source_of("azimuth") == "user"
    state, _ = await ws("panel/state", language="de")
    window_type = next(t for t in state["types"] if t["key"] == "window")
    assert window_type["label"] == "Fenster"
    assert next(f for f in window_type["fields"] if f["name"] == "azimuth")["label"].startswith("Richtung")
    await ws("panel/delete", element_id=element["id"])
    assert typed(hass, "window") == []
    # Stored: after a restart it is still gone, and new ones are kept.
    await ws("panel/save", element_type="window", scope="room", values={"area_ids": [areas["Bad"]], "azimuth": 1})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [w.area_id for w in typed(hass, "window")] == [areas["Bad"]]


async def test_climate_group_over_floors(hass: HomeAssistant, areas, ws) -> None:
    floor = fr.async_get(hass).async_create("Erdgeschoss")
    ar.async_get(hass).async_update(areas["Wohnen"], floor_id=floor.floor_id)
    ar.async_get(hass).async_update(areas["Küche"], floor_id=floor.floor_id)
    await setup_entry(hass)
    _, error = await ws("panel/save", element_type="climate", scope="group", values={"name": "Etagenheizung"})
    assert error["code"] == "areas_needed"
    await ws(
        "panel/save", element_type="climate", scope="group",
        values={"name": "Etagenheizung", "floor_ids": [floor.floor_id], "function": "heat", "generator": "gas"},
    )
    found = typed(hass, "climate", areas["Küche"])
    assert [c.name for c in found] == ["Etagenheizung"]
    assert set(found[0].area_ids) == {areas["Wohnen"], areas["Küche"]}
    assert typed(hass, "climate", areas["Bad"]) == []
    assert typed(hass, "climate", areas["Küche"], include_shared=False) == []


async def test_room_data_once_per_area(hass: HomeAssistant, areas, ws) -> None:
    await setup_entry(hass)
    values = {"area_ids": [areas["Bad"]], "usage": "bath", "floor_area_m2": 8}
    _, error = await ws("panel/save", element_type="room", scope="room", values=values)
    assert error is None
    _, error = await ws("panel/save", element_type="room", scope="room", values=values)
    assert error["code"] == "already_defined"


async def test_own_type(hass: HomeAssistant, areas, ws) -> None:
    entry = await setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # The options hold the sources and point to the panel for the rest
    assert result["step_id"] == "init"
    assert result["description_placeholders"]["panel"] == "/room-properties?view=types"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"sources": ["entities"], "auto_add": False, "name_words": " Kontakt ", "attributes": {"azimuth": "richtung", "tilt": ""}}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["sources"] == ["entities"] and not entry.options["auto_add"]
    assert entry.options["name_words"] == "Kontakt"
    assert entry.options["attribute_names"]["azimuth"] == "richtung" and entry.options["attribute_names"]["tilt"] == ""
    await ws(
        "panel/type_save",
        definition={"name": "Rauchmelder", "cardinality": "multiple", "scopes": ["room"],
                    "fields": [{"label": "Melder", "kind": "entity", "required": True, "domains": "binary_sensor"}]},
    )
    await hass.async_block_till_done()
    state, _ = await ws("panel/state")
    own = next(t for t in state["types"] if t["key"] == "custom_rauchmelder")
    assert [f["label"] for f in own["fields"]] == ["Melder"]
    await ws("panel/save", element_type="custom_rauchmelder", scope="room", values={"area_ids": [areas["Büro"]], "melder": "binary_sensor.rauch"})
    element = typed(hass, "custom_rauchmelder")[0]
    assert element.attributes == {"melder": "binary_sensor.rauch"}
    assert element.title == "Büro · Rauchmelder"


async def test_not_for_users(hass: HomeAssistant, areas, hass_ws_client, hass_admin_user) -> None:
    await setup_entry(hass)
    hass_admin_user.groups = []
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/panel/state"})
    response = await client.receive_json()
    assert response["success"]
    await client.send_json({"id": 2, "type": f"{DOMAIN}/panel/save", "element_type": "window", "scope": "room", "values": {}})
    response = await client.receive_json()
    assert response["error"]["code"] == "unauthorized"


async def test_manage_types_in_panel(hass: HomeAssistant, areas, ws) -> None:
    entry = await _set_up(hass)
    view, _ = await ws("panel/types", language="de")
    window = next(t for t in view["types"] if t["key"] == "window")
    assert window["enabled"] and window["builtin"] and window["label"] == "Fenster"
    glazing = next(f for f in window["fields"] if f["name"] == "glazing")
    assert "Dreifach-Wärmeschutz" in glazing["allowed"] and glazing["own_default"] == "triple"
    tilt = next(f for f in window["fields"] if f["name"] == "tilt")
    assert tilt["can_default"] and tilt["builtin_default"] == 90 and tilt["unit"] == "°"
    assert not next(f for f in window["fields"] if f["name"] == "contacts_open")["can_default"]
    # Switch off and on again
    view, _ = await ws("panel/type_enable", key="window", enabled=False)
    assert "window" not in entry.options["enabled_types"]
    state, _ = await ws("panel/state")
    assert "window" not in [t["key"] for t in state["types"]]
    await ws("panel/type_enable", key="window", enabled=True)
    assert "window" in entry.options["enabled_types"]
    # Own type: add, change, errors, delete
    _, error = await ws("panel/type_save", definition={"name": "Rauchmelder", "fields": [{"label": "Art", "kind": "select"}]})
    assert error["code"] == "options_needed"
    view, _ = await ws(
        "panel/type_save",
        definition={"name": "Rauchmelder", "scopes": ["room"], "fields": [
            {"label": "Geprüft am", "kind": "text"}, {"label": "Melder", "kind": "entity", "domains": "binary_sensor"}]},
    )
    own = next(t for t in view["types"] if t["key"] == "custom_rauchmelder")
    assert own["enabled"] and own["field_count"] == 2
    assert own["definition"]["fields"][1]["domains"] == ["binary_sensor"]
    definition = {**own["definition"], "fields": own["definition"]["fields"][:1]}
    view, _ = await ws("panel/type_save", definition=definition)
    assert next(t for t in view["types"] if t["key"] == "custom_rauchmelder")["field_count"] == 1
    view, _ = await ws("panel/type_delete", key="custom_rauchmelder")
    assert "custom_rauchmelder" not in [t["key"] for t in view["types"]]
    _, error = await ws("panel/type_delete", key="window")
    assert error["code"] == "unknown_type"
    # Defaults of any type; the default glazing is the global setting
    await ws("panel/type_defaults", key="window", defaults={"glazing": "double", "tilt": 80, "sun": None})
    assert entry.options["glazing"] == "double"
    assert entry.options["field_defaults"] == {"window": {"tilt": 80.0}}
    await ws("panel/type_defaults", key="climate", defaults={"function": "both"})
    assert entry.options["field_defaults"]["climate"] == {"function": "both"}
    _, error = await ws("panel/type_defaults", key="window", defaults={"contacts_open": ["x"]})
    assert error["code"] == "invalid_default"
    await ws("panel/type_defaults", key="window", defaults={"tilt": None})
    assert "window" not in entry.options["field_defaults"]
    # The sources are set at the integration, no longer in the panel
    _, error = await ws("panel/settings", settings={"sources": []})
    assert error is not None


async def test_types_not_for_users(hass: HomeAssistant, areas, hass_ws_client, hass_read_only_access_token) -> None:
    await _set_up(hass)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json({"id": 1, "type": "ha_room_properties/panel/types"})
    assert (await client.receive_json())["error"]["code"] == "unauthorized"
