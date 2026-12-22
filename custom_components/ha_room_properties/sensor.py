"""Two sensors per area.

"Eigenschaften"/"properties": a short text listing what the area has, for
people. The count sensor (hidden): number of elements, the elements as
attributes, so templates and integrations without Python can read them. The
lists are not stored in the recorder.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import MATCH_ALL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, SIGNAL_UPDATED
from .hub import RoomProperties, RoomPropertiesConfigEntry, Update
from .labels import TYPE_LABELS, language

# Option set once the count sensors of an older version were hidden
COUNT_HIDDEN = "count_sensor_hidden"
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
            async_add_entities(
                sensor for area_id in new for sensor in (AreaSummary(hub, area_id), AreaSensor(hub, area_id))
            )

    _hide_old_count_sensors(hass, entry)
    _add()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_UPDATED, _add))


@callback
def _hide_old_count_sensors(hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
    """Hide the count sensors of older versions once; the text sensor is shown instead."""
    if entry.options.get(COUNT_HIDDEN):
        return
    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if item.domain == "sensor" and not item.unique_id.endswith("_summary") and item.hidden_by is None:
            registry.async_update_entity(item.entity_id, hidden_by=er.RegistryEntryHider.INTEGRATION)
    hass.config_entries.async_update_entry(entry, options={**entry.options, COUNT_HIDDEN: True})


def summary(hub: RoomProperties, area_id: str, lang: str) -> str:
    """Return what an area has as text, e.g. "2× Fenster, 1× Behang"."""
    names = TYPE_LABELS[language(lang)]
    counts: dict[str, int] = {}
    for element in hub.query(area_id=area_id):
        counts[element.type] = counts.get(element.type, 0) + 1
    parts = []
    for key, ptype in hub.types.items():
        if count := counts.get(key):
            parts.append(f"{count}× {names.get(key, key) if ptype.builtin else (ptype.name or key)}")
    text = ", ".join(parts)
    if len(text) > MAX_STATE:
        text = text[: MAX_STATE - 1].rsplit(", ", 1)[0] + " …"
    return text


class AreaSensor(SensorEntity):
    """The room properties of one area: count, and the elements as attributes."""

    _attr_has_entity_name = True
    # Shown is the text sensor; this one is for templates
    _attr_entity_registry_visible_default = False
    _attr_translation_key = "area"
    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:home-search-outline"
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, hub: RoomProperties, area_id: str) -> None:
        """Initialize."""
        self._hub = hub
        self._area_id = area_id
        self._attr_unique_id = f"{hub.entry.entry_id}_{area_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hub.entry.entry_id)},
            name=hub.entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )
        self._update_name()

    def _update_name(self) -> None:
        area = ar.async_get(self._hub.hass).async_get_area(self._area_id)
        self._attr_translation_placeholders = {"area": area.name if area else self._area_id}

    async def async_added_to_hass(self) -> None:
        """Put the sensor into its area and follow changes."""
        registry = er.async_get(self.hass)
        if (entry := registry.async_get(self.entity_id)) is not None and entry.area_id is None:
            registry.async_update_entity(self.entity_id, area_id=self._area_id)
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self._on_update)
        )

    @callback
    def _on_update(self, update: Update) -> None:
        if self._area_id in update.area_ids:
            self._update_name()
            self.async_write_ha_state()

    @property
    def native_value(self) -> int:
        """Return the number of elements serving the area."""
        return len(self._hub.query(area_id=self._area_id))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the elements by type."""
        from . import views

        attributes: dict[str, Any] = {"area_id": self._area_id}
        for element in self._hub.query(area_id=self._area_id):
            key = PLURAL.get(element.type, element.type)
            attributes.setdefault(key, []).append(views.view(self._hub, element))
        return attributes


class AreaSummary(AreaSensor):
    """What one area has, as text for people."""

    _attr_translation_key = "summary"
    _attr_state_class = None
    _attr_entity_registry_visible_default = True
    _attr_icon = "mdi:home-search-outline"

    def __init__(self, hub: RoomProperties, area_id: str) -> None:
        """Initialize."""
        super().__init__(hub, area_id)
        self._attr_unique_id = f"{hub.entry.entry_id}_{area_id}_summary"

    @property
    def native_value(self) -> str:  # type: ignore[override]
        """Return the properties of the area as text."""
        return summary(self._hub, self._area_id, self.hass.config.language)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the area; the elements are at the count sensor."""
        return {"area_id": self._area_id}
