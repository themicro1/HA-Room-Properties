"""The elements at runtime: index, queries, changes and the background scan."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import timedelta
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry, ConfigSubentryData
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.start import async_at_started

from . import merge, repairs
from .const import (
    CONF_IGNORED,
    SCOPE_CENTRAL,
    SCOPE_GROUP,
    SCOPE_ROOM,
    SIGNAL_UPDATED,
    SUBENTRY_CUSTOM,
)
from .labels import HOUSE, TYPE_LABELS, UNASSIGNED, async_load_field_labels, language
from .model import Element, utcnow
from .property_types import PropertyType, all_types, enabled_types, missing_fields
from .sources import READERS, read_all
from .sources import external
from .sources.base import GUESS

_LOGGER = logging.getLogger(__name__)
SCAN_COOLDOWN = timedelta(seconds=10).total_seconds()

type RoomPropertiesConfigEntry = ConfigEntry[RoomProperties]


@dataclass(frozen=True, slots=True)
class Update:
    """Sent with SIGNAL_UPDATED: what changed."""

    types: frozenset[str]
    area_ids: frozenset[str]


def subentry_type_of(ptype: PropertyType) -> str:
    """Return the subentry type an element of the type is stored as."""
    return ptype.key if ptype.builtin else SUBENTRY_CUSTOM


class RoomProperties:
    """All elements of the house."""

    def __init__(self, hass: HomeAssistant, entry: RoomPropertiesConfigEntry) -> None:
        """Initialize."""
        self.hass = hass
        self.entry = entry
        self.elements: dict[str, Element] = {}
        self.plan: merge.Plan | None = None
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
        # Repairs name missing fields by their labels.
        await async_load_field_labels(self.hass)
        self.load()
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
        self.async_update_titles()
        repairs.async_update_issues(self.hass, self)
        async_dispatcher_send(
            self.hass,
            SIGNAL_UPDATED,
            Update(frozenset(self.types), frozenset(self.area_ids_in_use())),
        )

    # Index

    def load(self) -> None:
        """Index the elements of the subentries, migrating old ones."""
        found: dict[str, Element] = {}
        types = self.all_types
        for sub in self.entry.subentries.values():
            try:
                element = Element.from_data(sub.data, sub.subentry_id)
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Skipped a damaged subentry: %s", sub.title)
                continue
            ptype = types.get(element.type)
            if ptype is not None and ptype.migrate and element.type_version < ptype.version:
                attributes = ptype.migrate(element.type_version, dict(element.attributes))
                element = replace(
                    element,
                    attributes=MappingProxyType(attributes),
                    type_version=ptype.version,
                )
                self._write(sub, element)
            found[element.id] = element
        self.elements = found

    @callback
    def async_entry_updated(self) -> None:
        """React to a change of the subentries or the options."""
        old = self.elements
        self.load()
        new = self.elements
        removed = [old[k] for k in old.keys() - new.keys()]
        if removed:
            self._ignore_removed(removed)
        changed_types: set[str] = set()
        changed_areas: set[str] = set()
        for key in old.keys() | new.keys():
            before, after = old.get(key), new.get(key)
            if before is not None and after is not None and before.to_data() == after.to_data():
                continue
            for element in (before, after):
                if element is not None:
                    changed_types.add(element.type)
                    changed_areas.update(self.areas_of(element))
        options_changed = dict(self.entry.options) != dict(self._options)
        self._options = dict(self.entry.options)
        if options_changed:
            # Other types or other names of attributes: everything may differ.
            changed_types.update(self.all_types)
            changed_areas.update(self.area_ids_in_use())
            self._scan.async_schedule_call()
        if changed_types:
            self.async_update_titles()
            async_dispatcher_send(
                self.hass,
                SIGNAL_UPDATED,
                Update(frozenset(changed_types), frozenset(changed_areas)),
            )
        repairs.async_update_issues(self.hass, self)

    def _ignore_removed(self, removed: Iterable[Element]) -> None:
        """Deleted elements: their sources must not bring them back."""
        now = utcnow()
        ignored = list(self.entry.options.get(CONF_IGNORED, []))
        keys = {i["key"] for i in ignored if not i.get("field")}
        for element in removed:
            for key in element.sources:
                if key not in keys:
                    ignored.append(merge.ignore_entry(key, now))
                    keys.add(key)
        if len(ignored) != len(self.entry.options.get(CONF_IGNORED, [])):
            self.set_options({CONF_IGNORED: ignored})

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
        """Return "Area · Name" as shown for the subentry."""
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

    def _write(self, sub: ConfigSubentry, element: Element) -> None:
        self.hass.config_entries.async_update_subentry(
            self.entry, sub, data=element.to_data(), title=self.title(element)
        )

    def new_subentry(self, element: Element) -> ConfigSubentry:
        """Return the subentry for a new element."""
        ptype = self.all_types[element.type]
        return ConfigSubentry(
            data=MappingProxyType(element.to_data()),
            subentry_type=subentry_type_of(ptype),
            title=self.title(element),
            unique_id=element.id,
        )

    def subentry_data(self, element: Element) -> ConfigSubentryData:
        """Return the data of a subentry for a new config entry."""
        ptype = self.all_types[element.type]
        # Plain dicts: the result of the flow goes out as JSON.
        return ConfigSubentryData(
            data=element.to_data(),
            subentry_type=subentry_type_of(ptype),
            title=self.title(element),
            unique_id=element.id,
        )

    @callback
    def async_add(self, element: Element) -> None:
        """Store a new element."""
        self.hass.config_entries.async_add_subentry(self.entry, self.new_subentry(element))

    @callback
    def async_save(self, element: Element) -> None:
        """Store a changed element."""
        old = self.elements.get(element.id)
        sub = self.entry.subentries.get(old.subentry_id) if old and old.subentry_id else None
        if sub is None:
            self.async_add(element)
        else:
            self._write(sub, element)

    @callback
    def async_update_titles(self) -> None:
        """Keep the titles in line with the names of the areas."""
        for sub in list(self.entry.subentries.values()):
            element = self.elements.get(sub.data.get("id", ""))
            if element is not None and (title := self.title(element)) != sub.title:
                self.hass.config_entries.async_update_subentry(self.entry, sub, title=title)

    # Sources

    def make_plan(self, *, draft_ids: Mapping[str, str] | None = None) -> merge.Plan:
        """Return what the sources propose now."""
        return merge.plan(
            self.types,
            self.elements.values(),
            read_all(self.hass, self.entry.options),
            self.entry.options.get(CONF_IGNORED, []),
            utcnow(),
            draft_ids=draft_ids,
        )

    async def async_scan(self) -> None:
        """Read the sources: apply what needs no question, keep the rest."""
        found = self.make_plan()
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

    def open_questions(self) -> list[merge.Proposal]:
        """Return the suggestions waiting for the user, guesses left out."""
        if self.plan is None:
            return []
        return [
            p
            for p in self.plan.questions
            if self.plan.confidence.get(p.element_id) != GUESS
        ]
