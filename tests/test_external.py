"""Sources registered by other integrations (api.register_source)."""

from homeassistant.core import HomeAssistant

from custom_components.ha_room_properties import api
from custom_components.ha_room_properties.sources import is_enabled

from .conftest import add_entity, element_subentry, setup_entry


def _unit(area_id: str, **values) -> api.SourceElement:
    return api.SourceElement(
        key="aa:bb:cc:00:00:01",
        type="ventilation",
        area_ids=(area_id,),
        name="Lüfter A",
        values={
            "system": "decentral_pushpull",
            "fan_entity": "fan.unit_a",
            "humidity_entity": "sensor.unit_a_humidity",
            **values,
        },
        members=("fan.unit_a",),
    )


async def test_registered_source_is_suggested(hass: HomeAssistant, areas) -> None:
    """Without auto_add a new element of a registered source is a suggestion, and replaces the guess of its fan."""
    add_entity(hass, "fan.unit_a", areas["Bad"])
    entry = await setup_entry(hass, options={"glazing": "double", "auto_add": False})
    hub = entry.runtime_data
    remove = api.register_source(hass, "nodes", "Nodes", lambda _hass: [_unit(areas["Bad"])])
    await hub.async_scan()
    plan = hub.plan
    drafts = [d for d in plan.drafts.values() if d.type == "ventilation"]
    assert len(drafts) == 1
    draft = drafts[0]
    assert draft.sources == ("nodes:aa:bb:cc:00:00:01",) or list(draft.sources) == ["nodes:aa:bb:cc:00:00:01"]
    assert draft.attributes["humidity_entity"] == "sensor.unit_a_humidity"
    assert draft.area_ids == (areas["Bad"],) or list(draft.area_ids) == [areas["Bad"]]
    # Not stored without the user
    assert hub.elements == {}
    remove()
    await hub.async_scan()
    assert not [d for d in hub.plan.drafts.values() if d.sources and "nodes:" in d.sources[0]]


async def test_registered_source_fills_existing_element(hass: HomeAssistant, areas) -> None:
    """An element with the same fan gets the missing values; user values stay."""
    unit = {
        "id": "v1",
        "type": "ventilation",
        "scope": "room",
        "area_ids": [areas["Bad"]],
        "name": "Bad Lüfter",
        "attributes": {"system": "decentral_pushpull", "fan_entity": "fan.unit_a", "airflow_m3h": 30},
        "sources": [],
        "meta": {
            "system": {"source": "user", "changed": "2026-12-01T00:00:00+00:00"},
            "fan_entity": {"source": "user", "changed": "2026-12-01T00:00:00+00:00"},
            "airflow_m3h": {"source": "user", "changed": "2026-12-01T00:00:00+00:00"},
        },
    }
    entry = await setup_entry(hass, subentries=[element_subentry(unit)])
    hub = entry.runtime_data
    api.register_source(
        hass, "nodes", "Nodes", lambda _hass: [_unit(areas["Bad"], airflow_m3h=40, state_entity="sensor.unit_a_state")]
    )
    await hub.async_scan()
    await hass.async_block_till_done()
    stored = api.query(hass, "Lüftung", ["Raumfeuchte", "Zustand", "Volumenstrom"], area_id=areas["Bad"])
    assert len(stored) == 1
    assert stored[0]["Raumfeuchte"] == "sensor.unit_a_humidity"
    assert stored[0]["Zustand"] == "sensor.unit_a_state"
    assert stored[0]["Volumenstrom"] == 30  # entered by the user: only a suggestion
    assert "nodes:aa:bb:cc:00:00:01" in hub.get("v1").sources


async def test_source_changed_and_registration_trigger_scan(hass: HomeAssistant, areas) -> None:
    """Registering after the start and source_changed() schedule a scan."""
    entry = await setup_entry(hass)
    hub = entry.runtime_data
    scheduled: list[int] = []

    class FakeDebouncer:
        def async_schedule_call(self) -> None:
            scheduled.append(1)

        def async_cancel(self) -> None:
            pass

    real = hub._scan  # noqa: SLF001
    real.async_cancel()  # no timer of the real one may stay behind
    hub._scan = FakeDebouncer()  # noqa: SLF001
    remove = api.register_source(hass, "nodes", "Nodes", lambda _hass: [])
    assert len(scheduled) == 1
    api.source_changed(hass, "nodes")
    assert len(scheduled) == 2
    remove()
    assert len(scheduled) == 3
    api.source_changed(hass, "nodes")  # gone: nothing
    assert len(scheduled) == 3
    hub._scan = real  # noqa: SLF001


async def test_register_before_setup(hass: HomeAssistant, areas) -> None:
    """A source registered before Room Properties is set up is read too."""
    api.register_source(hass, "nodes", "Nodes", lambda _hass: [_unit(areas["Bad"])])
    entry = await setup_entry(hass)
    await entry.runtime_data.async_scan()
    # Clear (one area, no possible duplicate): taken without asking
    stored = [e for e in entry.runtime_data.elements.values() if e.type == "ventilation"]
    assert len(stored) == 1 and stored[0].attributes["humidity_entity"] == "sensor.unit_a_humidity"


def test_new_sources_are_on() -> None:
    """Sources registered after the settings were saved are on until switched off."""
    assert is_enabled("nodes", {})
    assert is_enabled("nodes", {"sources": ["entities"]})  # saved before 0.2.0
    assert not is_enabled("ha_hmip_thermostate", {"sources": ["entities"]})
    assert not is_enabled("nodes", {"sources": ["entities"], "sources_offered": ["entities", "nodes"]})
    assert is_enabled("other", {"sources": ["entities"], "sources_offered": ["entities", "nodes"]})


def test_invalid_key(hass: HomeAssistant) -> None:
    """Keys must not contain ":"."""
    import pytest

    with pytest.raises(ValueError):
        api.register_source(hass, "a:b", "x", lambda _hass: [])


def test_names_like_query(hass: HomeAssistant) -> None:
    """Type and values may be given by any name api.query() knows; unknown ones are dropped."""
    from custom_components.ha_room_properties.sources.external import to_candidate

    element = api.SourceElement(
        key="k1",
        type="Lüftung",
        values={"Lüfter": "fan.a", "Raumfeuchte": "sensor.rh", "Störung": "binary_sensor.f", "Rahmenfarbe": "rot"},
    )
    candidate = to_candidate(hass, {}, "nodes", element)
    assert candidate is not None
    assert candidate.type == "ventilation"
    assert {k: v.value for k, v in candidate.values.items()} == {
        "fan_entity": "fan.a",
        "humidity_entity": "sensor.rh",
        "problem_entity": "binary_sensor.f",
    }
    assert to_candidate(hass, {}, "nodes", api.SourceElement(key="k2", type="Raumschiff")) is None
