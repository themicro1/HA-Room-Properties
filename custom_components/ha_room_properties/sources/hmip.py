"""Reader for HA HMIP Thermostate: windows, blinds and heating of its rooms.

Read defensively: the data of another integration is no promised interface.
Unknown formats are skipped.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from ..const import GLAZING
from .base import CERTAIN, LIKELY, Candidate, FieldValue, SourceReader
from .helpers import (
    SHADING_KIND,
    area_name,
    area_of,
    device_class_of,
    entity_name,
    role_of,
)

_LOGGER = logging.getLogger(__name__)

HMIP_DOMAIN = "ha_hmip_thermostate"
SOURCE = f"import:{HMIP_DOMAIN}"
EMITTER = {"underfloor": "underfloor", "radiator": "radiator", "split": "split"}


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_directions(text: Any) -> list[tuple[float, float]]:
    """Read "180, 225/35": azimuth per window, optionally / tilt."""
    found: list[tuple[float, float]] = []
    if not isinstance(text, str):
        return found
    for part in text.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        azimuth, _, tilt = part.partition("/")
        a, t = _number(azimuth), _number(tilt) if tilt.strip() else 90.0
        if a is None or t is None:
            return []
        found.append((a % 360, t))
    return found


def room_windows(data: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return the windows of a room as stored, the old text form converted."""
    items = data.get("window_list")
    if isinstance(items, list):
        return [dict(i) for i in items if isinstance(i, Mapping) and _number(i.get("azimuth")) is not None]
    glazing = data.get("glazing")
    return [
        {"azimuth": a, "tilt": t, "glazing": glazing}
        for a, t in parse_directions(data.get("window_directions"))
    ]


def _members(data: Mapping[str, Any]) -> tuple[str, ...]:
    """Return the thermostats of a room besides its heating group."""
    found = [
        *(data.get("temperature_sensors") or ()),
        data.get("control_thermostat"),
        data.get("control_entity"),
    ]
    return tuple(
        str(e) for e in found if isinstance(e, str) and e.startswith("climate.") and e != data.get("climate")
    )


def room_areas(hass: HomeAssistant, data: Mapping[str, Any]) -> list[str]:
    """Return the areas of a room: newer versions have a list.

    Without a chosen area a room is in the area of its thermostat, as in
    HA HMIP Thermostate.
    """
    areas = data.get("areas")
    if isinstance(areas, list) and areas:
        return [a for a in areas if isinstance(a, str)]
    area = data.get("area")
    if not area and isinstance(climate := data.get("climate"), str):
        area = area_of(hass, climate)
    found = [area] if isinstance(area, str) and area else []
    # Open plan rooms: more areas besides the main one
    found.extend(a for a in data.get("more_areas") or [] if isinstance(a, str) and a not in found)
    return found


class HmipReader(SourceReader):
    """Reads the rooms of HA HMIP Thermostate."""

    key = HMIP_DOMAIN

    def _entries(self, hass: HomeAssistant) -> list[ConfigEntry]:
        return hass.config_entries.async_entries(HMIP_DOMAIN)

    def available(self, hass: HomeAssistant) -> bool:
        """Return if HA HMIP Thermostate is set up."""
        return bool(self._entries(hass))

    def candidates(
        self, hass: HomeAssistant, options: Mapping[str, Any]
    ) -> list[Candidate]:
        """Return windows, blinds and heating of every room."""
        found: list[Candidate] = []
        for entry in self._entries(hass):
            default_glazing = entry.options.get("glazing")
            for sub in entry.subentries.values():
                if sub.subentry_type != "room":
                    continue
                try:
                    found.extend(self._room(hass, sub.unique_id or sub.subentry_id, sub.title, sub.data, default_glazing))
                except (KeyError, TypeError, ValueError, AttributeError):
                    _LOGGER.debug("Skipped room %s of %s", sub.title, HMIP_DOMAIN, exc_info=True)
        return found

    def _room(
        self,
        hass: HomeAssistant,
        room_id: str,
        title: str,
        data: Mapping[str, Any],
        default_glazing: str | None,
    ) -> list[Candidate]:
        areas = room_areas(hass, data)
        # With several areas the window may be in any of them: asked.
        area_confidence = CERTAIN if len(areas) == 1 else LIKELY
        place = area_name(hass, areas[0]) if areas else title
        found: list[Candidate] = []
        covers: dict[str, list[str]] = {}
        unnamed: dict[tuple[float, float], int] = {}
        for item in room_windows(data):
            azimuth = float(item["azimuth"]) % 360
            tilt = _number(item.get("tilt"))
            tilt = 90.0 if tilt is None else tilt
            entities = sorted(e for e in item.get("entities") or [] if isinstance(e, str))
            if entities:
                key = f"{HMIP_DOMAIN}:{room_id}:" + "|".join(entities)
            else:
                number = unnamed.get((azimuth, tilt), 0) + 1
                unnamed[(azimuth, tilt)] = number
                key = f"{HMIP_DOMAIN}:{room_id}:{azimuth:g}/{tilt:g}#{number}"
            values: dict[str, FieldValue] = {
                "azimuth": FieldValue(azimuth, SOURCE),
                "tilt": FieldValue(tilt, SOURCE),
            }
            if areas:
                values["area_ids"] = FieldValue([areas[0]], SOURCE, area_confidence)
            glazing = item.get("glazing") or data.get("glazing") or default_glazing
            if glazing in GLAZING:
                values["glazing"] = FieldValue(glazing, SOURCE)
            if name := item.get("name"):
                values["name"] = FieldValue(str(name), SOURCE)
            if item.get("sun") is False:
                values["sun"] = FieldValue(False, SOURCE)
            roles: dict[str, list[str]] = {}
            for entity_id in entities:
                role = role_of(hass, entity_id) or (
                    "cover" if entity_id.startswith("cover.") else "contacts_open"
                    if entity_id.startswith("binary_sensor.") else None
                )
                if role == "cover":
                    covers.setdefault(entity_id, []).append(key)
                elif role:
                    roles.setdefault(role, []).append(entity_id)
            for role, ids in roles.items():
                values[role] = FieldValue(sorted(ids), SOURCE)
            found.append(
                Candidate(
                    source_key=key,
                    type="window",
                    origin=HMIP_DOMAIN,
                    values=values,
                    label=f"{place} · {name or f'{azimuth:g}°/{tilt:g}°'}",
                )
            )
        for entity_id, window_keys in covers.items():
            values = {
                "cover_entity": FieldValue(entity_id, SOURCE),
                "kind": FieldValue(
                    SHADING_KIND.get(device_class_of(hass, entity_id) or "", "roller_shutter"),
                    SOURCE,
                    LIKELY,
                ),
            }
            if areas:
                values["area_ids"] = FieldValue([areas[0]], SOURCE, area_confidence)
            found.append(
                Candidate(
                    source_key=f"{HMIP_DOMAIN}:{room_id}:cover:{entity_id}",
                    type="shading",
                    origin=HMIP_DOMAIN,
                    values=values,
                    links={"window_ids": tuple(window_keys)},
                    label=f"{place} · {entity_name(hass, entity_id)}",
                )
            )
        if climate := data.get("climate"):
            values = {
                "climate_entity": FieldValue(str(climate), SOURCE),
                "function": FieldValue("both" if data.get("cooling", True) else "heat", SOURCE, LIKELY),
            }
            if emitter := EMITTER.get(data.get("heating_type") or ""):
                values["emitter"] = FieldValue(emitter, SOURCE)
            if areas:
                values["area_ids"] = FieldValue([areas[0]], SOURCE, area_confidence)
            found.append(
                Candidate(
                    source_key=f"{HMIP_DOMAIN}:{room_id}:climate",
                    type="climate",
                    origin=HMIP_DOMAIN,
                    values=values,
                    label=place if title == place else f"{place} · {title}",
                    members=_members(data),
                )
            )
        return found

    def subscribe(
        self, hass: HomeAssistant, on_change: Callable[[], None]
    ) -> CALLBACK_TYPE:
        """Call on_change when a room of HA HMIP Thermostate changes."""

        @callback
        def _changed(change: ConfigEntryChange, entry: ConfigEntry) -> None:
            if entry.domain == HMIP_DOMAIN:
                on_change()

        return async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _changed)
