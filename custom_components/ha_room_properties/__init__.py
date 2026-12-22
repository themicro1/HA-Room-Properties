"""Room properties: one place for windows, heating, ventilation and more."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, ENTRY_VERSION, PANEL_URL, VERSION
from .hub import RoomProperties, RoomPropertiesConfigEntry
from .labels import language
from .websocket import async_register_commands

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
STATIC_URL = f"/{DOMAIN}_static"
# Panel and dashboard card in one file
SCRIPT_URL = f"{STATIC_URL}/room-properties.js?v={VERSION}"
PANEL_TITLE = {"de": "Raumeigenschaften", "en": "Room properties"}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the WebSocket commands, the script of panel and card."""
    async_register_commands(hass)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), cache_headers=False)]
    )
    # The card is offered in every dashboard.
    frontend.add_extra_js_url(hass, SCRIPT_URL)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> bool:
    """Set up the config entry."""
    hub = RoomProperties(hass, entry)
    entry.runtime_data = hub
    await hub.async_start()
    entry.async_on_unload(hub.async_stop)
    # Changes of the options are taken without a reload.
    entry.async_on_unload(entry.add_update_listener(_async_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if PANEL_URL not in hass.data.get(frontend.DATA_PANELS, {}):
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name="room-properties-panel",
            frontend_url_path=PANEL_URL,
            module_url=SCRIPT_URL,
            sidebar_title=PANEL_TITLE[language(hass.config.language)],
            sidebar_icon="mdi:home-search-outline",
            require_admin=True,
        )
    return True


async def _async_updated(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
    entry.runtime_data.async_entry_updated()


async def async_migrate_entry(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> bool:
    """Migrate older config entries; subentries move to the storage on start."""
    return entry.version <= ENTRY_VERSION


async def async_unload_entry(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> bool:
    """Unload the config entry."""
    frontend.async_remove_panel(hass, PANEL_URL, warn_if_unknown=False)
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_flush()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
    """Delete the stored elements with the entry."""
    from homeassistant.helpers.storage import Store

    from .const import STORAGE_VERSION

    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
