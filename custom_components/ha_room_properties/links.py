"""Links between elements, kept from both sides.

A link is stored once: in an elements field (e.g. the windows behind a
blind) or as parent_id. The panel shows it at both ends; a change at the
other end is written back to where the link is stored.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .const import ATTR_PARENT_ID, SCOPE_CENTRAL, SCOPE_GROUP
from .model import Element, user_values
from .property_types import ELEMENTS

if TYPE_CHECKING:
    from .hub import RoomProperties

CHILDREN = "children"
PREFIX = "link:"

# Names of the other end of built-in links: (type, field) -> (de, en)
REVERSE_LABELS: dict[tuple[str, str], tuple[str, str]] = {
    ("shading", "window_ids"): ("Behang davor", "Shading in front"),
}
CHILDREN_LABEL = ("Gehören hierzu", "Belong to this")


@dataclass(frozen=True)
class Back:
    """The other end of a link: elements of source_type point here by field."""

    name: str
    source_type: str
    field: str  # an elements field of source_type, or CHILDREN


def backs(hub: RoomProperties, type_key: str) -> list[Back]:
    """Return the links other elements keep to elements of a type."""
    found = [
        Back(f"{PREFIX}{source.key}:{spec.key}", source.key, spec.key)
        for source in hub.types.values()
        for spec in source.fields
        if spec.kind == ELEMENTS and spec.element_type == type_key
    ]
    ptype = hub.types.get(type_key)
    if ptype is not None and set(ptype.scopes) & {SCOPE_GROUP, SCOPE_CENTRAL}:
        found.append(Back(f"{PREFIX}{CHILDREN}", type_key, CHILDREN))
    return found


def _ancestors(hub: RoomProperties, element: Element) -> set[str]:
    found: set[str] = set()
    current = element
    while current.parent_id and current.parent_id not in found:
        found.add(current.parent_id)
        parent = hub.get(current.parent_id)
        if parent is None:
            break
        current = parent
    return found


def _points_here(back: Back, other: Element, element_id: str) -> bool:
    if back.field == CHILDREN:
        return other.parent_id == element_id
    return element_id in (other.attributes.get(back.field) or [])


def current(hub: RoomProperties, element: Element) -> dict[str, list[str]]:
    """Return the ids at the other end of each link of an element."""
    return {
        back.name: [o.id for o in hub.query(back.source_type) if o.id != element.id and _points_here(back, o, element.id)]
        for back in backs(hub, element.type)
    }


def choices(
    hub: RoomProperties, back: Back, element: Element | None, title: Callable[[Element], str] | None = None
) -> list[dict[str, str]]:
    """Return the elements that may be linked from the other side."""
    excluded = {element.id} | _ancestors(hub, element) if element else set()
    title = title or hub.title
    return [{"value": o.id, "label": title(o)} for o in hub.query(back.source_type) if o.id not in excluded]


def label(hub: RoomProperties, back: Back, lang: str, type_label: str, field_label: str) -> str:
    """Return the name of the other end of a link."""
    index = 0 if lang == "de" else 1
    if back.field == CHILDREN:
        return CHILDREN_LABEL[index]
    if names := REVERSE_LABELS.get((back.source_type, back.field)):
        return names[index]
    return f"{type_label}: {field_label}"


def apply(hub: RoomProperties, element: Element, sent: Mapping[str, Any]) -> None:
    """Write links set at this end back to the elements that keep them."""
    for back in backs(hub, element.type):
        if back.name not in sent:
            continue
        wanted = {str(i) for i in sent[back.name] or []}
        for other in hub.query(back.source_type):
            if other.id == element.id:
                continue
            linked = _points_here(back, other, element.id)
            if (other.id in wanted) == linked:
                continue
            if back.field == CHILDREN:
                if other.id in wanted and other.id in _ancestors(hub, element):
                    continue  # never a loop
                changed = user_values(other, {ATTR_PARENT_ID: element.id if other.id in wanted else None})
            else:
                ids = [i for i in other.attributes.get(back.field) or [] if i != element.id]
                if other.id in wanted:
                    ids.append(element.id)
                changed = user_values(other, {back.field: ids or None})
            hub.async_save(changed)
