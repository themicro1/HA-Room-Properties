"""Readers of the sources, all with the same interface (see base.py)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant

from ..const import CONF_SOURCES, CONF_SOURCES_OFFERED, SOURCE_ENTITY
from .base import Candidate, SourceReader
from .entities import EntityReader
from .external import readers as external_readers
from .hmip import HmipReader

# In this order: values of an earlier reader come first.
READERS: tuple[SourceReader, ...] = (HmipReader(), EntityReader())


def all_readers(hass: HomeAssistant) -> list[SourceReader]:
    """Return the built-in readers and those of registered sources."""
    return [*READERS, *external_readers(hass)]


def is_enabled(reader_key: str, options: Mapping[str, Any]) -> bool:
    """Return if a reader is switched on.

    A source the user has never been offered (registered later by another
    integration) is on until it is switched off in the settings.
    """
    enabled = options.get(CONF_SOURCES)
    if enabled is None or reader_key in enabled:
        return True
    offered = options.get(CONF_SOURCES_OFFERED)
    if offered is None:
        # Saved before sources could be registered: only the built-in ones were offered.
        return reader_key not in {r.key for r in READERS}
    return reader_key not in offered


def read_all(hass: HomeAssistant, options: Mapping[str, Any]) -> list[Candidate]:
    """Return the candidates of every available reader that is switched on."""
    found: list[Candidate] = []
    for reader in all_readers(hass):
        if not is_enabled(reader.key, options):
            continue
        if reader.available(hass):
            found.extend(reader.candidates(hass, options))
    # Parts of an element found alone (e.g. the wall thermostat of a heating
    # group) are not elements of their own.
    members = {f"{SOURCE_ENTITY}{e}" for c in found for e in c.members}
    return [c for c in found if c.source_key not in members]
