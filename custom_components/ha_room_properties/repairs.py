"""Repairs: incomplete elements and new suggestions of the sources."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import issue_registry as ir

from .const import ATTR_NAME, DOMAIN, ISSUE_INCOMPLETE, ISSUE_SUGGESTIONS
from .labels import async_load_field_labels, field_labels

if TYPE_CHECKING:
    from .hub import RoomProperties


def _hub(hass: HomeAssistant) -> RoomProperties | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


@callback
def async_update_issues(hass: HomeAssistant, hub: RoomProperties) -> None:
    """Report incomplete elements and waiting suggestions, remove the rest."""
    wanted: set[str] = set()
    types = hub.types
    for element in hub.elements.values():
        if element.type not in types or not (missing := hub.missing(element)):
            continue
        issue_id = f"{ISSUE_INCOMPLETE}_{element.id}"
        wanted.add(issue_id)
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_INCOMPLETE,
            translation_placeholders={
                "element": hub.title(element),
                "missing": field_labels(hass, missing),
            },
            data={"element_id": element.id},
        )
    if questions := hub.open_questions():
        wanted.add(ISSUE_SUGGESTIONS)
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_SUGGESTIONS,
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_SUGGESTIONS,
            translation_placeholders={"count": str(len(questions))},
        )
    registry = ir.async_get(hass)
    for (domain, issue_id), _issue in list(registry.issues.items()):
        if domain == DOMAIN and issue_id not in wanted:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


class IncompleteFlow(RepairsFlow):
    """Ask the missing values of one element."""

    def __init__(self, element_id: str) -> None:
        """Initialize."""
        self._element_id = element_id

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Show the form."""
        return await self.async_step_complete()

    async def async_step_complete(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Only the missing fields."""
        from .forms import element_schema, form_values, parse, schema_keys
        from .model import user_values

        hub = _hub(self.hass)
        element = hub.get(self._element_id) if hub else None
        if hub is None or element is None:
            return self.async_abort(reason="gone")
        ptype = hub.all_types[element.type]
        missing = hub.missing(element)
        await async_load_field_labels(self.hass)
        schema = element_schema(
            hub, ptype, element.scope, element.attributes, only=[*missing, ATTR_NAME], element_id=element.id
        )
        if user_input is not None:
            values = parse(ptype, element.scope, user_input, schema_keys(schema))
            values = {k: v for k, v in values.items() if v not in (None, [])}
            hub.async_save(user_values(element, values))
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="complete",
            data_schema=self.add_suggested_values_to_schema(schema, form_values(ptype, element)),
            description_placeholders={
                "element": hub.title(element),
                "missing": field_labels(self.hass, missing),
            },
        )


def _suggestions_flow() -> type[RepairsFlow]:
    from .config_flow import apply_review
    from .const import CONF_IGNORED
    from .review import Review, ReviewSteps

    class SuggestionsFlow(RepairsFlow, ReviewSteps):
        """Go through the suggestions of the sources."""

        async def async_step_init(
            self, user_input: dict[str, Any] | None = None
        ) -> FlowResult:
            """Read again and start."""
            hub = _hub(self.hass)
            if hub is None:
                return self.async_abort(reason="gone")
            await hub.async_scan()
            assert hub.plan is not None
            self._review = Review.start(hub, hub.plan)
            if self._review.same:
                return await self.async_step_review_same()
            return await self.async_step_review_choose()

        async def async_review_done(self, review: Review) -> FlowResult:
            hub = review.hub
            apply_review(hub, review)
            if review.ignored:
                hub.set_options(
                    {CONF_IGNORED: [*hub.entry.options.get(CONF_IGNORED, []), *review.ignored]}
                )
            return self.async_create_entry(data={})

    return SuggestionsFlow


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Return the flow that fixes an issue."""
    if issue_id.startswith(f"{ISSUE_INCOMPLETE}_") and data:
        return IncompleteFlow(str(data["element_id"]))
    return _suggestions_flow()()
