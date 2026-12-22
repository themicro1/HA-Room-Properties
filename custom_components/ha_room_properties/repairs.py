"""Repairs: incomplete elements and new suggestions, both done in the panel."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN, ISSUE_INCOMPLETE, ISSUE_SUGGESTIONS, PANEL_URL

if TYPE_CHECKING:
    from .hub import RoomProperties


@callback
def async_update_issues(hass: HomeAssistant, hub: RoomProperties) -> None:
    """Report incomplete elements and waiting suggestions, remove the rest."""
    wanted: set[str] = set()
    types = hub.types
    incomplete = [e for e in hub.elements.values() if e.type in types and hub.missing(e)]
    if incomplete:
        wanted.add(ISSUE_INCOMPLETE)
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_INCOMPLETE,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_INCOMPLETE,
            translation_placeholders={
                "count": str(len(incomplete)),
                "elements": ", ".join(sorted(hub.title(e) for e in incomplete)[:5]),
            },
            learn_more_url=f"homeassistant://{PANEL_URL}?view=incomplete",
        )
    if questions := hub.open_questions():
        wanted.add(ISSUE_SUGGESTIONS)
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_SUGGESTIONS,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_SUGGESTIONS,
            translation_placeholders={"count": str(len(questions))},
            learn_more_url=f"homeassistant://{PANEL_URL}?view=suggestions",
        )
    registry = ir.async_get(hass)
    for (domain, issue_id), _issue in list(registry.issues.items()):
        if domain == DOMAIN and issue_id not in wanted:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
