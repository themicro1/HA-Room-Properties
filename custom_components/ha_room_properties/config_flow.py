"""Setting up and the options: which sources are read and how.

The elements, the property types and their defaults are kept in the panel.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector as sel

from . import merge
from .const import (
    CONF_ATTRIBUTE_NAMES,
    CONF_AUTO_ADD,
    CONF_CUSTOM_TYPES,
    CONF_ENABLED_TYPES,
    CONF_GLAZING,
    CONF_NAME_WORDS,
    CONF_SOURCES,
    CONF_SOURCES_OFFERED,
    DEFAULT_ATTRIBUTE_NAMES,
    DEFAULT_GLAZING,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    ENTRY_VERSION,
    GLAZING,
    NAME,
    PANEL_URL,
    SECTION_ATTRIBUTES,
)
from .labels import TYPE_LABELS, language
from .property_types import (
    BUILTIN_TYPES,
    all_types,
)
from .sources import all_readers, external, is_enabled
from .sources.base import GUESS
from .sources.hmip import HMIP_DOMAIN
from .suggestions import draft_hub

SCOPE = "scope"
TYPE = "type"


def _glazing_choice() -> sel.SelectSelector:
    return sel.SelectSelector(
        sel.SelectSelectorConfig(
            options=list(GLAZING),
            translation_key="window_glazing",
            mode=sel.SelectSelectorMode.DROPDOWN,
        )
    )


def _type_choice(options: dict[str, Any], lang: str) -> sel.SelectSelector:
    choices = [
        sel.SelectOptionDict(
            value=t.key,
            label=TYPE_LABELS[lang].get(t.key, t.key) if t.builtin else (t.name or t.key),
        )
        for t in all_types(options).values()
    ]
    return sel.SelectSelector(sel.SelectSelectorConfig(options=choices, multiple=True))


def _hmip_glazing(hass: Any) -> str | None:
    for entry in hass.config_entries.async_entries(HMIP_DOMAIN):
        if (glazing := entry.options.get("glazing")) in GLAZING:
            return glazing
    return None


def overview(hub: Any, plan: merge.Plan) -> dict[str, str]:
    """Return the numbers for the first page of the setup."""
    lang = language(hub.hass.config.language)
    drafts = [d for k, d in plan.drafts.items() if plan.confidence.get(k) != GUESS]
    origins: Counter[str] = Counter()
    for key in plan.drafts:
        if plan.confidence.get(key) != GUESS:
            origins.update(plan.origins.get(key, set()))
    names = {HMIP_DOMAIN: "HA HMIP Thermostate", "entities": "Home Assistant", **external.names(hub.hass)}
    kinds = Counter(TYPE_LABELS[lang].get(d.type, d.type) for d in drafts)
    return {
        # Kept for texts of older versions still cached in a browser
        "incomplete": "-",
        "duplicates": "-",
        "guesses": "-",
        "found": str(len(drafts)),
        "origins": ", ".join(f"{names.get(o, o)} {n}" for o, n in origins.items()) or "-",
        "types": ", ".join(f"{k} {n}" for k, n in kinds.items()) or "-",
    }


def _sources_schema(hass: Any, options: dict[str, Any]) -> dict[Any, Any]:
    """Return the fields of the sources: the same in setup and options."""
    names = {**DEFAULT_ATTRIBUTE_NAMES, **(options.get(CONF_ATTRIBUTE_NAMES) or {})}
    text = sel.TextSelector()
    keys = [r.key for r in all_readers(hass)]
    # Registered sources bring their own name; built-in ones are translated
    labels = external.names(hass)
    return {
        vol.Required(CONF_SOURCES, default=[k for k in keys if is_enabled(k, options)]): sel.SelectSelector(
            sel.SelectSelectorConfig(
                options=[sel.SelectOptionDict(value=k, label=labels.get(k, k)) for k in keys],
                multiple=True,
                translation_key="sources",
                mode=sel.SelectSelectorMode.LIST,
            )
        ),
        vol.Required(CONF_AUTO_ADD, default=options.get(CONF_AUTO_ADD, True)): sel.BooleanSelector(),
        vol.Optional(CONF_NAME_WORDS, description={"suggested_value": options.get(CONF_NAME_WORDS, "")}): text,
        vol.Required(SECTION_ATTRIBUTES): section(
            vol.Schema(
                {
                    vol.Optional(key, description={"suggested_value": names[key]}): text
                    for key in DEFAULT_ATTRIBUTE_NAMES
                }
            ),
            {"collapsed": True},
        ),
    }


def _sources_options(hass: Any, user_input: dict[str, Any]) -> dict[str, Any]:
    """Return the options of the sources from a form."""
    attributes = user_input.get(SECTION_ATTRIBUTES) or {}
    return {
        CONF_SOURCES: list(user_input.get(CONF_SOURCES) or []),
        # Sources registered later are on until switched off here
        CONF_SOURCES_OFFERED: [r.key for r in all_readers(hass)],
        CONF_AUTO_ADD: bool(user_input.get(CONF_AUTO_ADD, True)),
        CONF_NAME_WORDS: str(user_input.get(CONF_NAME_WORDS) or "").strip(),
        # An empty name: this value is not read
        CONF_ATTRIBUTE_NAMES: {
            key: str(attributes.get(key) or "").strip() for key in DEFAULT_ATTRIBUTE_NAMES
        },
    }


class RoomPropertiesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up: global settings; the elements are then taken in the panel."""

    VERSION = ENTRY_VERSION
    MINOR_VERSION = ENTRY_MINOR_VERSION

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return RoomPropertiesOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show what was found; global settings."""
        lang = language(self.hass.config.language)
        if user_input is not None:
            options = {
                CONF_GLAZING: user_input.get(CONF_GLAZING, DEFAULT_GLAZING),
                CONF_ENABLED_TYPES: list(user_input.get(CONF_ENABLED_TYPES, list(BUILTIN_TYPES))),
                CONF_CUSTOM_TYPES: [],
                **_sources_options(self.hass, user_input),
            }
            return self.async_create_entry(
                title=NAME if lang == "en" else "Raumeigenschaften", data={}, options=options
            )
        glazing = _hmip_glazing(self.hass) or DEFAULT_GLAZING
        hub = draft_hub(self.hass, {CONF_GLAZING: glazing})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_GLAZING, default=glazing): _glazing_choice(),
                    vol.Required(
                        CONF_ENABLED_TYPES, default=list(BUILTIN_TYPES)
                    ): _type_choice({}, lang),
                    **_sources_schema(self.hass, {}),
                }
            ),
            description_placeholders=overview(hub, hub.make_plan()),
        )


class RoomPropertiesOptionsFlow(OptionsFlow):
    """Which sources are read; the properties themselves are in the panel."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the sources."""
        if user_input is not None:
            return self.async_create_entry(data={**self.config_entry.options, **_sources_options(self.hass, user_input)})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(_sources_schema(self.hass, dict(self.config_entry.options))),
            description_placeholders={"panel": f"/{PANEL_URL}?view=types"},
        )
