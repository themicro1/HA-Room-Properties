"""Asking for properties by name: "all windows of the bath with direction and tilt".

The names are the contract, not the Python classes: a consumer names the
values it wants and gets them back under the names it used. Names are looked
up in this order:

1. the field names of the API (window: azimuth, tilt, covers, ...),
2. the "also called" table below (direction, Himmelsrichtung, Rollladen, ...),
3. names other integrations registered at runtime (register_aliases).

A name that is known nowhere is no error: its value is UNKNOWN and the name is
listed in the result's ``unknown``. A known value that nobody entered is None
and listed in ``missing``. An unknown type or element gives an empty result.
A field that is renamed keeps its old name here as an alias, so asking by name
keeps working across versions.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final, Self

from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN

DATA_ALIASES: Final = f"{DOMAIN}_aliases"


class _Unknown:
    """The value of a name nobody knows. Falsy, equal only to itself."""

    _instance: _Unknown | None = None

    def __new__(cls) -> Self:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "UNKNOWN"


UNKNOWN: Final = _Unknown()

# Names of the types, as people and other integrations may call them.
TYPE_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "window": ("fenster", "windows", "dachfenster", "roof_window", "fenstertuer", "window_door"),
    "shading": ("behang", "rollladen", "rolladen", "jalousie", "raffstore", "markise", "blind", "blinds",
                "shutter", "shutters", "shade", "awning", "sonnenschutz", "beschattung"),
    "climate": ("heizung", "heating", "kuehlung", "cooling", "heizen_kuehlen", "heating_cooling", "hvac"),
    "ventilation": ("lueftung", "luefter", "fan", "ventilator", "air", "kwl", "lueftungsanlage"),
    "room": ("raum", "raumdaten", "room_data", "zimmer"),
    "connection": ("verbindung", "nachbar", "neighbour", "neighbor", "adjacency"),
    "air_treatment": ("luftbehandlung", "luftreiniger", "air_purifier", "entfeuchter", "dehumidifier",
                      "befeuchter", "humidifier"),
}

# The "also called" table: other names of the same value, per type.
FIELD_ALIASES: Final[dict[str, dict[str, tuple[str, ...]]]] = {
    "*": {
        "name": ("bezeichnung",),
        "title": ("titel", "label"),
        "notes": ("notizen", "notiz", "comment", "kommentar"),
        "area_id": ("bereich", "raum", "room", "area"),
        "area_ids": ("bereiche", "raeume", "rooms", "areas"),
        "floor_ids": ("stockwerke", "etagen", "floors"),
        "complete": ("vollstaendig",),
    },
    "window": {
        "azimuth": ("himmelsrichtung", "richtung", "ausrichtung", "direction", "orientation", "bearing", "heading"),
        "tilt": ("neigung", "inclination", "slope", "pitch", "dachneigung"),
        "kind": ("art", "typ", "window_kind"),
        "opening": ("oeffnungsart", "opening_kind", "oeffnung"),
        "glazing": ("verglasung", "glass"),
        "u_value": ("u_wert", "uw", "uw_wert", "u"),
        "g_value": ("g_wert", "g", "shgc"),
        "width_m": ("breite", "width"),
        "height_m": ("hoehe", "height"),
        "sill_height_m": ("bruestungshoehe", "sill_height", "parapet"),
        "frame_ratio": ("rahmenanteil",),
        "sun": ("sonne", "besonnt", "sunlit"),
        "contacts": ("sensoren", "fensterkontakte", "sensors", "all_contacts"),
        "contacts_open": ("oeffnungskontakt", "oeffnungskontakte", "oeffnungsmelder", "aufzumelder", "auf_zu_melder",
                          "fensterkontakt", "kontakt", "contact", "open_contact", "opening_contact", "window_contact",
                          "window_sensor", "open_sensor"),
        "contacts_sash_open": ("fluegel_offen", "fluegelkontakt", "sash_contact", "sash_open"),
        "contacts_sash_tilted": ("kippsensor", "kippkontakt", "kippmelder", "gekippt", "tilt_sensor",
                                 "tilt_contact", "tilted_sensor", "sash_tilted"),
        "contacts_combined": ("kombisensor", "drehgriff", "griffsensor", "handle_sensor", "combined_sensor",
                              "three_state_sensor"),
        "actuators": ("antrieb", "antriebe", "fensterantrieb", "fenstermotor", "motor", "actuator", "opener"),
        "covers": ("rollladen", "rolladen", "behang", "jalousie", "raffstore", "beschattung", "shutter", "shutters",
                   "blind", "blinds", "cover", "cover_entities"),
        "shading_ids": ("behang_ids", "shading", "blind_ids"),
        "area_m2": ("flaeche", "fensterflaeche", "area_size", "size_m2"),
        "glass_area_m2": ("glasflaeche", "glass_area"),
        "openable": ("oeffenbar", "can_open"),
    },
    "shading": {
        "kind": ("art", "typ", "shading_kind"),
        "mounting": ("montage", "einbau"),
        "cover_entity": ("entitaet", "entity", "cover", "antrieb", "motor", "rollladen", "rolladen"),
        "window_ids": ("fenster", "windows", "fenster_ids"),
        "shading_factor": ("abminderungsfaktor", "fc", "fc_wert", "reduction_factor"),
    },
    "climate": {
        "emitter": ("waermeuebergabe", "heizkoerper", "heizflaeche", "heating_type", "heizungsart", "radiator"),
        "generator": ("waermeerzeuger", "erzeuger", "source", "heat_source"),
        "function": ("funktion", "heizen_oder_kuehlen", "mode"),
        "climate_entity": ("thermostat", "climate", "regler", "wandthermostat"),
        "mode_entity": ("modus", "betriebsart"),
        "response": ("traegheit", "reaktion", "inertia"),
        "power_kw": ("leistung", "heizleistung", "power"),
        "heats": ("heizt", "can_heat"),
        "cools": ("kuehlt", "can_cool"),
    },
    "ventilation": {
        "system": ("system", "anlage", "art"),
        "air_role": ("luftrolle", "zuluft_abluft", "role"),
        "phase": ("phase", "gruppe"),
        "fan_entity": ("luefter", "ventilator", "fan", "entity"),
        "mode_entity": ("modus", "betriebsart"),
        "heat_recovery": ("waermerueckgewinnung", "wrg", "hrv"),
        "heat_recovery_efficiency": ("wrg_grad", "rueckwaermezahl", "efficiency"),
        "moisture_recovery": ("feuchterueckgewinnung", "erv"),
        "airflow_m3h": ("volumenstrom", "luftmenge", "airflow"),
        "airflow_max_m3h": ("max_volumenstrom", "max_airflow"),
        "state_entity": ("zustand", "status", "state"),
        "strength_entity": ("staerke", "luefterstaerke", "strength", "speed"),
        "temperature_entity": ("raumtemperatur", "temperatur", "temperature", "room_temperature"),
        "humidity_entity": ("raumfeuchte", "luftfeuchte", "feuchte", "humidity", "room_humidity"),
        "co2_entity": ("co2",),
        "heat_recovery_entity": ("wrg_messung", "wrg_gemessen", "heat_recovery_measured"),
        "problem_entity": ("stoerung", "fehler", "luefterfehler", "problem", "fault"),
        "room_logic_entity": ("raumlogik", "room_logic"),
    },
}

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def normalize(name: str) -> str:
    """Return a name as looked up: lower case, umlauts spelled out, "_" between words."""
    text = str(name).strip().casefold().translate(_UMLAUTS)
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


@callback
def register_aliases(
    hass: HomeAssistant, element_type: str, aliases: Mapping[str, str], *, source: str | None = None
) -> None:
    """Let an integration add its own names: {"its name": "field name of the API"}.

    Registered names win over the built-in table, never over field names.
    Call it again after a restart; nothing is stored.
    """
    table: dict[str, dict[str, str]] = hass.data.setdefault(DATA_ALIASES, {})
    own = table.setdefault(normalize(resolve_type(hass, element_type) or element_type), {})
    for alias, target in aliases.items():
        own[normalize(alias)] = normalize(target)


@callback
def resolve_type(hass: HomeAssistant | None, name: str) -> str | None:
    """Return the key of a type by any of its names, or None."""
    key = normalize(name)
    if key in TYPE_ALIASES:
        return key
    for type_key, aliases in TYPE_ALIASES.items():
        if key in aliases:
            return type_key
    if hass is not None:
        from .views import hub_of as _hub

        hub = _hub(hass)
        if hub is not None:
            for ptype in hub.types.values():
                if key in (ptype.key, normalize(ptype.name or "")):
                    return ptype.key
    return None


def resolve_field(hass: HomeAssistant | None, type_key: str, name: str, known: Iterable[str]) -> str | None:
    """Return the field an asked name means, or None if nobody knows it."""
    known = set(known)
    key = normalize(name)
    if key in known:
        return key
    own = (hass.data.get(DATA_ALIASES, {}).get(type_key, {}) if hass is not None else {})
    if (target := own.get(key)) in known:
        return target
    for table in (FIELD_ALIASES.get(type_key, {}), FIELD_ALIASES["*"]):
        for target, aliases in table.items():
            if key in aliases and target in known:
                return target
    return None


@dataclass(frozen=True, slots=True)
class Result:
    """One element, with the values asked for under the names asked with."""

    id: str
    type: str
    title: str
    area_ids: tuple[str, ...]
    values: Mapping[str, Any]
    # Names asked for that nobody knows: their value is UNKNOWN
    unknown: tuple[str, ...] = ()
    # Names known, but nothing entered: their value is None
    missing: tuple[str, ...] = ()
    # Asked name -> field name of the API, for names that were aliases
    resolved: Mapping[str, str] = field(default_factory=dict)

    def get(self, name: str, default: Any = None) -> Any:
        """Return a value by the name asked with; UNKNOWN stays UNKNOWN."""
        return self.values.get(name, default)

    def __getitem__(self, name: str) -> Any:
        return self.values.get(name, UNKNOWN)

    def known(self, name: str) -> bool:
        """Return if a name asked for is known."""
        return name in self.values and name not in self.unknown

    def as_dict(self) -> dict[str, Any]:
        """Return plain data; an unknown value becomes None (see "unknown")."""
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "area_ids": list(self.area_ids),
            "values": {k: (None if v is UNKNOWN else _plain(v)) for k, v in self.values.items()},
            "unknown": list(self.unknown),
            "missing": list(self.missing),
            "resolved": dict(self.resolved),
        }


def _plain(value: Any) -> Any:
    if isinstance(value, tuple):
        return list(value)
    return value


def _known_values(hub: Any, element: Any) -> dict[str, Any]:
    """Return every value of an element by its API name, derived ones too."""
    from . import views

    typed = views.VIEWS.get(element.type, views._element)(hub, element)
    values = typed.as_dict()
    attributes = values.pop("attributes", None)
    if isinstance(attributes, Mapping):
        for key, value in attributes.items():
            values.setdefault(key, value)
    # Every field of the type, also those not set yet
    ptype = hub.types.get(element.type)
    if ptype is not None:
        for spec in ptype.fields:
            values.setdefault(spec.key, None)
    for prop in ("area_m2", "glass_area_m2", "heats", "cools"):
        if hasattr(type(typed), prop):
            values[prop] = getattr(typed, prop)
    values.setdefault("area_ids", tuple(hub.areas_of(element)))
    return values


def build(hass: HomeAssistant | None, hub: Any, element: Any, names: Iterable[str] | None) -> Result:
    """Return one element with the values asked for (all when names is None)."""
    known = _known_values(hub, element)
    values: dict[str, Any] = {}
    unknown: list[str] = []
    missing: list[str] = []
    resolved: dict[str, str] = {}
    for name in (list(known) if names is None else names):
        target = resolve_field(hass, element.type, name, known)
        if target is None:
            values[name] = UNKNOWN
            unknown.append(name)
            continue
        if target != name:
            resolved[name] = target
        value = known[target]
        values[name] = value
        if value is None or value == () or value == []:
            missing.append(name)
    return Result(
        id=element.id,
        type=element.type,
        title=hub.title(element),
        area_ids=tuple(hub.areas_of(element)),
        values=values,
        unknown=tuple(unknown),
        missing=tuple(missing),
        resolved=resolved,
    )


def query(
    hass: HomeAssistant,
    element_type: str | None = None,
    fields: Iterable[str] | None = None,
    *,
    area_id: str | None = None,
    element_id: str | None = None,
    include_shared: bool = True,
) -> list[Result]:
    """Return elements with the values asked for by name. Never raises for unknown names."""
    from .views import hub_of as _hub

    if (hub := _hub(hass)) is None:
        return []
    names = None if fields is None else ([fields] if isinstance(fields, str) else list(fields))
    if element_id is not None:
        element = hub.get(element_id)
        if element is None or element.type not in hub.types:
            return []
        return [build(hass, hub, element, names)]
    type_key = None
    if element_type is not None:
        type_key = resolve_type(hass, element_type)
        if type_key is None or type_key not in hub.types:
            return []
    return [build(hass, hub, e, names) for e in hub.query(type_key, area_id, include_shared=include_shared)]


def get_value(hass: HomeAssistant, element_id: str, name: str) -> Any:
    """Return one value of one element by name: UNKNOWN if the element or name is unknown."""
    found = query(hass, fields=[name], element_id=element_id)
    return found[0][name] if found else UNKNOWN


def aliases_view(hass: HomeAssistant | None) -> dict[str, Any]:
    """Return the "also called" table, the registered names included."""
    own = hass.data.get(DATA_ALIASES, {}) if hass is not None else {}
    return {
        "types": {k: list(v) for k, v in TYPE_ALIASES.items()},
        "fields": {t: {k: list(v) for k, v in table.items()} for t, table in FIELD_ALIASES.items()},
        "registered": {t: dict(table) for t, table in own.items()},
    }
