"""Background reading, deleting, repairs, sensor, WebSocket, diagnostics."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.ha_room_properties.const import DOMAIN, SIGNAL_UPDATED
from custom_components.ha_room_properties.diagnostics import async_get_config_entry_diagnostics

from .conftest import add_element, add_entity, element_subentry, hmip_entry, setup_entry, typed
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
    entry = await setup_entry(hass, options={"glazing": "double", "auto_add": False}, subentries=[element_subentry(window)])
    hub = entry.runtime_data
    hmip_entry(hass, _rooms(areas))
    await hub.async_scan()
    await hass.async_block_till_done()
    stored = hub.get("w1")
    # Size from the attributes of the contact; own direction kept
    assert stored.attributes["width_m"] == 0.8
    assert stored.attributes["azimuth"] == 181.0
    assert "entity:binary_sensor.bad_dachfenster" in stored.sources
    # Without auto_add the windows of HA HMIP Thermostate are suggested, not added.
    assert len(hub.elements) == 1
    assert ir.async_get(hass).async_get_issue(DOMAIN, "suggestions") is not None


async def test_clear_new_elements_are_taken(hass: HomeAssistant, areas) -> None:
    add_entity(hass, "binary_sensor.kueche_fenster", areas["Küche"], name="Küche Fenster", device_class="window")
    entry = await setup_entry(hass)
    hub = entry.runtime_data
    hmip_entry(hass, _rooms(areas))
    await hub.async_scan()
    await hass.async_block_till_done()
    origins = {s.split(":")[0] for e in hub.elements.values() for s in e.sources}
    # Clear ones of HA HMIP Thermostate are taken; guesses from entities stay suggestions
    assert hub.elements and origins == {"ha_hmip_thermostate"}
    assert any(d.sources == ("entity:binary_sensor.kueche_fenster",) or "entity:binary_sensor.kueche_fenster" in d.sources for d in hub.plan.drafts.values())
    # A second scan adds nothing twice
    count = len(hub.elements)
    await hub.async_scan()
    assert len(hub.elements) == count


async def test_subentries_move_to_storage(hass: HomeAssistant, areas) -> None:
    window = {**WINDOW, "area_ids": [areas["Bad"]]}
    entry = await setup_entry(hass, options={"glazing": "double", "ignored": [{"key": "entity:x", "changed": ""}]}, subentries=[element_subentry(window)])
    assert entry.subentries == {}
    assert "ignored" not in entry.options
    assert entry.minor_version == 2
    hub = entry.runtime_data
    assert hub.get("w1").name == "Dachfenster"
    assert hub.ignored[0]["key"] == "entity:x"


async def test_delete_puts_sources_on_ignore_list(hass: HomeAssistant, areas) -> None:
    hmip_entry(hass, _rooms(areas))
    entry = await setup_entry(hass)
    window = {**WINDOW, "area_ids": [areas["Bad"]], "sources": ["ha_hmip_thermostate:climate.bad:binary_sensor.bad_dachfenster|cover.bad_rollladen"]}
    add_element(entry, window)
    entry.runtime_data.async_remove("w1")
    assert [i["key"] for i in entry.runtime_data.ignored] == window["sources"]
    plan = entry.runtime_data.make_plan()
    assert all(window["sources"][0] not in d.sources for d in plan.drafts.values())


async def test_incomplete_repair(hass: HomeAssistant, areas) -> None:
    entry = await setup_entry(hass)
    add_element(entry, {**WINDOW, "id": "w2", "area_ids": [], "attributes": {"tilt": 90.0}})
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "incomplete")
    assert issue is not None and issue.learn_more_url == "homeassistant://room-properties?view=incomplete"
    assert issue.translation_placeholders["count"] == "1"
    from custom_components.ha_room_properties.model import user_values

    hub = entry.runtime_data
    hub.async_save(user_values(hub.get("w2"), {"area_ids": [areas["Bad"]], "azimuth": 180}))
    assert ir.async_get(hass).async_get_issue(DOMAIN, "incomplete") is None


async def test_thermostat_rule(hass: HomeAssistant, areas) -> None:
    add_entity(hass, "climate.bad", areas["Bad"], state="heat")
    entry = await setup_entry(hass)
    add_element(entry, {"id": "c1", "type": "climate", "scope": "room", "area_ids": [areas["Bad"]], "attributes": {"emitter": "underfloor", "function": "heat"}})
    # One heating: the thermostat of the room
    assert typed(hass, "climate", areas["Bad"])[0].climate_entity == "climate.bad"
    add_element(entry, {"id": "c2", "type": "climate", "scope": "room", "area_ids": [areas["Bad"]], "attributes": {"emitter": "radiator", "function": "heat"}})
    # Two: each needs its own.
    assert [c.climate_entity for c in typed(hass, "climate", areas["Bad"])] == [None, None]
    assert "climate_entity" in entry.runtime_data.missing(entry.runtime_data.get("c1"))


async def test_sensor_signal_websocket_diagnostics(hass: HomeAssistant, areas, hass_ws_client) -> None:
    window = {**WINDOW, "area_ids": [areas["Bad"]]}
    entry = await setup_entry(hass, subentries=[element_subentry(window)])
    state = hass.states.get("sensor.raumeigenschaften_bad")
    # Text for people; the number and the elements are attributes
    assert state is not None and state.state == "1× Window"
    assert state.attributes["count"] == 1
    assert state.attributes["windows"][0]["u_value"] == 0.6
    from homeassistant.helpers import device_registry as dr

    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, f"{entry.entry_id}_{areas['Bad']}"), entry.entry_id)
    assert device.area_id == areas["Bad"]
    assert device.configuration_url == f"homeassistant://room-properties?area={areas['Bad']}&edit=1"
    updates = []
    from homeassistant.helpers.dispatcher import async_dispatcher_connect

    async_dispatcher_connect(hass, SIGNAL_UPDATED, updates.append)
    from custom_components.ha_room_properties.model import user_values

    hub = entry.runtime_data
    hub.async_save(user_values(hub.get("w1"), {"area_ids": [areas["Büro"]]}))
    await hass.async_block_till_done()
    assert updates and updates[0].area_ids == {areas["Bad"], areas["Büro"]}
    assert hub.title(hub.get("w1")) == "Büro · Dachfenster"
    assert hass.states.get("sensor.raumeigenschaften_buro") is not None
    assert hass.states.get("sensor.raumeigenschaften_bad").state == ""
    assert hass.states.get("sensor.raumeigenschaften_bad").attributes["count"] == 0
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/query", "area_id": areas["Büro"], "fields": ["Name"]})
    response = await client.receive_json()
    assert response["result"]["elements"][0]["values"]["Name"] == "Dachfenster"
    # The old list command is gone
    await client.send_json({"id": 3, "type": f"{DOMAIN}/list"})
    assert (await client.receive_json())["success"] is False
    await client.send_json({"id": 2, "type": f"{DOMAIN}/types"})
    response = await client.receive_json()
    assert "window" in [t["key"] for t in response["result"]["types"]]
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["elements"][0]["data"]["id"] == "w1"


async def test_sensor_of_older_version_moves_to_area_device(hass: HomeAssistant, areas) -> None:
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(domain=DOMAIN, title="Raumeigenschaften", options={"glazing": "double"}, version=1, minor_version=2)
    entry.add_to_hass(hass)
    old = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, entry.entry_id)}, name="Raumeigenschaften")
    er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, f"{entry.entry_id}_{areas['Bad']}", config_entry=entry, device_id=old.id,
        suggested_object_id="raumeigenschaften_bad", has_entity_name=True, original_name="Bad",
    )
    er.async_get(hass).async_update_entity("sensor.raumeigenschaften_bad", area_id=areas["Bad"])
    assert await hass.config_entries.async_setup(entry.entry_id)
    add_element(entry, {**WINDOW, "area_ids": [areas["Bad"]]})
    await hass.async_block_till_done()
    state = hass.states.get("sensor.raumeigenschaften_bad")
    assert state is not None and state.attributes["count"] == 1
    assert er.async_get(hass).async_get("sensor.raumeigenschaften_bad").area_id is None
    assert dr.async_get(hass).async_get(old.id) is None
