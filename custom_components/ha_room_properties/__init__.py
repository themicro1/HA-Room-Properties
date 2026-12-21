"""Room properties: one place for windows, heating, ventilation and more."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, ENTRY_VERSION
from .hub import RoomProperties, RoomPropertiesConfigEntry
from .websocket import async_register_commands

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the WebSocket commands."""
    async_register_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> bool:
    """Set up the config entry."""
    hub = RoomProperties(hass, entry)
    entry.runtime_data = hub
    await hub.async_start()
    entry.async_on_unload(hub.async_stop)
    # Changes of elements and options are taken without a reload.
    entry.async_on_unload(entry.add_update_listener(_async_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_updated(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
    entry.runtime_data.async_entry_updated()


async def async_migrate_entry(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> bool:
    """Migrate older config entries; elements migrate per type on load."""
    return entry.version <= ENTRY_VERSION


async def async_unload_entry(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> bool:
    """Unload the config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
