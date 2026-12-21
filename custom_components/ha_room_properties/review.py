"""Going through the suggestions of the sources with the user.

Used when setting up, in "Read again" of the options and by the repair for
new suggestions. Steps:
1. review_same: which possible duplicates are the same, all on one page,
2. review_choose: which new elements and changed values to take or ignore,
3. review_complete: only the missing values of each element taken.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.data_entry_flow import FlowHandler, FlowResult
from homeassistant.helpers import selector as sel

from . import merge
from .const import ATTR_NAME
from .forms import element_schema, form_values, parse
from .hub import RoomProperties
from .labels import TYPE_LABELS, async_load_field_labels, field_labels, language
from .model import Element, user_values, utcnow
from .sources.base import GUESS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

ACCEPT = "accept"
IGNORE = "ignore"
SAME_ANSWER = "same"
# Names of the sources by the start of their keys
SOURCE_NAMES = {"ha_hmip_thermostate": "HA HMIP Thermostate", "entity": "Home Assistant"}


def draft_hub(hass: HomeAssistant, options: dict[str, Any]) -> RoomProperties:
    """Return a hub without a config entry, for planning before setup."""
    entry = SimpleNamespace(options=options, subentries={}, entry_id="")
    return RoomProperties(hass, entry)  # type: ignore[arg-type]


@dataclass
class Review:
    """State of a review of suggestions."""

    hub: RoomProperties
    plan: merge.Plan
    same: list[merge.Proposal] = field(default_factory=list)
    # Draft -> the element it is the same as
    merged: dict[str, str] = field(default_factory=dict)
    accepted: list[str] = field(default_factory=list)
    conflicts: list[merge.Proposal] = field(default_factory=list)
    ignored: list[dict[str, Any]] = field(default_factory=list)
    to_complete: list[str] = field(default_factory=list)
    # Changed stored elements
    changed: dict[str, Element] = field(default_factory=dict)

    @classmethod
    def start(cls, hub: RoomProperties, plan: merge.Plan) -> Review:
        """Return a review of a plan."""
        same = [p for p in plan.questions if p.kind == merge.SAME]
        return cls(hub, plan, same=same)

    def title(self, element_id: str) -> str:
        """Return the title of a draft or a stored element."""
        element = self.plan.drafts.get(element_id) or self.hub.elements.get(element_id)
        if element is None:
            return element_id
        lang = language(self.hub.hass.config.language)
        kind = TYPE_LABELS[lang].get(element.type) or element.type
        title = self.hub.title(element)
        label = self.plan.labels.get(element_id)
        if label and element.name is None:
            title = label
        return f"{title} ({kind})"

    def details(self, element_id: str) -> str:
        """Return where an element comes from and what tells it apart."""
        element = self.element(element_id)
        if element is None:
            return "-"
        families = {k.split(":", 1)[0] for k in element.sources}
        origin = ", ".join(sorted(SOURCE_NAMES.get(f, f) for f in families)) or "-"
        parts: list[str] = []
        if (azimuth := element.attributes.get("azimuth")) is not None:
            tilt = element.attributes.get("tilt")
            parts.append(f"{azimuth:g}°" + (f"/{tilt:g}°" if tilt is not None else ""))
        ptype = self.hub.all_types.get(element.type)
        for spec in ptype.identity_fields if ptype else ():
            value = element.attributes.get(spec.key)
            parts.extend(value if isinstance(value, (list, tuple)) else [value] if value else [])
        return f"{origin}: {', '.join(parts)}" if parts else origin

    def element(self, element_id: str) -> Element | None:
        """Return a draft or a stored element, as changed so far."""
        return (
            self.changed.get(element_id)
            or self.plan.drafts.get(element_id)
            or self.hub.elements.get(element_id)
        )

    def options(self) -> list[sel.SelectOptionDict]:
        """Return what can be taken or ignored."""
        found: list[sel.SelectOptionDict] = []
        for proposal in self.plan.questions:
            if proposal.kind == merge.NEW and proposal.element_id not in self.merged:
                text = self.title(proposal.element_id)
                if self.plan.confidence.get(proposal.element_id) == GUESS:
                    text = f"? {text}"
                found.append(sel.SelectOptionDict(value=proposal.key, label=f"+ {text}"))
            elif proposal.kind == merge.CONFLICT and proposal.element_id in self.hub.elements:
                found.append(
                    sel.SelectOptionDict(
                        value=proposal.key,
                        label=(
                            f"≠ {self.title(proposal.element_id)}: {proposal.field} = "
                            f"{proposal.value} ({proposal.source})"
                        ),
                    )
                )
        return found

    def defaults(self) -> list[str]:
        """Return what is taken unless the user says otherwise."""
        return [
            p.key
            for p in self.plan.questions
            if p.kind == merge.NEW
            and p.element_id not in self.merged
            and self.plan.confidence.get(p.element_id) != GUESS
        ]

    def clear_pairs(self) -> list[str]:
        """Return the possible duplicates that are taken unless the user says no.

        Clear: in their area each is the only element of its kind from its
        source, e.g. the one roof window a thermostat room knows by its
        direction and the one window motor found in the area.
        """
        elements = [*self.hub.elements.values(), *self.plan.drafts.values()]

        def alone(element: Element | None, area_ids: set[str]) -> bool:
            if element is None:
                return False
            families = {k.split(":", 1)[0] for k in element.sources}
            rivals = [
                e
                for e in elements
                if e.id != element.id
                and e.type == element.type
                and set(e.area_ids) & area_ids
                and families & {k.split(":", 1)[0] for k in e.sources}
            ]
            return not rivals

        found = []
        for proposal in self.same:
            new, other = self.element(proposal.element_id), self.element(proposal.other_id or "")
            if new is None or other is None:
                continue
            areas = set(new.area_ids) | set(other.area_ids)
            if alone(new, areas) and alone(other, areas):
                found.append(proposal.key)
        return found

    def answer_same(self, proposal: merge.Proposal, same: bool) -> None:
        """Note the answer to "the same element?"."""
        if not same:
            return
        target = proposal.other_id or ""
        # A chain of drafts ends at the first one.
        while target in self.merged:
            target = self.merged[target]
        self.merged[proposal.element_id] = target

    def choose(self, accept: list[str], ignore: list[str]) -> None:
        """Note what is taken and what is ignored."""
        now = utcnow()
        by_key = {p.key: p for p in self.plan.questions}
        for key in accept:
            if (proposal := by_key.get(key)) is None:
                continue
            if proposal.kind == merge.NEW:
                self.accepted.append(proposal.element_id)
            elif proposal.kind == merge.CONFLICT:
                self.conflicts.append(proposal)
        for key in ignore:
            if key in accept or (proposal := by_key.get(key)) is None:
                continue
            if proposal.kind == merge.NEW:
                draft = self.plan.drafts[proposal.element_id]
                self.ignored.extend(merge.ignore_entry(k, now) for k in draft.sources)
            elif proposal.kind == merge.CONFLICT:
                self.ignored.append(
                    merge.ignore_entry(proposal.source_key, now, proposal.field, proposal.value)
                )
        # Drafts taken as the same as another: their values go there.
        for draft_id, target_id in self.merged.items():
            draft = self.plan.drafts[draft_id]
            target = self.element(target_id)
            if target is None:
                continue
            merged = merge.merge_into(target, draft, now)
            if target_id in self.plan.drafts:
                self.plan.drafts[target_id] = merged
            else:
                self.changed[target_id] = merged
        for proposal in self.conflicts:
            if (element := self.element(proposal.element_id)) is not None:
                self.changed[proposal.element_id] = merge.apply(element, [proposal], now)
        self.to_complete = [
            draft_id
            for draft_id in self.accepted
            if self.asked(draft_id)
        ]

    def asked(self, draft_id: str) -> list[str]:
        """Return what to ask of a draft: missing values, an unsure area."""
        draft = self.plan.drafts[draft_id]
        found = self.hub_missing(draft)
        if draft_id in self.plan.unsure_area and "area_ids" not in found:
            found.insert(0, "area_ids")
        return found

    def hub_missing(self, element: Element) -> list[str]:
        """Return what an element still needs, drafts counted."""
        saved = self.hub.elements
        self.hub.elements = {**saved, **{k: self.plan.drafts[k] for k in self.accepted}}
        try:
            return self.hub.missing(element)
        finally:
            self.hub.elements = saved

    def new_elements(self) -> list[Element]:
        """Return the drafts taken."""
        return [self.plan.drafts[k] for k in self.accepted]


class ReviewSteps(FlowHandler):
    """Steps of a review, for config, options and repair flows."""

    _review: Review | None = None

    async def async_review_done(self, review: Review) -> FlowResult:
        """Finish the flow with the result of the review."""
        raise NotImplementedError

    async def async_step_review_same(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask on one page which possible duplicates are the same."""
        review = self._review
        assert review is not None
        if user_input is not None:
            chosen = set(user_input.get(SAME_ANSWER) or [])
            for proposal in review.same:
                review.answer_same(proposal, proposal.key in chosen)
            review.same = []
        if not review.same:
            return await self.async_step_review_choose()
        options = [
            sel.SelectOptionDict(
                value=p.key,
                label=(
                    f"{review.title(p.element_id)} [{review.details(p.element_id)}] = "
                    f"{review.title(p.other_id or '')} [{review.details(p.other_id or '')}]"
                ),
            )
            for p in review.same
        ]
        return self.async_show_form(
            step_id="review_same",
            data_schema=vol.Schema(
                {
                    vol.Optional(SAME_ANSWER, default=review.clear_pairs()): sel.SelectSelector(
                        sel.SelectSelectorConfig(
                            options=options, multiple=True, mode=sel.SelectSelectorMode.LIST
                        )
                    )
                }
            ),
            description_placeholders={"count": str(len(options))},
        )

    async def async_step_review_choose(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose what to take and what to ignore."""
        review = self._review
        assert review is not None
        options = review.options()
        if user_input is not None or not options:
            review.choose(
                list((user_input or {}).get(ACCEPT, [])),
                list((user_input or {}).get(IGNORE, [])),
            )
            return await self.async_step_review_complete()
        choice = sel.SelectSelector(
            sel.SelectSelectorConfig(options=options, multiple=True, mode=sel.SelectSelectorMode.LIST)
        )
        return self.async_show_form(
            step_id="review_choose",
            data_schema=vol.Schema(
                {
                    vol.Optional(ACCEPT, default=review.defaults()): choice,
                    vol.Optional(IGNORE, default=[]): choice,
                }
            ),
            description_placeholders={"count": str(len(options))},
        )

    async def async_step_review_complete(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask only what is missing, one element after the other."""
        review = self._review
        assert review is not None
        if user_input is not None and review.to_complete:
            draft_id = review.to_complete.pop(0)
            draft = review.plan.drafts[draft_id]
            ptype = review.hub.all_types[draft.type]
            values = parse(ptype, draft.scope, user_input, user_input.keys())
            values = {k: v for k, v in values.items() if v not in (None, [])}
            review.plan.drafts[draft_id] = user_values(draft, values)
        if not review.to_complete:
            return await self.async_review_done(review)
        draft = review.plan.drafts[review.to_complete[0]]
        ptype = review.hub.all_types[draft.type]
        missing = review.asked(draft.id)
        await async_load_field_labels(self.hass)
        schema = element_schema(
            review.hub,
            ptype,
            draft.scope,
            draft.attributes,
            only=[*missing, ATTR_NAME],
            strict=False,
            element_id=draft.id,
        )
        return self.async_show_form(
            step_id="review_complete",
            data_schema=self.add_suggested_values_to_schema(schema, form_values(ptype, draft)),
            description_placeholders={
                "element": review.title(draft.id),
                "left": str(len(review.to_complete) - 1),
                "missing": field_labels(self.hass, missing),
            },
        )

