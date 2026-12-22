"""The elements at runtime: index, queries, changes and the background scan."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import timedelta
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from . import merge, repairs
from .const import (
    CONF_AUTO_ADD,
    CONF_IGNORED,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    SCOPE_CENTRAL,
    SCOPE_GROUP,
    SCOPE_ROOM,
    SIGNAL_SUGGESTIONS,
    SIGNAL_UPDATED,
    SOURCE_USER,
    STORAGE_VERSION,
)
from .labels import HOUSE, TYPE_LABELS, UNASSIGNED, language
from .model import Element, utcnow, with_values
from .property_types import PropertyType, all_types, enabled_types, missing_fields
from .sources import READERS, read_all
from .sources import external
from .sources.base import GUESS

_LOGGER = logging.getLogger(__name__)
SCAN_COOLDOWN = timedelta(seconds=10).total_seconds()
SAVE_DELAY = 1
# Elements the setup found, handed over to the first start
DATA_IMPORT = "import"

type RoomPropertiesConfigEntry = ConfigEntry[RoomProperties]


@dataclass(frozen=True, slots=True)
class Update:
    """Sent with SIGNAL_UPDATED: what changed."""

    types: frozenset[str]
    area_ids: frozenset[str]


class RoomProperties:
    """All elements of the house."""

    def __init__(self, hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
        """Initialize."""
        self.hass = hass
        self.entry = entry
        self.elements: dict[str, Element] = {}
        self.ignored: list[dict[str, Any]] = []
        self.plan: merge.Plan | None = None
        # Ids of the drafts per source key, stable from one scan to the next
        self._draft_ids: dict[str, str] = {}
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}", private=True, atomic_writes=True
        )
        self._options: Mapping[str, Any] = dict(entry.options)
        self._unsubscribe: list[CALLBACK_TYPE] = []
        # Subscriptions to sources other integrations registered
        self._external: dict[str, CALLBACK_TYPE] = {}
        self._scan = Debouncer(
            hass,
            _LOGGER,
            cooldown=SCAN_COOLDOWN,
            immediate=False,
            function=self.async_scan,
        )

    # Types

    @property
    def types(self) -> dict[str, PropertyType]:
        """Return the types switched on."""
        return enabled_types(self.entry.options)

    @property
    def all_types(self) -> dict[str, PropertyType]:
        """Return every type, also those switched off."""
        return all_types(self.entry.options)

    # Start and stop

    async def async_start(self) -> None:
        """Index the elements and watch the sources."""
        await self.async_load()
        for reader in READERS:
            self._unsubscribe.append(reader.subscribe(self.hass, self._scan.async_schedule_call))
        self._sync_external()
        self._unsubscribe.append(
            external.on_registrations_changed(self.hass, self._on_registrations_changed)
        )
        self._unsubscribe.append(
            self.hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._on_area)
        )
        self._unsubscribe.append(
            self.hass.bus.async_listen(fr.EVENT_FLOOR_REGISTRY_UPDATED, self._on_area)
        )
        self._unsubscribe.append(async_at_started(self.hass, self._on_started))
        repairs.async_update_issues(self.hass, self)

    @callback
    def _on_started(self, _hass: HomeAssistant) -> None:
        self._scan.async_schedule_call()

    @callback
    def async_stop(self) -> None:
        """Stop watching."""
        self._scan.async_cancel()
        for remove in self._unsubscribe:
            remove()
        self._unsubscribe.clear()
        for remove in self._external.values():
            remove()
        self._external.clear()

    @callback
    def _sync_external(self) -> None:
        """Subscribe to registered sources, drop those that are gone."""
        current = {reader.key: reader for reader in external.readers(self.hass)}
        for key in list(self._external):
            if key not in current:
                self._external.pop(key)()
        for key, reader in current.items():
            if key not in self._external:
                self._external[key] = reader.subscribe(self.hass, self._scan.async_schedule_call)

    @callback
    def _on_registrations_changed(self) -> None:
        """A source was registered or removed: read again."""
        self._sync_external()
        self._scan.async_schedule_call()

    @callback
    def _on_area(self, _event: Event) -> None:
        """Areas were renamed or removed: titles and repairs follow."""
        self._changed(set(self.types), self.area_ids_in_use())

    # Index and storage

    async def async_load(self) -> None:
        """Read the stored elements; take over subentries and the setup's import."""
        stored = await self._store.async_load() or {}
        self.ignored = [dict(i) for i in stored.get("ignored", [])]
        self.elements = self._elements_of(stored.get("elements", []))
        taken = self._take_over()
        if taken or stored.get("elements") is None:
            # Written before the old entries go, so nothing is lost on a crash
            await self._store.async_save(self._data())
        if taken:
            self._remove_old()

    def _elements_of(self, items: Iterable[Mapping[str, Any]]) -> dict[str, Element]:
        """Return the elements of stored data, newer type versions applied."""
        found: dict[str, Element] = {}
        types = self.all_types
        for data in items:
            try:
                element = Element.from_data(data)
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Skipped a damaged element: %s", data)
                continue
            ptype = types.get(element.type)
            if ptype is not None and ptype.migrate and element.type_version < ptype.version:
                attributes = ptype.migrate(element.type_version, dict(element.attributes))
                element = replace(
                    element,
                    attributes=MappingProxyType(attributes),
                    type_version=ptype.version,
                )
            found[element.id] = element
        return found

    def _take_over(self) -> bool:
        """Move elements of version 0.1 subentries and of the setup into the store."""
        entry = self.entry
        items = [dict(sub.data) for sub in entry.subentries.values()]
        items.extend(entry.data.get(DATA_IMPORT, []))
        if not items and CONF_IGNORED not in entry.options:
            return False
        for element_id, element in self._elements_of(items).items():
            self.elements.setdefault(element_id, element)
        keys = {i["key"] for i in self.ignored if not i.get("field")}
        self.ignored.extend(
            dict(i) for i in entry.options.get(CONF_IGNORED, []) if i.get("field") or i["key"] not in keys
        )
        return True

    def _remove_old(self) -> None:
        """Remove the taken-over subentries, import and ignore list from the entry."""
        entry = self.entry
        for sub_id in list(entry.subentries):
            self.hass.config_entries.async_remove_subentry(entry, sub_id)
        options = {k: v for k, v in entry.options.items() if k != CONF_IGNORED}
        data = {k: v for k, v in entry.data.items() if k != DATA_IMPORT}
        self._options = options
        self.hass.config_entries.async_update_entry(
            entry, data=data, options=options, minor_version=max(entry.minor_version, ENTRY_MINOR_VERSION)
        )

    def _data(self) -> dict[str, Any]:
        return {
            "elements": [e.to_data() for e in self.elements.values()],
            "ignored": self.ignored,
        }

    def _save(self) -> None:
        self._store.async_delay_save(self._data, SAVE_DELAY)

    async def async_flush(self) -> None:
        """Write pending changes now."""
        await self._store.async_save(self._data())

    @callback
    def async_entry_updated(self) -> None:
        """React to a change of the options."""
        if dict(self.entry.options) == dict(self._options):
            return
        self._options = dict(self.entry.options)
        # Other types or other names of attributes: everything may differ.
        self._changed(set(self.all_types), self.area_ids_in_use())
        self._scan.async_schedule_call()

    @callback
    def _changed(self, types: set[str], areas: set[str]) -> None:
        """Tell sensors, consumers and repairs."""
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, Update(frozenset(types), frozenset(areas)))
        repairs.async_update_issues(self.hass, self)

    def set_options(self, values: Mapping[str, Any]) -> None:
        """Change some options, keeping the others."""
        options = {**self.entry.options, **values}
        self._options = options
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    # Queries

    def all_area_ids(self) -> list[str]:
        """Return every area of Home Assistant."""
        return [a.id for a in ar.async_get(self.hass).async_list_areas()]

    def area_ids_in_use(self) -> set[str]:
        """Return the areas with at least one element."""
        return {a for e in self.elements.values() for a in self.areas_of(e)}

    def areas_of(self, element: Element) -> set[str]:
        """Return the areas an element serves, floors resolved."""
        if element.scope == SCOPE_CENTRAL:
            return set(self.all_area_ids())
        areas = set(element.area_ids)
        if element.scope == SCOPE_GROUP and element.floor_ids:
            registry = ar.async_get(self.hass)
            for floor_id in element.floor_ids:
                areas.update(a.id for a in ar.async_entries_for_floor(registry, floor_id))
        return areas

    def query(
        self,
        type_key: str | None = None,
        area_id: str | None = None,
        *,
        include_shared: bool = True,
    ) -> list[Element]:
        """Return the elements of a type switched on, optionally of one area.

        include_shared: also elements of a group or the house serving the area.
        """
        types = self.types
        found: list[Element] = []
        for element in self.elements.values():
            if element.type not in types or (type_key and element.type != type_key):
                continue
            if area_id is not None:
                if element.scope != SCOPE_ROOM and not include_shared:
                    continue
                if area_id not in self.areas_of(element):
                    continue
            found.append(element)
        return sorted(found, key=lambda e: (self.title(e).casefold(), e.id))

    def get(self, element_id: str) -> Element | None:
        """Return an element by its id."""
        return self.elements.get(element_id)

    def missing(self, element: Element) -> list[str]:
        """Return what an element still needs: fields, and "area_ids"."""
        ptype = self.all_types.get(element.type)
        if ptype is None:
            return []
        found = missing_fields(ptype, element.scope, element.attributes)
        known = set(self.all_area_ids())
        valid = [a for a in element.area_ids if a in known]
        if element.scope == SCOPE_ROOM and not valid:
            found.insert(0, "area_ids")
        elif element.scope == SCOPE_GROUP and not element.floor_ids and len(valid) < ptype.min_areas:
            found.insert(0, "area_ids")
        if (
            element.type == "climate"
            and element.scope == SCOPE_ROOM
            and not element.attributes.get("climate_entity")
            and valid
            and len(
                [
                    e
                    for e in self.elements.values()
                    if e.type == "climate" and e.scope == SCOPE_ROOM and valid[0] in e.area_ids
                ]
            )
            > 1
        ):
            # Several in one room: each needs its own thermostat.
            found.append("climate_entity")
        return found

    def title(self, element: Element) -> str:
        """Return "Area · Name" as shown in lists."""
        lang = language(self.hass.config.language)
        ptype = self.all_types.get(element.type)
        if element.name:
            name = element.name
        elif ptype is not None and not ptype.builtin:
            name = ptype.name or element.type
        else:
            name = TYPE_LABELS[lang].get(element.type, element.type)
        if element.scope == SCOPE_CENTRAL:
            place = HOUSE[lang]
        else:
            areas = ar.async_get(self.hass)
            floors = fr.async_get(self.hass)
            names = [
                area.name for a in element.area_ids if (area := areas.async_get_area(a))
            ] + [
                floor.name for f in element.floor_ids if (floor := floors.async_get_floor(f))
            ]
            place = " + ".join(names) if names else UNASSIGNED[lang]
        return f"{place} · {name}"

    # Changes

    @callback
    def async_save(self, element: Element, *, notify: bool = True) -> None:
        """Store a new or changed element."""
        old = self.elements.get(element.id)
        if old is not None and old.to_data() == element.to_data():
            return
        self.elements[element.id] = element
        self._save()
        if notify:
            areas = self.areas_of(element) | (self.areas_of(old) if old else set())
            self._changed({element.type}, areas)

    @callback
    def async_add(self, element: Element) -> None:
        """Store a new element."""
        self.async_save(element)

    @callback
    def async_remove(self, element_id: str) -> None:
        """Delete an element; its sources do not bring it back."""
        element = self.elements.pop(element_id, None)
        if element is None:
            return
        # Blinds in front of it and elements that belong to it let go.
        for other in list(self.elements.values()):
            windows = other.attributes.get("window_ids")
            if isinstance(windows, (list, tuple)) and element_id in windows:
                rest = [w for w in windows if w != element_id]
                self.async_save(with_values(other, {"window_ids": rest or None}, SOURCE_USER), notify=False)
            if other.parent_id == element_id:
                self.async_save(with_values(other, {"parent_id": None}, SOURCE_USER), notify=False)
        self.ignore_sources(element.sources, title=self.title(element), type_key=element.type)
        self._save()
        self._changed({element.type}, self.areas_of(element))

    @callback
    def ignore_sources(self, keys: Iterable[str], *, title: str | None = None, type_key: str | None = None) -> None:
        """Put source keys on the ignore list."""
        now = utcnow()
        known = {i["key"] for i in self.ignored if not i.get("field")}
        for key in keys:
            if key not in known:
                self.ignored.append(merge.ignore_entry(key, now, title=title, type_key=type_key))
                known.add(key)
        self._save()

    @callback
    def ignore_value(
        self, key: str, field_key: str, value: Any, *, title: str | None = None, type_key: str | None = None
    ) -> None:
        """Put one value of a source on the ignore list."""
        self.ignored.append(merge.ignore_entry(key, utcnow(), field_key, value, title=title, type_key=type_key))
        self._save()

    @callback
    def unignore(self, index: int) -> None:
        """Take an entry off the ignore list."""
        if 0 <= index < len(self.ignored):
            self.ignored.pop(index)
            self._save()
            self._scan.async_schedule_call()

    # Sources

    def make_plan(self, *, draft_ids: Mapping[str, str] | None = None) -> merge.Plan:
        """Return what the sources propose now."""
        return merge.plan(
            self.types,
            self.elements.values(),
            read_all(self.hass, self.entry.options),
            self.ignored,
            utcnow(),
            draft_ids=self._draft_ids if draft_ids is None else draft_ids,
        )

    async def async_scan(self) -> None:
        """Read the sources: apply what needs no question, keep the rest."""
        found = self.make_plan()
        if self.entry.options.get(CONF_AUTO_ADD, True) and (clear := merge.clear_new(found)):
            for draft in clear:
                self.async_add(draft)
            found = self.make_plan()
        self._draft_ids = {
            key: draft.id for draft in found.drafts.values() for key in draft.sources
        }
        now = utcnow()
        by_element: dict[str, list[merge.Proposal]] = {}
        for proposal in found.automatic:
            by_element.setdefault(proposal.element_id, []).append(proposal)
        for element_id, proposals in by_element.items():
            element = self.elements.get(element_id)
            if element is not None:
                changed = merge.apply(element, proposals, now)
                if changed != element:
                    self.async_save(changed)
        self.plan = found
        repairs.async_update_issues(self.hass, self)
        async_dispatcher_send(self.hass, SIGNAL_SUGGESTIONS)

    @callback
    def async_rescan(self) -> None:
        """Read the sources soon."""
        self._scan.async_schedule_call()

    def open_questions(self) -> list[merge.Proposal]:
        """Return the suggestions waiting for the user, guesses left out."""
        if self.plan is None:
            return []
        return [
            p
            for p in self.plan.questions
            if self.plan.confidence.get(p.element_id) != GUESS
        ]
