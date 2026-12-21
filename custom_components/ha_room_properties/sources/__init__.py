"""Readers of the sources, all with the same interface (see base.py)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant

from ..const import SOURCE_ENTITY
from .base import Candidate, SourceReader
from .entities import EntityReader
from .hmip import HmipReader

# In this order: values of an earlier reader come first.
READERS: tuple[SourceReader, ...] = (HmipReader(), EntityReader())


def read_all(hass: HomeAssistant, options: Mapping[str, Any]) -> list[Candidate]:
    """Return the candidates of every available reader that is switched on."""
    enabled = options.get("sources")
    found: list[Candidate] = []
    for reader in READERS:
        if enabled is not None and reader.key not in enabled:
            continue
        if reader.available(hass):
            found.extend(reader.candidates(hass, options))
    # Parts of an element found alone (e.g. the wall thermostat of a heating
    # group) are not elements of their own.
    members = {f"{SOURCE_ENTITY}{e}" for c in found for e in c.members}
    return [c for c in found if c.source_key not in members]
