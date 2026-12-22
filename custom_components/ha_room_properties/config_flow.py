"""Setting up and the options: global settings and the property types.

The elements themselves are kept in the panel (panel.py).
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
from homeassistant.helpers import selector as sel

from . import merge
from .const import (
    CARDINALITY_MULTIPLE,
    CARDINALITY_SINGLE,
    CONF_ATTRIBUTE_NAMES,
    CONF_CUSTOM_TYPES,
    CONF_ENABLED_TYPES,
    CONF_GLAZING,
    CONF_NAME_WORDS,
    CONF_SOURCES,
    CONF_SOURCES_OFFERED,
    CUSTOM_PREFIX,
    DEFAULT_ATTRIBUTE_NAMES,
    DEFAULT_GLAZING,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    ENTRY_VERSION,
    GLAZING,
    NAME,
    PROPERTIES_URL,
    SCOPE_ROOM,
    SCOPES,
)
from .labels import TYPE_LABELS, language
from .property_types import (
    BUILTIN_TYPES,
    CUSTOM_FIELD_KINDS,
    ENTITIES,
    ENTITY,
    SELECT,
    all_types,
    slug,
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
        "found": str(len(drafts)),
        "origins": ", ".join(f"{names.get(o, o)} {n}" for o, n in origins.items()) or "-",
        "types": ", ".join(f"{k} {n}" for k, n in kinds.items()) or "-",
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
                CONF_ATTRIBUTE_NAMES: dict(DEFAULT_ATTRIBUTE_NAMES),
                CONF_NAME_WORDS: "",
                CONF_CUSTOM_TYPES: [],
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
                }
            ),
            description_placeholders=overview(hub, hub.make_plan()),
        )


class RoomPropertiesOptionsFlow(OptionsFlow):
    """Settings and the property types; elements are kept in the panel."""

    def __init__(self) -> None:
        """Initialize."""
        self._custom: dict[str, Any] | None = None
        self._editing: str | None = None

    def _save(self, **values: Any) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **values})

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose what to do."""
        if getattr(self.config_entry, "runtime_data", None) is None:
            return self.async_abort(reason="not_loaded")
        return self.async_show_menu(
            step_id="init",
            menu_options=["settings", "types"],
        )

    # Settings

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Default glazing, names of attributes, sources."""
        options = self.config_entry.options
        if user_input is not None:
            names = {
                key: (user_input.get(f"attribute_{key}") or "").strip()
                for key in DEFAULT_ATTRIBUTE_NAMES
            }
            return self._save(
                **{
                    CONF_GLAZING: user_input[CONF_GLAZING],
                    CONF_NAME_WORDS: user_input.get(CONF_NAME_WORDS, ""),
                    CONF_ATTRIBUTE_NAMES: names,
                    CONF_SOURCES: list(user_input.get(CONF_SOURCES, [])),
                    CONF_SOURCES_OFFERED: [r.key for r in all_readers(self.hass)],
                }
            )
        names = {**DEFAULT_ATTRIBUTE_NAMES, **(options.get(CONF_ATTRIBUTE_NAMES) or {})}
        fields: dict[Any, Any] = {
            vol.Required(CONF_GLAZING, default=options.get(CONF_GLAZING, DEFAULT_GLAZING)): _glazing_choice(),
            vol.Optional(CONF_NAME_WORDS, default=options.get(CONF_NAME_WORDS, "")): sel.TextSelector(),
            vol.Optional(
                CONF_SOURCES, default=[r.key for r in all_readers(self.hass) if is_enabled(r.key, options)]
            ): sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=[r.key for r in all_readers(self.hass)], multiple=True, translation_key="sources"
                )
            ),
        }
        for key in DEFAULT_ATTRIBUTE_NAMES:
            fields[vol.Optional(f"attribute_{key}", default=names.get(key, ""))] = sel.TextSelector()
        return self.async_show_form(step_id="settings", data_schema=vol.Schema(fields))

    # Types

    async def async_step_types(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Switch types on or off, define own types."""
        menu = ["types_enable", "type_add"]
        if self.config_entry.options.get(CONF_CUSTOM_TYPES):
            menu += ["type_edit", "type_remove"]
        return self.async_show_menu(step_id="types", menu_options=menu)

    async def async_step_types_enable(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the types in use."""
        options = self.config_entry.options
        if user_input is not None:
            return self._save(**{CONF_ENABLED_TYPES: list(user_input.get(CONF_ENABLED_TYPES, []))})
        enabled = options.get(CONF_ENABLED_TYPES) or list(all_types(options))
        return self.async_show_form(
            step_id="types_enable",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_ENABLED_TYPES, default=enabled): _type_choice(
                        dict(options), language(self.hass.config.language)
                    )
                }
            ),
        )

    def _custom_types(self) -> list[dict[str, Any]]:
        return [dict(t) for t in self.config_entry.options.get(CONF_CUSTOM_TYPES, [])]

    def _type_schema(self, current: dict[str, Any] | None) -> vol.Schema:
        current = current or {}
        fields: dict[Any, Any] = {
            vol.Required("name", default=current.get("name", "")): sel.TextSelector(),
            vol.Required(
                "cardinality", default=current.get("cardinality", CARDINALITY_MULTIPLE)
            ): sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=[CARDINALITY_MULTIPLE, CARDINALITY_SINGLE], translation_key="cardinality"
                )
            ),
            vol.Required("scopes", default=current.get("scopes", [SCOPE_ROOM])): sel.SelectSelector(
                sel.SelectSelectorConfig(options=list(SCOPES), multiple=True, translation_key="scope")
            ),
            vol.Optional("icon", default=current.get("icon", "mdi:tag-outline")): sel.IconSelector(),
        }
        if current.get("fields"):
            fields[vol.Optional("remove_fields", default=[])] = sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=[
                        sel.SelectOptionDict(value=f["key"], label=f.get("label") or f["key"])
                        for f in current["fields"]
                    ],
                    multiple=True,
                )
            )
        fields[vol.Optional("add_field", default=not current.get("fields"))] = sel.BooleanSelector()
        return vol.Schema(fields)

    async def async_step_type_add(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name, how often and where an own type applies."""
        if user_input is not None:
            keys = {t["key"] for t in self._custom_types()}
            key = f"{CUSTOM_PREFIX}{slug(user_input['name'])}"
            number = 2
            while key in keys:
                key = f"{CUSTOM_PREFIX}{slug(user_input['name'])}_{number}"
                number += 1
            self._custom = {
                "key": key,
                "name": user_input["name"].strip(),
                "cardinality": user_input["cardinality"],
                "scopes": user_input["scopes"] or [SCOPE_ROOM],
                "icon": user_input.get("icon") or "mdi:tag-outline",
                "fields": [],
            }
            self._editing = None
            if user_input.get("add_field"):
                return await self.async_step_type_field()
            return self._store_custom()
        return self.async_show_form(
            step_id="type_add",
            data_schema=self._type_schema(None),
            description_placeholders={"list_url": PROPERTIES_URL},
        )

    async def async_step_type_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose an own type to change."""
        types = self._custom_types()
        if user_input is not None:
            if TYPE in user_input:
                self._editing = user_input[TYPE]
                self._custom = next(t for t in types if t["key"] == self._editing)
                return self.async_show_form(
                    step_id="type_edit", data_schema=self._type_schema(self._custom)
                )
            assert self._custom is not None
            removed = set(user_input.get("remove_fields", []))
            self._custom.update(
                name=user_input["name"].strip(),
                cardinality=user_input["cardinality"],
                scopes=user_input["scopes"] or [SCOPE_ROOM],
                icon=user_input.get("icon") or self._custom.get("icon"),
                fields=[f for f in self._custom.get("fields", []) if f["key"] not in removed],
            )
            if user_input.get("add_field"):
                return await self.async_step_type_field()
            return self._store_custom()
        return self.async_show_form(
            step_id="type_edit",
            data_schema=vol.Schema({vol.Required(TYPE): self._custom_choice(types)}),
        )

    @staticmethod
    def _custom_choice(types: list[dict[str, Any]]) -> sel.SelectSelector:
        return sel.SelectSelector(
            sel.SelectSelectorConfig(
                options=[sel.SelectOptionDict(value=t["key"], label=t.get("name") or t["key"]) for t in types]
            )
        )

    async def async_step_type_field(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a field to an own type."""
        assert self._custom is not None
        errors: dict[str, str] = {}
        if user_input is not None:
            label = user_input["label"].strip()
            key = slug(label)
            keys = {f["key"] for f in self._custom["fields"]}
            options = [o.strip() for o in (user_input.get("options") or "").split(",") if o.strip()]
            if key in keys:
                errors["label"] = "field_exists"
            elif user_input["kind"] == SELECT and not options:
                errors["options"] = "options_needed"
            else:
                field: dict[str, Any] = {
                    "key": key,
                    "label": label,
                    "kind": user_input["kind"],
                    "required": bool(user_input.get("required")),
                }
                if unit := (user_input.get("unit") or "").strip():
                    field["unit"] = unit
                if options:
                    field["options"] = options
                if user_input["kind"] in (ENTITY, ENTITIES):
                    field["domains"] = [
                        d.strip() for d in (user_input.get("domains") or "").split(",") if d.strip()
                    ]
                self._custom["fields"].append(field)
                if user_input.get("add_field"):
                    return await self.async_step_type_field()
                return self._store_custom()
        return self.async_show_form(
            step_id="type_field",
            data_schema=vol.Schema(
                {
                    vol.Required("label"): sel.TextSelector(),
                    vol.Required("kind", default="text"): sel.SelectSelector(
                        sel.SelectSelectorConfig(
                            options=list(CUSTOM_FIELD_KINDS), translation_key="field_kind"
                        )
                    ),
                    vol.Optional("required", default=False): sel.BooleanSelector(),
                    vol.Optional("unit"): sel.TextSelector(),
                    vol.Optional("options"): sel.TextSelector(),
                    vol.Optional("domains"): sel.TextSelector(),
                    vol.Optional("add_field", default=False): sel.BooleanSelector(),
                }
            ),
            errors=errors,
            description_placeholders={"type": self._custom["name"], "list_url": PROPERTIES_URL},
        )

    def _store_custom(self) -> ConfigFlowResult:
        assert self._custom is not None
        types = [t for t in self._custom_types() if t["key"] != self._custom["key"]]
        types.append(self._custom)
        enabled = list(self.config_entry.options.get(CONF_ENABLED_TYPES) or list(BUILTIN_TYPES))
        if self._custom["key"] not in enabled:
            enabled.append(self._custom["key"])
        return self._save(**{CONF_CUSTOM_TYPES: types, CONF_ENABLED_TYPES: enabled})

    async def async_step_type_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Remove an own type; its elements stay stored but are hidden."""
        types = self._custom_types()
        if user_input is not None:
            key = user_input[TYPE]
            enabled = [k for k in self.config_entry.options.get(CONF_ENABLED_TYPES, []) if k != key]
            return self._save(
                **{
                    CONF_CUSTOM_TYPES: [t for t in types if t["key"] != key],
                    CONF_ENABLED_TYPES: enabled,
                }
            )
        return self.async_show_form(
            step_id="type_remove",
            data_schema=vol.Schema({vol.Required(TYPE): self._custom_choice(types)}),
        )
