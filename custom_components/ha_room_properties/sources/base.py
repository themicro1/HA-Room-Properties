"""What every reader of a source delivers.

A reader looks at something that already knows about rooms (another
integration, the entities of Home Assistant, a floor plan) and returns
candidates: elements as that source sees them. Readers only read. Merging
the candidates with the stored elements is done in merge.py, the same way for
every source.

Writing a reader for a floor plan integration
---------------------------------------------
1. Subclass SourceReader, give it a key (the domain of the integration).
2. available(): True if the integration has a config entry.
3. candidates(): one Candidate per window (type "window"), with
   - source_key: stable, e.g. "<domain>:<plan id>:<window id>",
   - values: "area_ids" from the room of the plan (if it maps to an HA area),
     "azimuth" only if the plan knows where north is, "width_m" ...,
     each as FieldValue(value, f"import:<domain>", confidence).
4. subscribe(): call on_change when the plan changes, e.g. on
   SIGNAL_CONFIG_ENTRY_CHANGED for that domain.
5. Add the reader to READERS in sources/__init__.py and a test.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant

from ..const import SCOPE_ROOM

CERTAIN = "certain"
LIKELY = "likely"
GUESS = "guess"
CONFIDENCES = (CERTAIN, LIKELY, GUESS)


@dataclass(frozen=True, slots=True)
class FieldValue:
    """A value as a source knows it."""

    value: Any
    source: str
    confidence: str = CERTAIN


@dataclass(frozen=True, slots=True)
class Candidate:
    """An element as one source sees it."""

    source_key: str
    type: str
    # Key of the reader, for the overview
    origin: str
    # Envelope ("name", "area_ids", "floor_ids") and attributes
    values: Mapping[str, FieldValue] = field(default_factory=dict)
    scope: str = SCOPE_ROOM
    # Fields that point to other candidates: field -> their source keys
    links: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # How sure the source is that this is an element at all
    confidence: str = CERTAIN
    # Shown to the user, e.g. "Bad · Dachfenster"
    label: str = ""
    # Entities that are parts of this element, e.g. the wall thermostats of
    # a heating group: not elements of their own
    members: tuple[str, ...] = ()

    def value(self, key: str) -> Any:
        """Return a value or None."""
        found = self.values.get(key)
        return found.value if found else None


class SourceReader:
    """Reads candidates from one source."""

    key: str = ""

    def available(self, hass: HomeAssistant) -> bool:
        """Return if the source exists."""
        return True

    def candidates(
        self, hass: HomeAssistant, options: Mapping[str, Any]
    ) -> list[Candidate]:
        """Return what the source knows."""
        raise NotImplementedError

    def subscribe(
        self, hass: HomeAssistant, on_change: Callable[[], None]
    ) -> CALLBACK_TYPE:
        """Call on_change when the source changes."""
        return lambda: None
