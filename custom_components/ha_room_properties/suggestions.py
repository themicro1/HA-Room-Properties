"""What the sources propose, as the panel shows it, and the answers to it.

The panel shows every suggestion of the last scan (hub.plan) and sends one
answer at a time:
- a new element: take it (into an area if its area is unsure), take it as the
  same element as another one (merge), or ignore it;
- a different value of a stored element: take it or keep the own value.
"Take all" takes every clear suggestion and leaves the unclear ones.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from . import merge
from .const import ATTR_AREA_IDS
from .labels import TYPE_LABELS, language
from .model import Element, utcnow, with_values
from .sources import external
from .sources.base import GUESS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .hub import RoomProperties

# Names of the sources by the start of their keys
SOURCE_NAMES = {"ha_hmip_thermostate": "HA HMIP Thermostate", "entity": "Home Assistant", "import": "Import"}

ACCEPT = "accept"
MERGE = "merge"
IGNORE = "ignore"
ACTIONS = (ACCEPT, MERGE, IGNORE)


class SuggestionError(Exception):
    """An answer that does not fit the suggestions (any more)."""


def draft_hub(hass: HomeAssistant, options: dict[str, Any]) -> RoomProperties:
    """Return a hub without a config entry, for counting before setup."""
    from .hub import RoomProperties

    entry = SimpleNamespace(options=options, subentries={}, entry_id="", data={})
    return RoomProperties(hass, entry)  # type: ignore[arg-type]


def family(source_key: str) -> str:
    """Return the source a key comes from, e.g. "entity"."""
    return source_key.split(":", 1)[0]


def origins(element: Element, hub: RoomProperties | None = None) -> list[str]:
    """Return the names of the sources of an element."""
    names = {**external.names(hub.hass), **SOURCE_NAMES} if hub is not None else SOURCE_NAMES
    return sorted({names.get(family(k), family(k)) for k in element.sources})


def details(hub: RoomProperties, element: Element) -> list[str]:
    """Return what tells an element apart: direction and entities."""
    parts: list[str] = []
    if (azimuth := element.attributes.get("azimuth")) is not None:
        tilt = element.attributes.get("tilt")
        parts.append(f"{azimuth:g}°" + (f"/{tilt:g}°" if tilt is not None else ""))
    ptype = hub.all_types.get(element.type)
    for spec in ptype.identity_fields if ptype else ():
        value = element.attributes.get(spec.key)
        parts.extend(value if isinstance(value, (list, tuple)) else [value] if value else [])
    return parts


class Suggestions:
    """The open suggestions of the last scan."""

    def __init__(self, hub: RoomProperties) -> None:
        """Initialize."""
        self.hub = hub
        self.plan = hub.plan or merge.Plan()
        questions = hub.open_questions()
        self.new = [p for p in questions if p.kind == merge.NEW]
        self.conflicts = [p for p in questions if p.kind == merge.CONFLICT and p.element_id in hub.elements]
        drafts = {p.element_id for p in self.new}
        # Draft -> the element (stored or draft) it may be
        self.same: dict[str, str] = {
            p.element_id: p.other_id or ""
            for p in questions
            if p.kind == merge.SAME and p.element_id in drafts
        }

    def element(self, element_id: str) -> Element | None:
        """Return a draft or a stored element."""
        return self.plan.drafts.get(element_id) or self.hub.elements.get(element_id)

    def title(self, element: Element) -> str:
        """Return the title of a draft or element; the source's label if unnamed."""
        title = self.hub.title(element)
        label = self.plan.labels.get(element.id)
        return label if label and element.name is None else title

    def clear(self, draft_id: str) -> bool:
        """Return if a possible duplicate is clear.

        Clear: in their area each is the only element of its kind from its
        source, e.g. the one roof window a thermostat room knows by its
        direction and the one window motor found in the area.
        """
        new, other = self.element(draft_id), self.element(self.same.get(draft_id, ""))
        if new is None or other is None:
            return False
        areas = set(new.area_ids) | set(other.area_ids)
        everything = [*self.hub.elements.values(), *self.plan.drafts.values()]

        def alone(element: Element) -> bool:
            families = {family(k) for k in element.sources}
            return not any(
                e.id != element.id
                and e.type == element.type
                and set(e.area_ids) & areas
                and families & {family(k) for k in e.sources}
                for e in everything
            )

        return alone(new) and alone(other)

    def _card(self, element: Element) -> dict[str, Any]:
        lang = language(self.hub.hass.config.language)
        return {
            "id": element.id,
            "type": element.type,
            "type_label": TYPE_LABELS[lang].get(element.type) or element.type,
            "title": self.title(element),
            "area_ids": list(element.area_ids),
            "origins": origins(element, self.hub),
            "details": details(self.hub, element),
            "stored": element.id in self.hub.elements,
        }

    def view(self) -> dict[str, Any]:
        """Return the suggestions as the panel shows them."""
        found: list[dict[str, Any]] = []
        for proposal in self.new:
            draft = self.plan.drafts.get(proposal.element_id)
            if draft is None:
                continue
            item: dict[str, Any] = {
                "id": proposal.element_id,
                "kind": "new",
                "element": self._card(draft),
                "guess": self.plan.confidence.get(draft.id) == GUESS,
                "area_unsure": draft.id in self.plan.unsure_area,
                "missing": self.hub.missing(draft),
            }
            if (other := self.element(self.same.get(draft.id, ""))) is not None:
                item["same_as"] = self._card(other)
                item["clear"] = self.clear(draft.id)
            found.append(item)
        for proposal in self.conflicts:
            element = self.hub.elements[proposal.element_id]
            found.append(
                {
                    "id": proposal.key,
                    "kind": "conflict",
                    "element": self._card(element),
                    "field": proposal.field,
                    "value": proposal.value,
                    "current": element.value(proposal.field or ""),
                    "source": proposal.source,
                }
            )
        return {"suggestions": found, "ignored": self.hub.ignored}

    # Answers

    def _store_draft(self, draft_id: str, area_id: str | None = None) -> Element:
        draft = self.plan.drafts.get(draft_id)
        if draft is None:
            raise SuggestionError(draft_id)
        if area_id:
            draft = with_values(draft, {ATTR_AREA_IDS: [area_id]}, "user")
        # Blinds point to windows by their draft ids: those taken keep them.
        self.hub.async_add(draft)
        return draft

    def answer(self, suggestion_id: str, action: str, *, area_id: str | None = None) -> None:
        """Take, merge or ignore one suggestion."""
        if action not in ACTIONS:
            raise SuggestionError(action)
        conflict = next((p for p in self.conflicts if p.key == suggestion_id), None)
        if conflict is not None:
            if action == ACCEPT:
                element = self.hub.elements[conflict.element_id]
                self.hub.async_save(merge.apply(element, [conflict], utcnow()))
            elif action == IGNORE:
                element = self.hub.elements[conflict.element_id]
                self.hub.ignore_value(
                    conflict.source_key, conflict.field or "", conflict.value, title=self.title(element), type_key=element.type
                )
            else:
                raise SuggestionError(action)
            return
        if not any(p.element_id == suggestion_id for p in self.new):
            raise SuggestionError(suggestion_id)
        draft = self.plan.drafts[suggestion_id]
        if action == IGNORE:
            self.hub.ignore_sources(draft.sources, title=self.title(draft), type_key=draft.type)
        elif action == ACCEPT:
            self._store_draft(suggestion_id, area_id)
        else:
            self._merge(suggestion_id)

    def _merge(self, draft_id: str) -> None:
        target_id = self.same.get(draft_id)
        if not target_id:
            raise SuggestionError(draft_id)
        target = self.hub.elements.get(target_id)
        if target is None:
            # The other one is new too: take it first.
            target = self._store_draft(target_id)
        merged = merge.merge_into(target, self.plan.drafts[draft_id], utcnow())
        self.hub.async_save(merged)

    def accept_all(self) -> int:
        """Take every clear suggestion: new elements, clear duplicates merged.

        Left for the user: guesses, unsure areas, unclear duplicates and
        different values.
        """
        done = 0
        merged: set[str] = set()
        for proposal in self.new:
            draft_id = proposal.element_id
            if draft_id in merged or self.plan.confidence.get(draft_id) == GUESS:
                continue
            if draft_id in self.same:
                if not self.clear(draft_id):
                    continue
                self._merge(draft_id)
                merged.update((draft_id, self.same[draft_id]))
            elif draft_id in self.plan.unsure_area:
                continue
            elif draft_id not in self.hub.elements:
                self._store_draft(draft_id)
            done += 1
        return done
