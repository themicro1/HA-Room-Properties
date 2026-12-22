"""One sensor per area, on a device per area.

State: what the area has, as text for people ("2× Fenster, 1× Behang").
Attributes: the number of elements and the elements by type, so templates
and integrations without Python can read them; not stored in the recorder.
The device of the area links to the panel, ready to edit (admins only).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import MATCH_ALL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, PANEL_URL, SIGNAL_UPDATED
from .hub import RoomProperties, RoomPropertiesConfigEntry, Update
from .labels import TYPE_LABELS, language

# Home Assistant keeps at most 255 characters of a state
MAX_STATE = 255

# Attribute per type: plural names
PLURAL = {
    "window": "windows",
    "shading": "shading",
    "climate": "climate",
    "ventilation": "ventilation",
    "room": "room",
    "connection": "connections",
    "air_treatment": "air_treatment",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoomPropertiesConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a sensor for every area with elements, later ones as they come."""
    hub = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add(_update: Update | None = None) -> None:
        areas = {a.id for a in ar.async_get(hass).async_list_areas()}
        new = sorted((hub.area_ids_in_use() & areas) - known)
        if new:
            known.update(new)
            async_add_entities(AreaSensor(hub, area_id) for area_id in new)

    _move_areas_to_devices(hass, entry)
    _add()
    _remove_old_device(hass, entry)
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_UPDATED, _add))


@callback
def _remove_old_device(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
    """Before 0.4 one device held every sensor; it is empty now."""
    registry = dr.async_get(hass)
    if (device := registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)) is not None:
        registry.async_remove_device(device.id)


@callback
def _move_areas_to_devices(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
    """Before 0.4 the sensors had their own area; now their devices have it."""
    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if item.domain == "sensor" and item.area_id is not None:
            registry.async_update_entity(item.entity_id, area_id=None)


def summary(hub: RoomProperties, area_id: str, lang: str) -> str:
    """Return what an area has as text, e.g. "2× Fenster, 1× Behang"."""
    names = TYPE_LABELS[language(lang)]
    counts: dict[str, int] = {}
    for element in hub.query(area_id=area_id):
        counts[element.type] = counts.get(element.type, 0) + 1
    parts = [
        f"{count}× {names.get(key, key) if ptype.builtin else (ptype.name or key)}"
        for key, ptype in hub.types.items()
        if (count := counts.get(key))
    ]
    text = ", ".join(parts)
    if len(text) > MAX_STATE:
        text = text[: MAX_STATE - 2].rsplit(", ", 1)[0] + " …"
    return text


class AreaSensor(SensorEntity):
    """The room properties of one area."""

    _attr_has_entity_name = True
    # The sensor is named like its device: "Raumeigenschaften Bad"
    _attr_name = None
    _attr_should_poll = False
    _attr_icon = "mdi:home-search-outline"
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, hub: RoomProperties, area_id: str) -> None:
        """Initialize."""
        self._hub = hub
        self._area_id = area_id
        self._attr_unique_id = f"{hub.entry.entry_id}_{area_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{hub.entry.entry_id}_{area_id}")},
            name=self._device_name(),
            entry_type=DeviceEntryType.SERVICE,
            # Opens the panel at this area, ready to edit; the panel is for admins only
            configuration_url=f"homeassistant://{PANEL_URL}?area={area_id}&edit=1",
        )

    def _device_name(self) -> str:
        area = ar.async_get(self._hub.hass).async_get_area(self._area_id)
        return f"{self._hub.entry.title} {area.name if area else self._area_id}"

    def _device(self) -> dr.DeviceEntry | None:
        entry_id = self._hub.entry.entry_id
        return dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, f"{entry_id}_{self._area_id}"), entry_id)

    def _update_name(self) -> None:
        """Follow a renamed area."""
        if (device := self._device()) is not None and device.name != (name := self._device_name()):
            dr.async_get(self.hass).async_update_device(device.id, name=name)

    async def async_added_to_hass(self) -> None:
        """Put the device into its area and follow changes."""
        if (device := self._device()) is not None and device.area_id is None:
            dr.async_get(self.hass).async_update_device(device.id, area_id=self._area_id)
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self._on_update)
        )

    @callback
    def _on_update(self, update: Update) -> None:
        if self._area_id in update.area_ids:
            self._update_name()
            self.async_write_ha_state()

    @property
    def native_value(self) -> str:
        """Return what the area has, as text."""
        return summary(self._hub, self._area_id, self.hass.config.language)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the elements by type."""
        from . import views

        elements = self._hub.query(area_id=self._area_id)
        attributes: dict[str, Any] = {"area_id": self._area_id, "count": len(elements)}
        for element in elements:
            key = PLURAL.get(element.type, element.type)
            attributes.setdefault(key, []).append(views.view(self._hub, element))
        return attributes
