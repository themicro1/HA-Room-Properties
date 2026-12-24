"""Property types: defined once, used for every element of the type.

A type lists its fields. The forms, the checks, the questions for missing
values, the repairs, the API and the diagnostics are all made from that list,
so a new type is a definition here plus its translations.

Types the user defines in the options use the same format, with keys that
start with "custom_".
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .const import (
    CARDINALITY_MULTIPLE,
    CARDINALITY_SINGLE,
    CUSTOM_PREFIX,
    DEFAULT_FRAME_RATIO,
    DEFAULT_GLAZING,
    GLAZING,
    GLAZING_CUSTOM,
    ROOF_TILT,
    SAME_AZIMUTH,
    SAME_TILT,
    SCOPE_CENTRAL,
    SCOPE_GROUP,
    SCOPE_ROOM,
)

# Kinds of fields
NUMBER = "number"
TEXT = "text"
BOOL = "bool"
SELECT = "select"
ENTITY = "entity"
ENTITIES = "entities"
# Ids of other elements, e.g. the windows behind a blind
ELEMENTS = "elements"
FIELD_KINDS = (NUMBER, TEXT, BOOL, SELECT, ENTITY, ENTITIES, ELEMENTS)
# Kinds a user may choose for an own type
CUSTOM_FIELD_KINDS = (NUMBER, TEXT, BOOL, SELECT, ENTITY, ENTITIES, ELEMENTS)


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """One field of a property type."""

    key: str
    kind: str
    required: bool = False
    # Required only if another field has this value: (field, values)
    required_if: tuple[str, tuple[Any, ...]] | None = None
    # Shown only if another field has one of these values
    shown_if: tuple[str, tuple[Any, ...]] | None = None
    # A value, or a callable getting the global options
    default: Any = None
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: tuple[str, ...] = ()
    domains: tuple[str, ...] = ()
    device_classes: tuple[str, ...] = ()
    # Type of the elements an ELEMENTS field points to
    element_type: str | None = None
    # Two elements sharing a value of this field are the same
    identity: bool = False
    # Label of a field of an own type (built-in fields are translated)
    label: str | None = None

    def default_value(self, options: Mapping[str, Any], type_key: str | None = None) -> Any:
        """Return the default: the user's for this type, else the built-in one."""
        if type_key is not None:
            own = (options.get("field_defaults") or {}).get(type_key, {}).get(self.key)
            if own is not None:
                return own
        if callable(self.default):
            return self.default(options)
        return self.default

    def is_required(self, attributes: Mapping[str, Any]) -> bool:
        """Return if the field must have a value."""
        if self.required:
            return True
        if self.required_if is None:
            return False
        other, values = self.required_if
        return attributes.get(other) in values

    def is_shown(self, attributes: Mapping[str, Any]) -> bool:
        """Return if the field applies."""
        if self.shown_if is None:
            return True
        other, values = self.shown_if
        return attributes.get(other) in values


Similar = Callable[[Mapping[str, Any], Mapping[str, Any]], bool]
Derive = Callable[[Mapping[str, Any]], dict[str, Any]]
Migrate = Callable[[int, dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True, slots=True)
class PropertyType:
    """A kind of property a room can have."""

    key: str
    version: int
    cardinality: str
    scopes: tuple[str, ...]
    fields: tuple[FieldSpec, ...]
    builtin: bool = True
    # Name of an own type (built-in names are translated)
    name: str | None = None
    # Values that follow from others, e.g. the kind of a window from its tilt
    derive: Derive | None = None
    # Without shared identity: could two elements be the same? Asked then.
    similar: Similar | None = None
    # Converts the attributes stored with an older version
    migrate: Migrate | None = None
    # A group needs at least this many areas (a connection joins two)
    min_areas: int = 1
    icon: str = "mdi:home-outline"

    def field(self, key: str) -> FieldSpec | None:
        """Return a field by its key."""
        return next((f for f in self.fields if f.key == key), None)

    @property
    def identity_fields(self) -> tuple[FieldSpec, ...]:
        """Return the fields whose values identify an element."""
        return tuple(f for f in self.fields if f.identity)


def _glazing_default(options: Mapping[str, Any]) -> str:
    return options.get("glazing") or DEFAULT_GLAZING


def angle_difference(a: float, b: float) -> float:
    """Return the difference of two compass directions, 0-180."""
    difference = abs(a - b) % 360
    return min(difference, 360 - difference)


def _window_derive(attributes: Mapping[str, Any]) -> dict[str, Any]:
    derived: dict[str, Any] = {}
    tilt = attributes.get("tilt")
    if attributes.get("kind") is None and tilt is not None:
        derived["kind"] = "roof_window" if float(tilt) < ROOF_TILT else "window"
    glazing = attributes.get("glazing")
    if glazing in GLAZING:
        u_value, g_value = GLAZING[glazing]
        derived["u_value"] = u_value
        derived["g_value"] = g_value
    if attributes.get("frame_ratio") is None and (
        attributes.get("width_m") and attributes.get("height_m")
    ):
        derived["frame_ratio"] = DEFAULT_FRAME_RATIO
    derived["openable"] = attributes.get("opening") not in ("fixed",)
    return derived


def _window_similar(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    if a.get("azimuth") is None or b.get("azimuth") is None:
        return True
    if angle_difference(float(a["azimuth"]), float(b["azimuth"])) > SAME_AZIMUTH:
        return False
    tilt_a, tilt_b = a.get("tilt"), b.get("tilt")
    return tilt_a is None or tilt_b is None or abs(tilt_a - tilt_b) <= SAME_TILT


def _same_kind(key: str) -> Similar:
    def similar(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
        return a.get(key) is None or b.get(key) is None or a.get(key) == b.get(key)

    return similar


CONTACT_CLASSES = ("window", "door", "opening")
SHADING_CLASSES = ("shutter", "blind", "shade", "awning", "curtain")
# Roles of the sensors of a window
CONTACT_ROLES = (
    "contacts_open",
    "contacts_sash_open",
    "contacts_sash_tilted",
    "contacts_combined",
)

WINDOW = PropertyType(
    key="window",
    version=1,
    cardinality=CARDINALITY_MULTIPLE,
    scopes=(SCOPE_ROOM,),
    icon="mdi:window-closed-variant",
    derive=_window_derive,
    similar=_window_similar,
    fields=(
        FieldSpec("kind", SELECT, options=("window", "door", "roof_window")),
        FieldSpec(
            "azimuth", NUMBER, required=True, min=0, max=359.9, step=0.1, unit="°"
        ),
        FieldSpec("tilt", NUMBER, required=True, default=90.0, min=0, max=90, unit="°"),
        FieldSpec(
            "opening",
            SELECT,
            options=("turn", "tilt", "turn_tilt", "sliding", "fixed", "other"),
        ),
        FieldSpec(
            "glazing",
            SELECT,
            required=True,
            default=_glazing_default,
            options=(*GLAZING, GLAZING_CUSTOM),
        ),
        FieldSpec(
            "u_value",
            NUMBER,
            required_if=("glazing", (GLAZING_CUSTOM,)),
            shown_if=("glazing", (GLAZING_CUSTOM,)),
            min=0.1,
            max=7,
            step=0.01,
            unit="W/(m²·K)",
        ),
        FieldSpec(
            "g_value",
            NUMBER,
            required_if=("glazing", (GLAZING_CUSTOM,)),
            shown_if=("glazing", (GLAZING_CUSTOM,)),
            min=0,
            max=1,
            step=0.01,
        ),
        FieldSpec("width_m", NUMBER, min=0.1, max=20, step=0.01, unit="m"),
        FieldSpec("height_m", NUMBER, min=0.1, max=20, step=0.01, unit="m"),
        FieldSpec("sill_height_m", NUMBER, min=0, max=20, step=0.01, unit="m"),
        FieldSpec("frame_ratio", NUMBER, min=0, max=1, step=0.01),
        FieldSpec("sun", BOOL, default=True),
        # Sensors by what they report
        FieldSpec(
            "contacts_open",
            ENTITIES,
            domains=("binary_sensor",),
            device_classes=CONTACT_CLASSES,
            identity=True,
        ),
        FieldSpec(
            "contacts_sash_open",
            ENTITIES,
            domains=("binary_sensor",),
            identity=True,
        ),
        FieldSpec(
            "contacts_sash_tilted",
            ENTITIES,
            domains=("binary_sensor",),
            identity=True,
        ),
        # One sensor for open, tilted and closed, e.g. a window handle
        FieldSpec(
            "contacts_combined",
            ENTITIES,
            domains=("sensor", "binary_sensor"),
            identity=True,
        ),
        # Motors that open the window itself (cover with device class window)
        FieldSpec(
            "actuators",
            ENTITIES,
            domains=("cover",),
            device_classes=("window",),
            identity=True,
        ),
    ),
)

SHADING = PropertyType(
    key="shading",
    version=1,
    cardinality=CARDINALITY_MULTIPLE,
    scopes=(SCOPE_ROOM,),
    icon="mdi:window-shutter",
    similar=_same_kind("kind"),
    fields=(
        FieldSpec(
            "kind",
            SELECT,
            required=True,
            default="roller_shutter",
            options=(
                "roller_shutter",
                "venetian_blind",
                "raffstore",
                "roller_blind",
                "pleated_blind",
                "awning",
                "vertical_awning",
                "curtain",
                "shutters",
                "other",
            ),
        ),
        FieldSpec("mounting", SELECT, options=("external", "internal", "integrated")),
        FieldSpec(
            "cover_entity",
            ENTITY,
            domains=("cover",),
            identity=True,
        ),
        # The windows this blind covers, one or more
        FieldSpec("window_ids", ELEMENTS, element_type="window"),
        # Share of the sun let through when closed (Fc), 0-1
        FieldSpec("shading_factor", NUMBER, min=0, max=1, step=0.01),
    ),
)

EMITTERS = (
    "underfloor",
    "radiator",
    "ceiling",
    "wall",
    "infrared",
    "fan_coil",
    "split",
    "air",
    "stove",
    "other",
)
# How fast a room reacts to an emitter
RESPONSE_OF_EMITTER = {
    "underfloor": "slow",
    "ceiling": "slow",
    "wall": "slow",
    "stove": "medium",
    "radiator": "medium",
    "infrared": "fast",
    "fan_coil": "fast",
    "split": "fast",
    "air": "fast",
}


def _climate_derive(attributes: Mapping[str, Any]) -> dict[str, Any]:
    if attributes.get("response") is None and (
        response := RESPONSE_OF_EMITTER.get(attributes.get("emitter") or "")
    ):
        return {"response": response}
    return {}


CLIMATE = PropertyType(
    key="climate",
    version=1,
    cardinality=CARDINALITY_MULTIPLE,
    scopes=(SCOPE_ROOM, SCOPE_GROUP, SCOPE_CENTRAL),
    icon="mdi:radiator",
    derive=_climate_derive,
    similar=_same_kind("emitter"),
    fields=(
        # Required in a room; a generator for the house needs none
        FieldSpec("emitter", SELECT, options=EMITTERS),
        FieldSpec(
            "generator",
            SELECT,
            options=(
                "heat_pump_air",
                "heat_pump_air_air",
                "heat_pump_ground",
                "heat_pump_water",
                "gas",
                "oil",
                "pellet",
                "wood",
                "district",
                "electric",
                "solar_thermal",
                "chp",
                "hybrid",
                "other",
            ),
        ),
        FieldSpec(
            "function", SELECT, required=True, default="heat", options=("heat", "cool", "both")
        ),
        FieldSpec("climate_entity", ENTITY, domains=("climate",), identity=True),
        FieldSpec("mode_entity", ENTITY, domains=("select", "input_select", "switch", "input_boolean", "climate")),
        FieldSpec("response", SELECT, options=("slow", "medium", "fast")),
        FieldSpec("power_kw", NUMBER, min=0, max=1000, step=0.1, unit="kW"),
    ),
)

VENTILATION = PropertyType(
    key="ventilation",
    version=1,
    cardinality=CARDINALITY_MULTIPLE,
    scopes=(SCOPE_ROOM, SCOPE_GROUP, SCOPE_CENTRAL),
    icon="mdi:fan",
    similar=_same_kind("system"),
    fields=(
        FieldSpec(
            "system",
            SELECT,
            required=True,
            options=(
                "central",
                "decentral_pushpull",
                "decentral_continuous",
                "exhaust",
                "supply",
                "other",
            ),
        ),
        FieldSpec("air_role", SELECT, options=("supply", "extract", "overflow", "both")),
        # Push-pull units of one pair: same phase runs together
        FieldSpec(
            "phase",
            SELECT,
            options=("a", "b"),
            shown_if=("system", ("decentral_pushpull",)),
        ),
        FieldSpec("fan_entity", ENTITY, domains=("fan", "select", "number", "switch", "climate"), identity=True),
        FieldSpec("mode_entity", ENTITY, domains=("select", "input_select", "fan")),
        # Where the unit shows what it does and measures (added in 0.2.0)
        FieldSpec("state_entity", ENTITY, domains=("sensor", "select", "input_select")),
        FieldSpec("strength_entity", ENTITY, domains=("sensor", "number")),
        FieldSpec("temperature_entity", ENTITY, domains=("sensor",), device_classes=("temperature",)),
        FieldSpec("humidity_entity", ENTITY, domains=("sensor",), device_classes=("humidity",)),
        FieldSpec("co2_entity", ENTITY, domains=("sensor",), device_classes=("carbon_dioxide",)),
        FieldSpec("heat_recovery_entity", ENTITY, domains=("sensor",)),
        FieldSpec("problem_entity", ENTITY, domains=("binary_sensor",)),
        FieldSpec("room_logic_entity", ENTITY, domains=("sensor",)),
        FieldSpec("heat_recovery", BOOL),
        FieldSpec(
            "heat_recovery_efficiency",
            NUMBER,
            min=0,
            max=100,
            unit="%",
            shown_if=("heat_recovery", (True,)),
        ),
        FieldSpec("moisture_recovery", BOOL),
        FieldSpec("airflow_m3h", NUMBER, min=0, max=10000, unit="m³/h"),
        FieldSpec("airflow_max_m3h", NUMBER, min=0, max=10000, unit="m³/h"),
    ),
)

ROOM = PropertyType(
    key="room",
    version=1,
    cardinality=CARDINALITY_SINGLE,
    scopes=(SCOPE_ROOM,),
    icon="mdi:floor-plan",
    fields=(
        FieldSpec(
            "usage",
            SELECT,
            options=(
                "living",
                "dining",
                "kitchen",
                "bedroom",
                "children",
                "bath",
                "toilet",
                "office",
                "hallway",
                "stairs",
                "storage",
                "utility",
                "technical",
                "basement",
                "garage",
                "other",
            ),
        ),
        FieldSpec("floor_area_m2", NUMBER, min=0, max=1000, step=0.1, unit="m²"),
        FieldSpec("ceiling_height_m", NUMBER, min=1, max=20, step=0.01, unit="m"),
        FieldSpec(
            "conditioned",
            SELECT,
            default="heated",
            options=("heated", "temperate", "unheated"),
        ),
    ),
)

CONNECTION = PropertyType(
    key="connection",
    version=1,
    cardinality=CARDINALITY_MULTIPLE,
    scopes=(SCOPE_GROUP,),
    min_areas=2,
    icon="mdi:door-open",
    fields=(
        FieldSpec(
            "kind", SELECT, required=True, default="door", options=("open", "door", "overflow")
        ),
        FieldSpec(
            "contacts",
            ENTITIES,
            domains=("binary_sensor",),
            identity=True,
        ),
    ),
)

AIR_TREATMENT = PropertyType(
    key="air_treatment",
    version=1,
    cardinality=CARDINALITY_MULTIPLE,
    scopes=(SCOPE_ROOM, SCOPE_GROUP),
    icon="mdi:air-humidifier",
    similar=_same_kind("device"),
    fields=(
        FieldSpec(
            "device",
            SELECT,
            required=True,
            options=("dehumidifier", "humidifier", "purifier", "other"),
        ),
        FieldSpec(
            "entity",
            ENTITY,
            domains=("humidifier", "fan", "switch", "climate"),
            identity=True,
        ),
        FieldSpec("capacity_l_day", NUMBER, min=0, max=500, unit="l/d"),
        FieldSpec("airflow_m3h", NUMBER, min=0, max=10000, unit="m³/h"),
    ),
)

BUILTIN_TYPES: dict[str, PropertyType] = {
    t.key: t
    for t in (WINDOW, SHADING, CLIMATE, VENTILATION, ROOM, CONNECTION, AIR_TREATMENT)
}

# Required in a room, but not for a generator of the house
SCOPE_REQUIRED = {("climate", "emitter"): (SCOPE_ROOM,)}


def slug(text: str) -> str:
    """Return a key made of a name."""
    value = text.casefold()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        value = value.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_") or "field"


def custom_type(definition: Mapping[str, Any]) -> PropertyType:
    """Return an own type from its stored definition."""
    fields: list[FieldSpec] = []
    for item in definition.get("fields", []):
        kind = item.get("kind", TEXT)
        if kind not in CUSTOM_FIELD_KINDS or (kind == ELEMENTS and not item.get("element_type")):
            continue
        fields.append(
            FieldSpec(
                key=item["key"],
                kind=kind,
                required=bool(item.get("required")),
                unit=item.get("unit") or None,
                options=tuple(item.get("options", ())),
                domains=tuple(item.get("domains", ())),
                label=item.get("label") or item["key"],
                element_type=item.get("element_type") if kind == ELEMENTS else None,
            )
        )
    scopes = tuple(s for s in definition.get("scopes", [SCOPE_ROOM]) if s in (SCOPE_ROOM, SCOPE_GROUP, SCOPE_CENTRAL))
    return PropertyType(
        key=definition["key"],
        version=1,
        cardinality=definition.get("cardinality", CARDINALITY_MULTIPLE),
        scopes=scopes or (SCOPE_ROOM,),
        fields=tuple(fields),
        builtin=False,
        name=definition.get("name") or definition["key"],
        icon=definition.get("icon") or "mdi:tag-outline",
    )


def all_types(options: Mapping[str, Any]) -> dict[str, PropertyType]:
    """Return the built-in and own types, enabled or not."""
    types = dict(BUILTIN_TYPES)
    for definition in options.get("custom_types", []):
        if str(definition.get("key", "")).startswith(CUSTOM_PREFIX):
            types[definition["key"]] = custom_type(definition)
    return types


def enabled_types(options: Mapping[str, Any]) -> dict[str, PropertyType]:
    """Return the types switched on in the options."""
    types = all_types(options)
    enabled = options.get("enabled_types")
    if enabled is None:
        return types
    return {k: t for k, t in types.items() if k in enabled}


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def clean_value(spec: FieldSpec, value: Any) -> Any:
    """Return a value in its stored form, None if it is empty or invalid."""
    if value is None or value == "" or value == []:
        return None
    match spec.kind:
        case "number":
            number = _number(value)
            if number is None:
                return None
            if spec.key == "azimuth":
                number %= 360
            if spec.min is not None and number < spec.min:
                return None
            if spec.max is not None and number > spec.max:
                return None
            return number
        case "bool":
            return bool(value)
        case "select":
            value = str(value)
            return value if not spec.options or value in spec.options else None
        case "entity":
            return str(value)
        case "entities" | "elements":
            if isinstance(value, str):
                value = [value]
            return sorted({str(v) for v in value if v}) or None
        case _:
            return str(value)


def clean_attributes(
    ptype: PropertyType, attributes: Mapping[str, Any]
) -> dict[str, Any]:
    """Return only known fields with valid values."""
    cleaned: dict[str, Any] = {}
    for spec in ptype.fields:
        value = clean_value(spec, attributes.get(spec.key))
        if value is not None:
            cleaned[spec.key] = value
    return cleaned


def missing_fields(
    ptype: PropertyType, scope: str, attributes: Mapping[str, Any]
) -> list[str]:
    """Return the required fields without a value or a default."""
    missing = [
        spec.key
        for spec in ptype.fields
        if attributes.get(spec.key) is None
        and spec.default is None
        and (
            spec.is_required(attributes)
            or scope in SCOPE_REQUIRED.get((ptype.key, spec.key), ())
        )
    ]
    return missing


def resolved(
    ptype: PropertyType, attributes: Mapping[str, Any], options: Mapping[str, Any]
) -> dict[str, Any]:
    """Return the attributes with defaults and derived values filled in."""
    values = {spec.key: attributes.get(spec.key) for spec in ptype.fields}
    for spec in ptype.fields:
        if values[spec.key] is None:
            values[spec.key] = spec.default_value(options, ptype.key)
    if ptype.derive is not None:
        for key, value in ptype.derive(values).items():
            if values.get(key) is None or key in ("u_value", "g_value", "openable"):
                values[key] = value
    return values


def field_keys(types: Iterable[PropertyType]) -> set[str]:
    """Return every field key of the types."""
    return {spec.key for t in types for spec in t.fields}
