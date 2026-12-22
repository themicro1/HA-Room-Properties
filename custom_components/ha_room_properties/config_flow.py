"""Setting up, the options, and adding or changing elements."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers import selector as sel

from .const import (
    ATTR_AREA_IDS,
    ATTR_FLOOR_IDS,
    CARDINALITY_MULTIPLE,
    CARDINALITY_SINGLE,
    CONF_ATTRIBUTE_NAMES,
    CONF_CUSTOM_TYPES,
    CONF_ENABLED_TYPES,
    CONF_GLAZING,
    CONF_IGNORED,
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
    SCOPE_GROUP,
    SCOPE_ROOM,
    SCOPES,
    SUBENTRY_CUSTOM,
)
from .forms import element_schema, form_values, parse, schema_keys
from .hub import RoomProperties
from .labels import TYPE_LABELS, language
from .model import new_element, user_values
from .property_types import (
    BUILTIN_TYPES,
    CUSTOM_FIELD_KINDS,
    ENTITIES,
    ENTITY,
    SELECT,
    all_types,
    enabled_types,
    missing_fields,
    slug,
)
from .review import Review, ReviewSteps, draft_hub
from .sources import all_readers, is_enabled
from .sources.base import GUESS
from .sources import external
from .sources.hmip import HMIP_DOMAIN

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


def overview(review: Review) -> dict[str, str]:
    """Return the numbers for the first page of the setup."""
    lang = language(review.hub.hass.config.language)
    plan = review.plan
    drafts = [d for k, d in plan.drafts.items() if plan.confidence.get(k) != GUESS]
    origins: Counter[str] = Counter()
    for key in plan.drafts:
        if plan.confidence.get(key) != GUESS:
            origins.update(plan.origins.get(key, set()))
    names = {
        HMIP_DOMAIN: "HA HMIP Thermostate",
        "entities": "Home Assistant",
        **external.names(review.hub.hass),
    }
    kinds = Counter(TYPE_LABELS[lang].get(d.type, d.type) for d in drafts)
    return {
        "found": str(len(drafts)),
        "origins": ", ".join(f"{names.get(o, o)} {n}" for o, n in origins.items()) or "-",
        "types": ", ".join(f"{k} {n}" for k, n in kinds.items()) or "-",
        "incomplete": str(sum(1 for d in drafts if review.hub.missing(d))),
        "duplicates": str(len(review.same)),
        "guesses": str(len(plan.drafts) - len(drafts)),
    }


class RoomPropertiesConfigFlow(ConfigFlow, ReviewSteps, domain=DOMAIN):
    """Set up: take over what exists, ask only what is missing."""

    VERSION = ENTRY_VERSION
    MINOR_VERSION = ENTRY_MINOR_VERSION

    def __init__(self) -> None:
        """Initialize."""
        self._options: dict[str, Any] = {}
        self._review: Review | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return RoomPropertiesOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return a flow for each type switched on, one for all own types."""
        types = enabled_types(config_entry.options)
        flows: dict[str, type[ConfigSubentryFlow]] = {
            key: FLOWS[key] for key in types if key in FLOWS
        }
        if any(not t.builtin for t in types.values()):
            flows[SUBENTRY_CUSTOM] = CustomElementFlow
        return flows

    def _plan(self) -> Review:
        hub = draft_hub(self.hass, self._options)
        return Review.start(hub, hub.make_plan())

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show what was found; global settings."""
        lang = language(self.hass.config.language)
        if user_input is not None:
            self._options = {
                CONF_GLAZING: user_input.get(CONF_GLAZING, DEFAULT_GLAZING),
                CONF_ENABLED_TYPES: list(user_input.get(CONF_ENABLED_TYPES, list(BUILTIN_TYPES))),
                CONF_ATTRIBUTE_NAMES: dict(DEFAULT_ATTRIBUTE_NAMES),
                CONF_NAME_WORDS: "",
                CONF_CUSTOM_TYPES: [],
                CONF_IGNORED: [],
            }
            self._review = self._plan()
            if self._review.same:
                return await self.async_step_review_same()
            return await self.async_step_review_choose()
        self._options = {CONF_GLAZING: _hmip_glazing(self.hass) or DEFAULT_GLAZING}
        review = self._plan()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_GLAZING, default=self._options[CONF_GLAZING]
                    ): _glazing_choice(),
                    vol.Required(
                        CONF_ENABLED_TYPES, default=list(BUILTIN_TYPES)
                    ): _type_choice({}, lang),
                }
            ),
            description_placeholders=overview(review),
        )

    async def async_review_done(self, review: Review) -> ConfigFlowResult:
        """Create the entry with the elements taken."""
        self._options[CONF_IGNORED] = review.ignored
        hub = review.hub
        hub.elements = {e.id: e for e in review.new_elements()}
        return self.async_create_entry(
            title=NAME if language(self.hass.config.language) == "en" else "Raumeigenschaften",
            data={},
            options=self._options,
            subentries=[hub.subentry_data(e) for e in review.new_elements()],
        )


class RoomPropertiesOptionsFlow(OptionsFlow, ReviewSteps):
    """Settings, types, reading the sources again, the ignore list."""

    def __init__(self) -> None:
        """Initialize."""
        self._review: Review | None = None
        self._custom: dict[str, Any] | None = None
        self._editing: str | None = None

    @property
    def _hub(self) -> RoomProperties:
        return self.config_entry.runtime_data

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
            menu_options=["rescan", "settings", "types", "ignored"],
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
        readers = all_readers(self.hass)
        fields: dict[Any, Any] = {
            vol.Required(CONF_GLAZING, default=options.get(CONF_GLAZING, DEFAULT_GLAZING)): _glazing_choice(),
            vol.Optional(CONF_NAME_WORDS, default=options.get(CONF_NAME_WORDS, "")): sel.TextSelector(),
            vol.Optional(
                CONF_SOURCES,
                default=[r.key for r in readers if is_enabled(r.key, options)],
            ): sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=[r.key for r in readers], multiple=True, translation_key="sources"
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
        return self.async_show_form(step_id="type_add", data_schema=self._type_schema(None))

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
            description_placeholders={"type": self._custom["name"]},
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

    # Read again

    async def async_step_rescan(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Read the sources and show what they propose."""
        hub = self._hub
        await hub.async_scan()
        assert hub.plan is not None
        self._review = Review.start(hub, hub.plan)
        if self._review.same:
            return await self.async_step_review_same()
        return await self.async_step_review_choose()

    async def async_review_done(self, review: Review) -> ConfigFlowResult:
        """Store what was taken."""
        apply_review(self._hub, review)
        ignored = [*self.config_entry.options.get(CONF_IGNORED, []), *review.ignored]
        return self._save(**{CONF_IGNORED: ignored})

    # Ignore list

    async def async_step_ignored(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow ignored suggestions again."""
        ignored = list(self.config_entry.options.get(CONF_IGNORED, []))
        if user_input is not None:
            keep = [
                item
                for index, item in enumerate(ignored)
                if str(index) not in user_input.get("allow", [])
            ]
            return self._save(**{CONF_IGNORED: keep})
        if not ignored:
            return self.async_abort(reason="nothing_ignored")
        options = [
            sel.SelectOptionDict(
                value=str(index),
                label=(
                    f"{item['key']}: {item['field']} = {item.get('value')}"
                    if item.get("field")
                    else item["key"]
                )
                + f" ({item.get('changed', '')})",
            )
            for index, item in enumerate(ignored)
        ]
        return self.async_show_form(
            step_id="ignored",
            data_schema=vol.Schema(
                {
                    vol.Optional("allow", default=[]): sel.SelectSelector(
                        sel.SelectSelectorConfig(options=options, multiple=True, mode=sel.SelectSelectorMode.LIST)
                    )
                }
            ),
        )


def apply_review(hub: RoomProperties, review: Review) -> None:
    """Store the elements taken and changed in a review."""
    for element in review.new_elements():
        hub.async_add(element)
    for element in review.changed.values():
        hub.async_save(element)


class ElementFlow(ConfigSubentryFlow):
    """Add or change an element of one type."""

    type_key: str = ""

    def __init__(self) -> None:
        """Initialize."""
        self._type: str | None = self.type_key or None
        self._scope: str | None = None
        self._element_id: str | None = None
        self._values: dict[str, Any] = {}

    @property
    def _hub(self) -> RoomProperties | None:
        return getattr(self._get_entry(), "runtime_data", None)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Start a new element."""
        if self._hub is None:
            return self.async_abort(reason="not_loaded")
        return await self.async_step_scope()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change an element."""
        hub = self._hub
        if hub is None:
            return self.async_abort(reason="not_loaded")
        sub = self._get_reconfigure_subentry()
        element = hub.get(sub.data.get("id", ""))
        if element is None or element.type not in hub.all_types:
            return self.async_abort(reason="unknown_type")
        self._type = element.type
        self._element_id = element.id
        self._scope = element.scope
        self._values = dict(element.attributes)
        return await self.async_step_scope()

    async def async_step_scope(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Room, group or house, if the type allows more than one."""
        hub = self._hub
        assert hub is not None and self._type is not None
        ptype = hub.all_types[self._type]
        if user_input is not None:
            self._scope = user_input[SCOPE]
            return await self.async_step_element()
        if len(ptype.scopes) == 1:
            self._scope = ptype.scopes[0]
            return await self.async_step_element()
        return self.async_show_form(
            step_id="scope",
            data_schema=vol.Schema(
                {
                    vol.Required(SCOPE, default=self._scope or ptype.scopes[0]): sel.SelectSelector(
                        sel.SelectSelectorConfig(options=list(ptype.scopes), translation_key="scope")
                    )
                }
            ),
        )

    async def async_step_element(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """All fields of the element."""
        hub = self._hub
        assert hub is not None and self._type is not None and self._scope is not None
        ptype = hub.all_types[self._type]
        element = hub.get(self._element_id) if self._element_id else None
        errors: dict[str, str] = {}
        if user_input is not None:
            shown = schema_keys(
                element_schema(hub, ptype, self._scope, self._values, element_id=self._element_id)
            )
            values = parse(ptype, self._scope, user_input, shown)
            attributes = {**self._values, **{k: v for k, v in values.items() if ptype.field(k)}}
            self._values = attributes
            errors = self._check(hub, ptype, values)
            if not errors and missing_fields(ptype, self._scope, attributes):
                # E.g. own glazing: U and g value are needed now.
                errors = {"base": "fields_missing"}
            if not errors:
                return self._finish(hub, values)
        schema = element_schema(hub, ptype, self._scope, self._values, element_id=self._element_id)
        current = form_values(ptype, element, self._values)
        if element is not None and element.scope != self._scope:
            current.pop("area", None)
            current.pop("areas", None)
        if user_input is not None:
            current.update({k: v for k, v in user_input.items() if v not in (None, "", [])})
        lang = language(self.hass.config.language)
        return self.async_show_form(
            step_id="element",
            data_schema=self.add_suggested_values_to_schema(schema, current),
            errors=errors,
            description_placeholders={
                "type": TYPE_LABELS[lang].get(ptype.key, ptype.name or ptype.key),
            },
        )

    def _check(self, hub: RoomProperties, ptype: Any, values: dict[str, Any]) -> dict[str, str]:
        areas = values.get(ATTR_AREA_IDS) or []
        if self._scope == SCOPE_GROUP:
            if len(areas) < ptype.min_areas and not values.get(ATTR_FLOOR_IDS):
                return {"base": "areas_needed"}
        if ptype.cardinality == CARDINALITY_SINGLE and areas:
            for other in hub.query(ptype.key):
                if other.id != self._element_id and set(other.area_ids) & set(areas):
                    return {"base": "already_defined"}
        return {}

    def _finish(self, hub: RoomProperties, values: dict[str, Any]) -> SubentryFlowResult:
        assert self._type is not None and self._scope is not None
        ptype = hub.all_types[self._type]
        if self._element_id and (element := hub.get(self._element_id)) is not None:
            element = replace(element, scope=self._scope)
            element = user_values(element, values)
            sub = self._get_reconfigure_subentry()
            return self.async_update_and_abort(
                self._get_entry(), sub, data=element.to_data(), title=hub.title(element)
            )
        element = new_element(ptype.key, ptype.version)
        element = replace(element, scope=self._scope)
        element = user_values(element, {k: v for k, v in values.items() if v not in (None, [])})
        return self.async_create_entry(
            title=hub.title(element), data=element.to_data(), unique_id=element.id
        )


class CustomElementFlow(ElementFlow):
    """Add an element of a type the user defined."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose the type first."""
        hub = self._hub
        if hub is None:
            return self.async_abort(reason="not_loaded")
        custom = [t for t in hub.types.values() if not t.builtin]
        if user_input is not None:
            self._type = user_input[TYPE]
            return await self.async_step_scope()
        if len(custom) == 1:
            self._type = custom[0].key
            return await self.async_step_scope()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(TYPE): sel.SelectSelector(
                        sel.SelectSelectorConfig(
                            options=[sel.SelectOptionDict(value=t.key, label=t.name or t.key) for t in custom]
                        )
                    )
                }
            ),
        )


FLOWS: dict[str, type[ElementFlow]] = {
    key: type(f"{key.title().replace('_', '')}Flow", (ElementFlow,), {"type_key": key})
    for key in BUILTIN_TYPES
}
