"""Merge candidates of the sources with the stored elements.

Rules:
- The same element is found for sure by its source key or a shared entity
  (contact, blind, thermostat, fan ...). Otherwise elements in the same area
  that look alike are asked about ("the same window?").
- Missing values are filled in from any source.
- A value entered by the user is never changed. A value of source X may be
  replaced by a newer value of the same source X. Everything else becomes a
  suggestion.
- Deleted elements and rejected suggestions are on the ignore list and do not
  come back.

Pure functions: no Home Assistant here, so everything can be tested alone.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from . import window_names
from .const import ATTR_AREA_IDS, ATTR_NAME, SOURCE_USER
from .model import ENVELOPE, Element, new_element, same_value, with_sources, with_values
from .property_types import ELEMENTS, ENTITIES, PropertyType, clean_value
from .sources.base import CERTAIN, CONFIDENCES, Candidate, FieldValue

# Kinds of proposals
NEW = "new"  # a new element (a draft)
FILL = "fill"  # a missing value, applied without asking
UPDATE = "update"  # a newer value of the same source, applied without asking
LINK = "link"  # a source key added to an element, applied without asking
CONFLICT = "conflict"  # a different value: asked
SAME = "same"  # maybe the same element as another: asked
AUTOMATIC = (FILL, UPDATE, LINK)


@dataclass(frozen=True, slots=True)
class Proposal:
    """One change the sources propose."""

    kind: str
    element_id: str
    source_key: str
    field: str | None = None
    value: Any = None
    source: str | None = None
    # SAME: the element it may be
    other_id: str | None = None
    label: str = ""
    confidence: str = "certain"

    @property
    def key(self) -> str:
        """Return a key that names the proposal in a form."""
        if self.kind == SAME:
            return f"{SAME}|{self.element_id}|{self.other_id}"
        if self.kind == NEW:
            return f"{NEW}|{self.element_id}"
        return f"{self.kind}|{self.element_id}|{self.field}|{self.source_key}"


@dataclass(slots=True)
class Plan:
    """What the sources propose."""

    drafts: dict[str, Element] = field(default_factory=dict)
    proposals: list[Proposal] = field(default_factory=list)
    # Origin and label of each draft, for the overview
    origins: dict[str, set[str]] = field(default_factory=dict)
    labels: dict[str, str] = field(default_factory=dict)
    confidence: dict[str, str] = field(default_factory=dict)
    # Areas of drafts only likely (a room of several areas): asked
    unsure_area: set[str] = field(default_factory=set)

    @property
    def automatic(self) -> list[Proposal]:
        """Return the proposals applied without asking."""
        return [p for p in self.proposals if p.kind in AUTOMATIC]

    @property
    def questions(self) -> list[Proposal]:
        """Return the proposals the user decides on."""
        return [p for p in self.proposals if p.kind not in AUTOMATIC]


def ignored_keys(ignored: Iterable[Mapping[str, Any]]) -> set[str]:
    """Return the source keys ignored as a whole."""
    return {i["key"] for i in ignored if not i.get("field")}


def _ignored_value(
    ignored: Iterable[Mapping[str, Any]], key: str, field_key: str, value: Any
) -> bool:
    return any(
        i.get("key") == key and i.get("field") == field_key and same_value(i.get("value"), value)
        for i in ignored
    )


def ignore_entry(
    key: str, now: str, field_key: str | None = None, value: Any = None, *, title: str | None = None, type_key: str | None = None
) -> dict[str, Any]:
    """Return an entry of the ignore list; title and type only help reading it."""
    entry: dict[str, Any] = {"key": key, "changed": now}
    if title:
        entry["title"] = title
    if type_key:
        entry["type"] = type_key
    if field_key:
        entry["field"] = field_key
        entry["value"] = value
    return entry


def _identity(ptype: PropertyType, values: Mapping[str, Any]) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for spec in ptype.identity_fields:
        value = values.get(spec.key)
        if isinstance(value, str):
            found.add((spec.key, value))
        elif isinstance(value, (list, tuple)):
            found.update((spec.key, v) for v in value)
    return found


def _identity_of_element(ptype: PropertyType, element: Element) -> set[tuple[str, str]]:
    return _identity(ptype, element.attributes)


def _identity_of_candidate(ptype: PropertyType, candidate: Candidate) -> set[tuple[str, str]]:
    return _identity(ptype, {k: v.value for k, v in candidate.values.items()})


def _entity_sets(values: Iterable[tuple[str, str]]) -> set[str]:
    return {v for _, v in values}


def _clean(ptype: PropertyType, key: str, value: Any) -> Any:
    if key in ENVELOPE:
        if key in (ATTR_AREA_IDS, "floor_ids"):
            return sorted(value) if value else None
        return value or None
    spec = ptype.field(key)
    return clean_value(spec, value) if spec else None


def _family(source_key: str) -> str:
    """Return the source a key comes from, e.g. "entity" or "ha_hmip_thermostate"."""
    return source_key.split(":", 1)[0]


def _looks_same(ptype: PropertyType, element: Element, candidate: Candidate) -> bool:
    if element.type != candidate.type:
        return False
    # A source lists two elements apart on purpose (e.g. two windows of the
    # same direction): only different sources can describe the same one.
    if _family(candidate.source_key) in {_family(k) for k in element.sources}:
        return False
    areas = candidate.value(ATTR_AREA_IDS) or []
    if not areas or not element.area_ids or not set(areas) & set(element.area_ids):
        return False
    attributes = {k: v.value for k, v in candidate.values.items()}
    if ptype.similar is not None and not ptype.similar(element.attributes, attributes):
        return False
    name_a, name_b = element.name, candidate.value(ATTR_NAME)
    if name_a and name_b and not window_names.same(name_a, name_b):
        return False
    return True


def plan(
    types: Mapping[str, PropertyType],
    elements: Iterable[Element],
    candidates: Iterable[Candidate],
    ignored: Iterable[Mapping[str, Any]] = (),
    now: str = "",
    *,
    draft_ids: Mapping[str, str] | None = None,
) -> Plan:
    """Return what the candidates propose for the elements.

    draft_ids: id for the draft of a source key, to keep ids stable between
    two plans (e.g. while a flow asks).
    """
    ignored = list(ignored)
    skipped = ignored_keys(ignored)
    result = Plan()
    known: dict[str, Element] = {e.id: e for e in elements}
    by_source: dict[str, str] = {k: e.id for e in known.values() for k in e.sources}
    type_order = list(types)
    ordered = sorted(
        (c for c in candidates if c.type in types and c.source_key not in skipped),
        # Windows before blinds, so the blinds find them.
        key=lambda c: type_order.index(c.type),
    )
    for candidate in ordered:
        ptype = types[candidate.type]
        links = {
            key: sorted({by_source[k] for k in keys if k in by_source})
            for key, keys in candidate.links.items()
        }
        values: dict[str, FieldValue] = {}
        for key, found in candidate.values.items():
            value = _clean(ptype, key, found.value)
            if value is not None:
                values[key] = replace(found, value=value)
        link_source = next((v.source for v in values.values()), f"import:{candidate.origin}")
        for key, ids in links.items():
            spec = ptype.field(key)
            if spec is not None and spec.kind == ELEMENTS and ids:
                values[key] = FieldValue(ids, link_source)
        candidate = replace(candidate, values=values)
        target_id = by_source.get(candidate.source_key)
        if target_id is None:
            identity = _entity_sets(_identity_of_candidate(ptype, candidate))
            if identity:
                for element in (*known.values(), *result.drafts.values()):
                    if element.type == candidate.type and identity & _entity_sets(
                        _identity_of_element(ptype, element)
                    ):
                        target_id = element.id
                        break
        if target_id is not None and target_id in result.drafts:
            _into_draft(result, target_id, candidate, now)
        elif target_id is not None:
            element = known[target_id]
            if candidate.source_key not in element.sources:
                result.proposals.append(
                    Proposal(LINK, target_id, candidate.source_key, label=candidate.label)
                )
            _compare(result, element, candidate, ignored, ptype)
        else:
            draft_id = (draft_ids or {}).get(candidate.source_key)
            draft = new_element(candidate.type, ptype.version, draft_id)
            draft = replace(draft, scope=candidate.scope)
            result.drafts[draft.id] = draft
            result.origins[draft.id] = set()
            result.labels[draft.id] = candidate.label
            result.confidence[draft.id] = candidate.confidence
            _into_draft(result, draft.id, candidate, now)
            target_id = draft.id
            result.proposals.append(
                Proposal(
                    NEW,
                    draft.id,
                    candidate.source_key,
                    label=candidate.label,
                    confidence=candidate.confidence,
                )
            )
            for other in (*known.values(), *[d for k, d in result.drafts.items() if k != draft.id]):
                if _looks_same(ptype, other, candidate):
                    result.proposals.append(
                        Proposal(
                            SAME,
                            draft.id,
                            candidate.source_key,
                            other_id=other.id,
                            label=candidate.label,
                        )
                    )
                    break
        by_source[candidate.source_key] = target_id
    return result


def _into_draft(result: Plan, draft_id: str, candidate: Candidate, now: str) -> None:
    """Fill a draft with the values of a candidate; first source wins."""
    draft = result.drafts[draft_id]
    for key, found in candidate.values.items():
        if key == ATTR_AREA_IDS and found.confidence != CERTAIN and not draft.area_ids:
            result.unsure_area.add(draft_id)
        elif key == ATTR_AREA_IDS and found.confidence == CERTAIN:
            result.unsure_area.discard(draft_id)
        if draft.value(key) in (None, [], ()):
            draft = with_values(draft, {key: found.value}, found.source, now)
        elif not same_value(draft.value(key), found.value):
            result.proposals.append(
                Proposal(
                    CONFLICT,
                    draft_id,
                    candidate.source_key,
                    key,
                    found.value,
                    found.source,
                    label=candidate.label,
                )
            )
    draft = with_sources(draft, [candidate.source_key])
    result.drafts[draft_id] = draft
    result.origins.setdefault(draft_id, set()).add(candidate.origin)
    # The most careful source decides how sure the element is.
    current = result.confidence.get(draft_id, candidate.confidence)
    result.confidence[draft_id] = min(current, candidate.confidence, key=CONFIDENCES.index)


def _compare(
    result: Plan,
    element: Element,
    candidate: Candidate,
    ignored: list[Mapping[str, Any]],
    ptype: PropertyType | None = None,
) -> None:
    """Propose the values of a candidate for a stored element."""
    for key, found in candidate.values.items():
        current = element.value(key)
        if current in (None, [], ()):
            kind = FILL
        elif same_value(current, found.value):
            continue
        elif key == ATTR_NAME and element.source_of(key) == SOURCE_USER:
            # A name the user gave always wins; sources do not ask to undo it
            continue
        elif _contained(ptype, key, current, found.value):
            # The source knows part of a list the element has (e.g. one of the
            # windows behind a blind): nothing new, nothing to ask
            continue
        elif element.source_of(key) == SOURCE_USER:
            kind = CONFLICT
        elif element.source_of(key) == found.source:
            kind = UPDATE
        else:
            kind = CONFLICT
        if kind == CONFLICT and _ignored_value(ignored, candidate.source_key, key, found.value):
            continue
        result.proposals.append(
            Proposal(
                kind,
                element.id,
                candidate.source_key,
                key,
                found.value,
                found.source,
                label=candidate.label,
            )
        )


def _contained(ptype: PropertyType | None, key: str, current: Any, value: Any) -> bool:
    """Return if a list value of a source is part of the element's list."""
    spec = ptype.field(key) if ptype else None
    if spec is None or spec.kind not in (ELEMENTS, ENTITIES):
        return False
    if not isinstance(current, (list, tuple)) or not isinstance(value, (list, tuple)):
        return False
    return set(value) <= set(current)


def apply(element: Element, proposals: Iterable[Proposal], now: str) -> Element:
    """Return the element with the proposals for it applied."""
    for proposal in proposals:
        if proposal.element_id != element.id:
            continue
        if proposal.kind == LINK:
            element = with_sources(element, [proposal.source_key])
        elif proposal.field is not None and proposal.source is not None:
            element = with_values(element, {proposal.field: proposal.value}, proposal.source, now)
            element = with_sources(element, [proposal.source_key])
    return element


def merge_into(target: Element, draft: Element, now: str) -> Element:
    """Return target with the missing values and the sources of draft."""
    for key in (*ENVELOPE, *draft.attributes):
        value = draft.value(key)
        if value in (None, [], ()) or target.value(key) not in (None, [], ()):
            continue
        target = with_values(target, {key: value}, draft.source_of(key) or SOURCE_USER, now)
    return with_sources(target, list(draft.sources))


# Sources that only guess from entities; their new elements are always asked
ASKED_ORIGINS = frozenset({"entities"})


def clear_new(found: Plan) -> list[Element]:
    """Return the new elements taken without asking.

    Clear means: from an integration that keeps rooms (not guessed from
    entities), certain, in one area and not possibly the same as another.
    """
    same = {p.element_id for p in found.proposals if p.kind == SAME}
    same |= {p.other_id for p in found.proposals if p.kind == SAME and p.other_id}
    return [
        draft
        for key, draft in found.drafts.items()
        if found.confidence.get(key) == CERTAIN
        and key not in found.unsure_area
        and key not in same
        and draft.area_ids
        and not (found.origins.get(key, set()) & ASKED_ORIGINS)
    ]
