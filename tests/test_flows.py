"""Setting up, the options and adding elements."""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.json import json_bytes

from custom_components.ha_room_properties import api
from custom_components.ha_room_properties.const import DOMAIN

from .conftest import add_entity, hmip_entry, setup_entry
from .test_sources import _rooms


async def test_setup_takes_over_and_asks_only_missing(hass: HomeAssistant, areas) -> None:
    add_entity(hass, "cover.bad_rollladen", areas["Bad"], name="Bad Dachfenster Rollladen", state="open", device_class="shutter")
    add_entity(hass, "binary_sensor.bad_dachfenster", areas["Bad"], name="Bad Dachfenster Kontakt", device_class="window")
    # A contact without direction: its direction is asked.
    add_entity(hass, "binary_sensor.kueche_fenster", areas["Küche"], name="Küche Fenster", device_class="window")
    hmip_entry(hass, _rooms(areas))
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"
    placeholders = result["description_placeholders"]
    assert placeholders["found"] == "8"  # 5 windows, 1 blind, 2 heatings
    assert placeholders["incomplete"] == "1"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"glazing": "triple", "enabled_types": ["window", "shading", "climate"]}
    )
    assert result["step_id"] == "review_choose"
    taken = [o["value"] for o in result["data_schema"].schema["accept"].config["options"]]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"accept": taken, "ignore": []})
    # Only the direction of the kitchen window is asked.
    assert result["step_id"] == "review_complete"
    assert [str(k) for k in result["data_schema"].schema] == ["name", "azimuth"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"azimuth": 1})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    await hass.async_block_till_done()
    assert len(entry.subentries) == 8
    windows = api.get_windows(hass)
    assert len(windows) == 5
    roof = next(w for w in windows if w.name == "Dachfenster")
    assert roof.covers == ("cover.bad_rollladen",)
    assert roof.u_value == 0.6
    kitchen = api.get_windows(hass, area_id=areas["Küche"])[0]
    assert kitchen.azimuth == 1 and kitchen.complete
    stored = next(e for e in entry.runtime_data.elements.values() if e.id == kitchen.id)
    assert stored.source_of("azimuth") == "user"


async def test_add_and_change_window(hass: HomeAssistant, areas) -> None:
    entry = await setup_entry(hass)
    result = await hass.config_entries.subentries.async_init((entry.entry_id, "window"), context={"source": "user"})
    assert result["step_id"] == "element"
    # Own glazing: the form asks U and g value next.
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"name": "Fenster", "area": areas["Büro"], "azimuth": 91, "tilt": 90, "glazing": "custom", "opening": "turn_tilt"}
    )
    assert result["type"] is FlowResultType.FORM
    assert "u_value" in [str(k) for k in result["data_schema"].schema]
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"name": "Fenster", "area": areas["Büro"], "azimuth": 91, "tilt": 90, "glazing": "custom", "u_value": 0.8, "g_value": 0.4, "opening": "turn_tilt"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    window = api.get_windows(hass)[0]
    assert (window.u_value, window.g_value, window.opening) == (0.8, 0.4, "turn_tilt")
    sub = next(iter(entry.subentries.values()))
    assert sub.title == "Büro · Fenster"
    result = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"name": "Fenster", "area": areas["Büro"], "azimuth": 95, "tilt": 90, "glazing": "triple", "opening": "turn_tilt"}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert api.get_windows(hass)[0].azimuth == 95


async def test_climate_group_over_floors(hass: HomeAssistant, areas) -> None:
    from homeassistant.helpers import area_registry as ar, floor_registry as fr

    floor = fr.async_get(hass).async_create("Erdgeschoss")
    ar.async_get(hass).async_update(areas["Wohnen"], floor_id=floor.floor_id)
    ar.async_get(hass).async_update(areas["Küche"], floor_id=floor.floor_id)
    entry = await setup_entry(hass)
    result = await hass.config_entries.subentries.async_init((entry.entry_id, "climate"), context={"source": "user"})
    assert result["step_id"] == "scope"
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"scope": "group"})
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"name": "Etagenheizung", "floors": [floor.floor_id], "function": "heat", "generator": "gas"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    found = api.get_climate(hass, area_id=areas["Küche"])
    assert [c.name for c in found] == ["Etagenheizung"]
    assert set(found[0].area_ids) == {areas["Wohnen"], areas["Küche"]}
    assert api.get_climate(hass, area_id=areas["Bad"]) == []
    assert api.get_climate(hass, area_id=areas["Küche"], include_shared=False) == []


async def test_room_data_once_per_area(hass: HomeAssistant, areas) -> None:
    entry = await setup_entry(hass)
    for expected in ("create_entry", "form"):
        result = await hass.config_entries.subentries.async_init((entry.entry_id, "room"), context={"source": "user"})
        result = await hass.config_entries.subentries.async_configure(
            result["flow_id"], {"area": areas["Bad"], "usage": "bath", "floor_area_m2": 8}
        )
        assert result["type"] == expected
        await hass.async_block_till_done()
    assert result["errors"] == {"base": "already_defined"}


async def test_own_type(hass: HomeAssistant, areas) -> None:
    entry = await setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "types"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "type_add"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Rauchmelder", "cardinality": "multiple", "scopes": ["room"], "add_field": True}
    )
    assert result["step_id"] == "type_field"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"label": "Melder", "kind": "entity", "required": True, "domains": "binary_sensor", "add_field": False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert "custom_rauchmelder" in entry.options["enabled_types"]
    result = await hass.config_entries.subentries.async_init((entry.entry_id, "custom"), context={"source": "user"})
    assert result["step_id"] == "element"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"area": areas["Büro"], "Melder": "binary_sensor.rauch"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    element = api.get_elements(hass, "custom_rauchmelder")[0]
    assert element.attributes == {"melder": "binary_sensor.rauch"}
    assert element.title == "Büro · Rauchmelder"
    # Switched off: hidden, but kept.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "types"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "types_enable"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"enabled_types": ["window"]})
    await hass.async_block_till_done()
    assert api.get_elements(hass, "custom_rauchmelder") == []
    assert len(entry.subentries) == 1


async def test_open_plan_area_is_asked(hass: HomeAssistant, areas) -> None:
    rooms = _rooms(areas)
    rooms[0]["data"]["more_areas"] = [areas["Wohnen"]]
    hmip_entry(hass, rooms[:1])
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"glazing": "triple", "enabled_types": ["window"]})
    taken = [o["value"] for o in result["data_schema"].schema["accept"].config["options"]]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"accept": taken, "ignore": []})
    # Each window of a room with several areas: which area?
    assert result["step_id"] == "review_complete"
    assert "area" in [str(k) for k in result["data_schema"].schema]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"area": areas["Wohnen"]})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert len(api.get_windows(hass, area_id=areas["Wohnen"])) == 1
    assert len(api.get_windows(hass, area_id=areas["Bad"])) == 1


async def test_setup_of_one_source_and_other_source(hass: HomeAssistant, areas) -> None:
    # A roof window motor without direction; the thermostat room knows only the direction.
    add_entity(hass, "cover.buero_dachfenster", areas["Büro"], name="Dachfenster", state="closed", device_class="window")
    add_entity(hass, "climate.buero", areas["Büro"], state="auto")
    # A kitchen window contact without direction: asked.
    add_entity(hass, "binary_sensor.kueche_fenster", areas["Küche"], name="Küche Fenster", device_class="window")
    hmip_entry(
        hass,
        [
            # No area chosen: the room is where its thermostat is.
            {"title": "Büro", "data": {"climate": "climate.buero", "heating_type": "underfloor",
              "window_list": [{"azimuth": 1, "tilt": 26, "glazing": "triple"}]}},
            # Two windows of the same direction are two windows.
            {"title": "Wohnen", "data": {"climate": "climate.wohnen", "area": areas["Wohnen"], "heating_type": "underfloor",
              "window_list": [{"azimuth": 91, "tilt": 90}, {"azimuth": 91, "tilt": 90}]}},
        ],
    )
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"glazing": "triple", "enabled_types": ["window"]})
    # Only the roof window is asked about, with what each source knows,
    # and taken unless the user says no: each is alone in its area.
    assert result["step_id"] == "review_same"
    assert result["description_placeholders"]["count"] == "1"
    field = result["data_schema"].schema["same"]
    [option] = field.config["options"]
    assert "[Home Assistant: cover.buero_dachfenster]" in option["label"]
    assert "[HA HMIP Thermostate: 1°/26°]" in option["label"]
    default = next(k for k in result["data_schema"].schema if str(k) == "same").default()
    assert default == [option["value"]]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"same": default})
    assert result["step_id"] == "review_choose"
    taken = [o["value"] for o in result["data_schema"].schema["accept"].config["options"]]
    assert len(taken) == 4
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"accept": taken, "ignore": []})
    assert result["step_id"] == "review_complete"
    # The missing field by its label, as in the form.
    assert result["description_placeholders"]["missing"] == "Direction (0 = north, clockwise)"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"azimuth": 181})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # The result goes to the frontend as JSON.
    json_bytes({k: v for k, v in result.items() if k not in ("data", "context", "result")})
    await hass.async_block_till_done()
    assert len(api.get_windows(hass, area_id=areas["Wohnen"])) == 2
    roof = api.get_windows(hass, area_id=areas["Büro"])
    assert len(roof) == 1
    assert (roof[0].azimuth, roof[0].tilt, roof[0].actuators) == (1, 26, ("cover.buero_dachfenster",))


async def test_unclear_duplicate_is_not_preselected(hass: HomeAssistant, areas) -> None:
    # Two windows known by direction, one contact without: which one is it?
    add_entity(hass, "binary_sensor.wohnen_fenster", areas["Wohnen"], name="Fenster", device_class="window")
    hmip_entry(
        hass,
        [{"title": "Wohnen", "data": {"climate": "climate.wohnen", "area": areas["Wohnen"], "heating_type": "underfloor",
          "window_list": [{"azimuth": 91, "tilt": 90}, {"azimuth": 181, "tilt": 90}]}}],
    )
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"glazing": "triple", "enabled_types": ["window"]})
    assert result["step_id"] == "review_same"
    default = next(k for k in result["data_schema"].schema if str(k) == "same").default()
    assert default == []
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"same": []})
    assert result["step_id"] == "review_choose"
    assert len(result["data_schema"].schema["accept"].config["options"]) == 3
