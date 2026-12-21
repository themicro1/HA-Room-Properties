"""Shared fixtures."""

from __future__ import annotations

from types import MappingProxyType

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_room_properties.const import DOMAIN
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er

HMIP = "ha_hmip_thermostate"


@pytest.fixture(autouse=True)
def _integration(hass, enable_custom_integrations):
    """Load custom integrations."""
    yield


@pytest.fixture
def areas(hass: HomeAssistant) -> dict[str, str]:
    """Create neutral areas: Bad, Büro, Wohnen, Küche."""
    registry = ar.async_get(hass)
    return {
        name: registry.async_create(name).id
        for name in ("Bad", "Büro", "Wohnen", "Küche")
    }


def add_entity(
    hass: HomeAssistant,
    entity_id: str,
    area_id: str | None,
    *,
    state: str = "off",
    name: str | None = None,
    **attributes,
) -> None:
    """Register an entity in an area and give it a state."""
    domain, object_id = entity_id.split(".", 1)
    registry = er.async_get(hass)
    entry = registry.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id)
    if entry.entity_id != entity_id:
        registry.async_update_entity(entry.entity_id, new_entity_id=entity_id)
    registry.async_update_entity(entity_id, area_id=area_id)
    hass.states.async_set(entity_id, state, {"friendly_name": name or object_id, **attributes})


def hmip_entry(hass: HomeAssistant, rooms: list[dict], glazing: str = "triple") -> MockConfigEntry:
    """Add a config entry of HA HMIP Thermostate (not loaded)."""
    entry = MockConfigEntry(
        domain=HMIP,
        title="HA HMIP Thermostate",
        options={"glazing": glazing},
        subentries_data=[
            ConfigSubentryData(
                data=MappingProxyType(room["data"]),
                subentry_type="room",
                title=room["title"],
                unique_id=room["data"]["climate"],
            )
            for room in rooms
        ],
    )
    entry.add_to_hass(hass)
    return entry


async def setup_entry(hass: HomeAssistant, options: dict | None = None, subentries=()) -> MockConfigEntry:
    """Set up the room properties with elements."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Raumeigenschaften",
        options=options or {"glazing": "double", "ignored": []},
        subentries_data=list(subentries),
        version=1,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def element_subentry(data: dict) -> ConfigSubentryData:
    """Return a subentry for an element."""
    return ConfigSubentryData(
        data=MappingProxyType(data),
        subentry_type=data["type"],
        title=data.get("name") or data["type"],
        unique_id=data["id"],
    )
