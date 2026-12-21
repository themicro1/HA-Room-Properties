"""Reader for the entities of each area.

Contacts and blinds of the same window are put together by their names.
Attributes set with "homeassistant: customize:" (azimuth, tilt, ...) are taken
as values of the window, with the entity as their source.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .. import window_names
from ..const import (
    CONF_ATTRIBUTE_NAMES,
    CONF_NAME_WORDS,
    DEFAULT_ATTRIBUTE_NAMES,
    DOMAIN,
    GLAZING,
    SOURCE_ENTITY,
)
from .base import GUESS, LIKELY, Candidate, FieldValue, SourceReader
from .helpers import SHADING_KIND, device_class_of, entity_name, role_of

ENTITIES = "entities"
# Order of the entities whose key names a window: contacts before blinds
ROLE_ORDER = ("contacts_open", "contacts_combined", "actuators", "cover")
# Entities of these integrations are no devices of a room
IGNORED_PLATFORMS = frozenset({DOMAIN, "ha_hmip_thermostate"})
HUMIDIFIER_DEVICE = {"dehumidifier": "dehumidifier", "humidifier": "humidifier"}


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def entities_by_area(hass: HomeAssistant) -> dict[str, list[str]]:
    """Return the enabled entities of each area, by entity or device area."""
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    found: dict[str, list[str]] = {}
    for entry in entities.entities.values():
        if entry.disabled_by is not None or entry.platform in IGNORED_PLATFORMS:
            continue
        area_id = entry.area_id
        if area_id is None and entry.device_id:
            device = devices.async_get(entry.device_id)
            area_id = device.area_id if device else None
        if area_id:
            found.setdefault(area_id, []).append(entry.entity_id)
    return found


class EntityReader(SourceReader):
    """Reads contacts, blinds, fans and humidifiers of every area."""

    key = ENTITIES

    def candidates(
        self, hass: HomeAssistant, options: Mapping[str, Any]
    ) -> list[Candidate]:
        """Return windows, blinds and devices found in the areas."""
        attribute_names = {**DEFAULT_ATTRIBUTE_NAMES, **(options.get(CONF_ATTRIBUTE_NAMES) or {})}
        words = [w.strip() for w in str(options.get(CONF_NAME_WORDS) or "").split(",") if w.strip()]
        areas = ar.async_get(hass)
        found: list[Candidate] = []
        for area_id, entity_ids in sorted(entities_by_area(hass).items()):
            area = areas.async_get_area(area_id)
            if area is None:
                continue
            found.extend(self._area(hass, area, sorted(entity_ids), attribute_names, words))
        return found

    def _area(
        self,
        hass: HomeAssistant,
        area: ar.AreaEntry,
        entity_ids: list[str],
        attribute_names: Mapping[str, str],
        words: list[str],
    ) -> list[Candidate]:
        roles = {e: role_of(hass, e, strict=True) for e in entity_ids}
        window_entities = [e for e in entity_ids if roles[e]]
        found: list[Candidate] = []
        suggestions = window_names.suggest(
            [(e, entity_name(hass, e)) for e in window_entities],
            remove=[area.name, *area.aliases],
            extra_words=words,
            fallback="",
        )
        for suggestion in suggestions:
            ids = sorted(suggestion.entity_ids, key=lambda e: (ROLE_ORDER.index(roles[e]), e))
            window_ids = [e for e in ids if roles[e] != "cover"]
            covers = [e for e in ids if roles[e] == "cover"]
            window_key: str | None = None
            if window_ids:
                window_key = f"{SOURCE_ENTITY}{window_ids[0]}"
                found.append(
                    self._window(
                        hass, area, window_key, suggestion.name, window_ids, roles,
                        attribute_names, with_cover=bool(covers),
                    )
                )
            for cover in covers:
                values: dict[str, FieldValue] = {
                    "area_ids": FieldValue([area.id], f"{SOURCE_ENTITY}{cover}"),
                    "cover_entity": FieldValue(cover, f"{SOURCE_ENTITY}{cover}"),
                    "kind": FieldValue(
                        SHADING_KIND.get(device_class_of(hass, cover) or "", "roller_shutter"),
                        f"{SOURCE_ENTITY}{cover}",
                        LIKELY,
                    ),
                }
                if suggestion.name:
                    values["name"] = FieldValue(suggestion.name, f"{SOURCE_ENTITY}{cover}", LIKELY)
                links = {}
                if window_key:
                    links["window_ids"] = (window_key,)
                elif self._attribute(hass, cover, attribute_names.get("azimuth") or "") is not None:
                    # A blind alone with a direction: the window behind it
                    window_key = f"{SOURCE_ENTITY}{cover}#window"
                    found.append(
                        self._window(hass, area, window_key, suggestion.name, [], roles, attribute_names, attribute_entities=[cover])
                    )
                    links["window_ids"] = (window_key,)
                found.append(
                    Candidate(
                        source_key=f"{SOURCE_ENTITY}{cover}",
                        type="shading",
                        origin=ENTITIES,
                        values=values,
                        links=links,
                        label=f"{area.name} · {entity_name(hass, cover)}",
                    )
                )
        for entity_id in entity_ids:
            if (candidate := self._device(hass, area, entity_id)) is not None:
                found.append(candidate)
        return found

    @staticmethod
    def _attribute(hass: HomeAssistant, entity_id: str, name: str) -> Any:
        state = hass.states.get(entity_id)
        return state.attributes.get(name) if state else None

    def _window(
        self,
        hass: HomeAssistant,
        area: ar.AreaEntry,
        key: str,
        name: str,
        entity_ids: list[str],
        roles: Mapping[str, str | None],
        attribute_names: Mapping[str, str],
        attribute_entities: list[str] | None = None,
        *,
        with_cover: bool = False,
    ) -> Candidate:
        first = entity_ids[0] if entity_ids else (attribute_entities or [""])[0]
        source = f"{SOURCE_ENTITY}{first}"
        values: dict[str, FieldValue] = {"area_ids": FieldValue([area.id], source)}
        if name:
            values["name"] = FieldValue(name, source, LIKELY)
        by_role: dict[str, list[str]] = {}
        for entity_id in entity_ids:
            by_role.setdefault(str(roles[entity_id]), []).append(entity_id)
        for role, ids in by_role.items():
            values[role] = FieldValue(sorted(ids), source)
        door = any(device_class_of(hass, e) == "door" for e in entity_ids)
        if door:
            values["kind"] = FieldValue("door", source, LIKELY)
        # customize attributes of the contacts and blinds
        for entity_id in [*entity_ids, *(attribute_entities or [])]:
            for field_key, attribute in attribute_names.items():
                if field_key in values or not attribute:
                    continue
                raw = self._attribute(hass, entity_id, attribute)
                if raw is None:
                    continue
                value: Any = raw if field_key == "glazing" else _number(raw)
                if field_key == "glazing" and raw not in GLAZING:
                    continue
                if value is not None:
                    values[field_key] = FieldValue(value, f"{SOURCE_ENTITY}{entity_id}")
        return Candidate(
            source_key=key,
            type="window",
            origin=ENTITIES,
            values=values,
            # A door contact alone may also be an inner door: only a guess.
            confidence=GUESS
            if door and "azimuth" not in values and not with_cover
            else LIKELY,
            label=f"{area.name} · {name or entity_name(hass, first)}",
        )

    def _device(
        self, hass: HomeAssistant, area: ar.AreaEntry, entity_id: str
    ) -> Candidate | None:
        """Return a fan, humidifier or thermostat as a guess."""
        domain = entity_id.split(".", 1)[0]
        source = f"{SOURCE_ENTITY}{entity_id}"
        values: dict[str, FieldValue] = {"area_ids": FieldValue([area.id], source)}
        values["name"] = FieldValue(entity_name(hass, entity_id), source, GUESS)
        if domain == "fan":
            values["fan_entity"] = FieldValue(entity_id, source)
            type_key = "ventilation"
        elif domain == "humidifier":
            values["entity"] = FieldValue(entity_id, source)
            if device := HUMIDIFIER_DEVICE.get(device_class_of(hass, entity_id) or ""):
                values["device"] = FieldValue(device, source)
            type_key = "air_treatment"
        elif domain == "climate":
            values["climate_entity"] = FieldValue(entity_id, source)
            type_key = "climate"
        else:
            return None
        return Candidate(
            source_key=source,
            type=type_key,
            origin=ENTITIES,
            values=values,
            confidence=GUESS,
            label=f"{area.name} · {entity_name(hass, entity_id)}",
        )

    def subscribe(
        self, hass: HomeAssistant, on_change: Callable[[], None]
    ) -> CALLBACK_TYPE:
        """Call on_change when entities, devices or areas change."""

        @callback
        def _changed(_event: Event) -> None:
            on_change()

        removers = [
            hass.bus.async_listen(event, _changed)
            for event in (
                er.EVENT_ENTITY_REGISTRY_UPDATED,
                dr.EVENT_DEVICE_REGISTRY_UPDATED,
                ar.EVENT_AREA_REGISTRY_UPDATED,
                # customize is read again on a reload of the core configuration
                EVENT_CORE_CONFIG_UPDATE,
            )
        ]

        @callback
        def _remove() -> None:
            for remove in removers:
                remove()

        return _remove
