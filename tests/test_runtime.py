"""Background reading, deleting, repairs, sensor, WebSocket, diagnostics."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.ha_room_properties import api
from custom_components.ha_room_properties.const import DOMAIN, SIGNAL_UPDATED
from custom_components.ha_room_properties.diagnostics import async_get_config_entry_diagnostics

from .conftest import add_entity, element_subentry, hmip_entry, setup_entry
from .test_sources import _rooms

WINDOW = {
    "id": "w1",
    "type": "window",
    "scope": "room",
    "name": "Dachfenster",
    "attributes": {"azimuth": 181.0, "tilt": 26.0, "glazing": "triple"},
    "sources": [],
    "meta": {"azimuth": {"source": "user", "changed": "2026-12-01T00:00:00+00:00"}},
}


async def test_background_fills_missing_and_reports_new(hass: HomeAssistant, areas) -> None:
    add_entity(hass, "binary_sensor.bad_dachfenster", areas["Bad"], name="Bad Dachfenster", device_class="window", width=0.8, height=1.2)
    window = {**WINDOW, "area_ids": [areas["Bad"]], "attributes": {**WINDOW["attributes"], "contacts_open": ["binary_sensor.bad_dachfenster"]}}
    entry = await setup_entry(hass, subentries=[element_subentry(window)])
    hub = entry.runtime_data
    hmip_entry(hass, _rooms(areas))
    await hub.async_scan()
    await hass.async_block_till_done()
    stored = hub.get("w1")
    # Size from the attributes of the contact; own direction kept
    assert stored.attributes["width_m"] == 0.8
    assert stored.attributes["azimuth"] == 181.0
    assert "entity:binary_sensor.bad_dachfenster" in stored.sources
    # The windows of HA HMIP Thermostate are suggested, not added.
    assert len(hub.elements) == 1
    assert ir.async_get(hass).async_get_issue(DOMAIN, "suggestions") is not None


async def test_delete_puts_sources_on_ignore_list(hass: HomeAssistant, areas) -> None:
    hmip_entry(hass, _rooms(areas))
    window = {**WINDOW, "area_ids": [areas["Bad"]], "sources": ["ha_hmip_thermostate:climate.bad:binary_sensor.bad_dachfenster|cover.bad_rollladen"]}
    entry = await setup_entry(hass, subentries=[element_subentry(window)])
    sub_id = next(iter(entry.subentries))
    hass.config_entries.async_remove_subentry(entry, sub_id)
    await hass.async_block_till_done()
    assert [i["key"] for i in entry.options["ignored"]] == window["sources"]
    plan = entry.runtime_data.make_plan()
    assert all(window["sources"][0] not in d.sources for d in plan.drafts.values())


async def test_incomplete_repair(hass: HomeAssistant, areas) -> None:
    window = {**WINDOW, "id": "w2", "area_ids": [], "attributes": {"tilt": 90.0}}
    entry = await setup_entry(hass, subentries=[element_subentry(window)])
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "incomplete_w2")
    assert issue is not None
    from custom_components.ha_room_properties.repairs import async_create_fix_flow

    flow = await async_create_fix_flow(hass, "incomplete_w2", {"element_id": "w2"})
    flow.hass = hass
    result = await flow.async_step_init()
    assert [str(k) for k in result["data_schema"].schema] == ["name", "area", "azimuth"]
    await flow.async_step_complete({"area": areas["Bad"], "azimuth": 180})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, "incomplete_w2") is None
    assert entry.runtime_data.get("w2").source_of("azimuth") == "user"


async def test_thermostat_rule(hass: HomeAssistant, areas) -> None:
    add_entity(hass, "climate.bad", areas["Bad"], state="heat")
    floor = {"id": "c1", "type": "climate", "scope": "room", "area_ids": [areas["Bad"]], "attributes": {"emitter": "underfloor", "function": "heat"}}
    entry = await setup_entry(hass, subentries=[element_subentry(floor)])
    # One heating: the thermostat of the room
    assert api.get_climate(hass, area_id=areas["Bad"])[0].climate_entity == "climate.bad"
    radiator = {"id": "c2", "type": "climate", "scope": "room", "area_ids": [areas["Bad"]], "attributes": {"emitter": "radiator", "function": "heat"}}
    hass.config_entries.async_add_subentry(entry, entry.runtime_data.new_subentry(__import__("custom_components.ha_room_properties.model", fromlist=["Element"]).Element.from_data(radiator)))
    await hass.async_block_till_done()
    # Two: each needs its own.
    assert [c.climate_entity for c in api.get_climate(hass, area_id=areas["Bad"])] == [None, None]
    assert "climate_entity" in entry.runtime_data.missing(entry.runtime_data.get("c1"))


async def test_sensor_signal_websocket_diagnostics(hass: HomeAssistant, areas, hass_ws_client) -> None:
    window = {**WINDOW, "area_ids": [areas["Bad"]]}
    entry = await setup_entry(hass, subentries=[element_subentry(window)])
    state = hass.states.get("sensor.raumeigenschaften_bad")
    assert state is not None and state.state == "1"
    assert state.attributes["windows"][0]["u_value"] == 0.6
    updates = []
    from homeassistant.helpers.dispatcher import async_dispatcher_connect

    async_dispatcher_connect(hass, SIGNAL_UPDATED, updates.append)
    sub = next(iter(entry.subentries.values()))
    data = {**sub.data, "area_ids": [areas["Büro"]]}
    hass.config_entries.async_update_subentry(entry, sub, data=data)
    await hass.async_block_till_done()
    assert updates and updates[0].area_ids == {areas["Bad"], areas["Büro"]}
    assert next(iter(entry.subentries.values())).title == "Büro · Dachfenster"
    assert hass.states.get("sensor.raumeigenschaften_buro") is not None
    assert hass.states.get("sensor.raumeigenschaften_bad").state == "0"
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/list", "area_id": areas["Büro"]})
    response = await client.receive_json()
    assert response["result"]["elements"][0]["name"] == "Dachfenster"
    await client.send_json({"id": 2, "type": f"{DOMAIN}/types"})
    response = await client.receive_json()
    assert "window" in [t["key"] for t in response["result"]["types"]]
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["elements"][0]["data"]["id"] == "w1"


async def test_rescan_options(hass: HomeAssistant, areas) -> None:
    hmip_entry(hass, _rooms(areas))
    entry = await setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "rescan"})
    assert result["step_id"] == "review_choose"
    options = [o["value"] for o in result["data_schema"].schema["accept"].config["options"]]
    first, second, *rest = options
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"accept": [first], "ignore": [second]})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert len(entry.subentries) == 1
    assert len(entry.options["ignored"]) == 1
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "rescan"})
    left = [o["value"] for o in result["data_schema"].schema["accept"].config["options"]]
    assert len(left) == len(rest)
