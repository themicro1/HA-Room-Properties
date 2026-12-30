/*
 * Room properties: the panel in the side bar and the room card for dashboards.
 *
 * One file, no build step. Both use the same pieces:
 * - RpData: talks to Home Assistant (WebSocket commands ha_room_properties/panel/...)
 * - rp-room: the properties of one room, with "Edit" for admins
 * - rp-editor: the form of one element, drawn with Home Assistant's ha-form
 * The panel adds the list of rooms, the suggestions and the ignore list.
 * Texts in German and English; everything the integration stores is English.
 */

const DOMAIN = "ha_room_properties";
const LIST_URL = "https://github.com/themicro1/HA-Room-Properties/blob/main/docs/PROPERTIES.md";

const STRINGS = {
  de: {
    title: "Raumeigenschaften",
    suggestions: "Vorschläge",
    check: "Vorschläge prüfen",
    incomplete: "Fehlende Angaben",
    house: "Haus und Gruppen",
    houseHint: "Was für mehrere Räume oder das ganze Haus gilt.",
    noArea: "Ohne Bereich",
    noFloor: "Weitere Bereiche",
    edit: "Bearbeiten",
    done: "Fertig",
    add: "Hinzufügen",
    save: "Speichern",
    cancel: "Abbrechen",
    delete: "Löschen",
    deleteAsk: "Wirklich löschen? Die Quellen schlagen es danach nicht wieder vor.",
    nothing: "Noch nichts eingetragen.",
    missing: "Fehlt",
    shared: "gilt für mehrere Räume",
    central: "ganzes Haus",
    source: "Herkunft",
    yours: "Deine Eingaben haben Vorrang vor den Quellen.",
    scope: "Geltungsbereich",
    takeAll: "Alles Eindeutige übernehmen",
    takeAllHint: "Übernimmt neue Elemente und eindeutige Doppelte. Vermutetes, unklare Doppelte und andere Werte bleiben zum Entscheiden.",
    take: "Übernehmen",
    mergeWith: "Zusammenführen mit",
    separate: "Getrennt übernehmen",
    ignore: "Ignorieren",
    keep: "Eigenen Wert behalten",
    kindNew: "Neu",
    kindSame: "Dasselbe Element?",
    kindSameClear: "Wohl dasselbe Element",
    kindConflict: "Anderer Wert",
    kindGuess: "Nur vermutet",
    sameHint: "Nichts verbindet die beiden sicher (kein gemeinsamer Sensor oder Antrieb).",
    clearHint: "Im Bereich gibt es nur diese beiden.",
    areaUnsure: "In welchem Bereich?",
    now: "jetzt",
    proposed: "vorgeschlagen",
    noSuggestions: "Keine offenen Vorschläge.",
    rescan: "Neu einlesen",
    ignored: "Ignoriert",
    allow: "Wieder zulassen",
    noIgnored: "Nichts ignoriert.",
    allIncomplete: "Alles vollständig.",
    loadError: "Raumeigenschaften ist nicht eingerichtet oder nicht geladen.",
    errors: {
      fields_missing: "Bitte die zusätzlichen Pflichtfelder ausfüllen.",
      areas_needed: "Bitte genug Bereiche oder Stockwerke wählen.",
      already_defined: "Dieser Bereich hat diese Eigenschaft schon.",
      outdated: "Der Vorschlag ist nicht mehr offen.",
      name_needed: "Bitte einen Namen angeben.",
      label_needed: "Jedes Feld braucht eine Bezeichnung.",
      field_exists: "Zwei Felder heißen gleich.",
      options_needed: "Ein Auswahlfeld braucht Auswahlwerte.",
      unknown_type: "Diese Eigenschaft gibt es nicht (mehr).",
      element_type_needed: "Eine Verknüpfung braucht die Eigenschaft, mit der sie verknüpft.",
    },
    cardArea: "Bereich",
    cardTypes: "Nur diese Eigenschaften (leer = alle)",
    yes: "ja",
    no: "nein",
    elements: "Elemente",
    list: "Liste der Eigenschaften und Werte",
    properties: "Eigenschaften",
    propertiesHint: "Mit Häkchen in Gebrauch. Abgewählte Eigenschaften behalten ihre Daten, werden aber nicht angezeigt, eingelesen oder weitergegeben.",
    builtin: "eingebaut",
    own: "eigene",
    fieldsN: (n) => `${n} ${n === 1 ? "Feld" : "Felder"}`,
    elementsN: (n) => `${n} ${n === 1 ? "Element" : "Elemente"}`,
    addOwn: "Eigene Eigenschaft",
    deleteType: "Eigene Eigenschaft löschen? Ihre Elemente bleiben gespeichert, werden aber nicht mehr angezeigt.",
    fieldsAndDefaults: "Felder und Vorgaben",
    builtinFieldsHint: "Die Felder eingebauter Eigenschaften sind fest. Eine Vorgabe gilt, solange bei einem Element nichts eingetragen ist.",
    ownFieldsHint: "Eine Vorgabe gilt, solange bei einem Element nichts eingetragen ist.",
    defaults: "Vorgaben",
    defaultOf: (label) => `Vorgabe: ${label}`,
    builtinDefault: (v) => `Ohne eigene Vorgabe: ${v}`,
    noDefault: "keine",
    requiredShort: "Pflicht",
    allowedShort: "erlaubt",
    entitiesShort: "Entitäten",
    close: "Schließen",
    defaultGlazing: "Standard-Verglasung",
    sourcesHint: "Welche Integrationen gelesen werden und ob Eindeutiges ohne Nachfrage übernommen wird, stellst du bei der Integration ein:",
    sourcesLink: "Raumeigenschaften › Konfigurieren",
    saved: "Gespeichert.",
    typeName: "Name",
    cardinality: "Wie oft je Bereich",
    scopes: "Mögliche Geltungsbereiche",
    typeIcon: "Symbol",
    fieldsTitle: "Felder",
    fieldLabel: "Bezeichnung",
    fieldKind: "Art",
    fieldRequired: "Pflichtfeld",
    fieldUnit: "Einheit",
    fieldOptions: "Auswahlwerte (mit Komma)",
    fieldDomains: "Domains der Entitäten (mit Komma, z. B. sensor)",
    fieldElementType: "Verknüpft mit Elementen der Eigenschaft",
    linksHint: "Verknüpfungen lassen sich an beiden Enden pflegen; gespeichert wird beim jeweils anderen Element mit.",
    addField: "Feld hinzufügen",
    removeField: "Feld entfernen",
    newType: "Neue eigene Eigenschaft",
    ownHint: "Eigene Eigenschaft: gleiche Namen und Einheiten wie in der Liste helfen anderen Integrationen.",
  },
  en: {
    title: "Room properties",
    suggestions: "Suggestions",
    check: "Check suggestions",
    incomplete: "Missing values",
    house: "House and groups",
    houseHint: "What applies to several rooms or the whole house.",
    noArea: "No area",
    noFloor: "Other areas",
    edit: "Edit",
    done: "Done",
    add: "Add",
    save: "Save",
    cancel: "Cancel",
    delete: "Delete",
    deleteAsk: "Really delete? The sources will not suggest it again.",
    nothing: "Nothing entered yet.",
    missing: "Missing",
    shared: "for several rooms",
    central: "whole house",
    source: "Source",
    yours: "What you enter wins over the sources.",
    scope: "Scope",
    takeAll: "Take everything clear",
    takeAllHint: "Takes new elements and clear duplicates. Guesses, unclear duplicates and other values are left to decide.",
    take: "Take",
    mergeWith: "Merge with",
    separate: "Take separately",
    ignore: "Ignore",
    keep: "Keep own value",
    kindNew: "New",
    kindSame: "The same element?",
    kindSameClear: "Probably the same element",
    kindConflict: "Other value",
    kindGuess: "Only a guess",
    sameHint: "Nothing links the two for sure (no shared sensor or motor).",
    clearHint: "The area holds only these two.",
    areaUnsure: "In which area?",
    now: "now",
    proposed: "suggested",
    noSuggestions: "No open suggestions.",
    rescan: "Read again",
    ignored: "Ignored",
    allow: "Allow again",
    noIgnored: "Nothing ignored.",
    allIncomplete: "Everything complete.",
    loadError: "Room properties is not set up or not loaded.",
    errors: {
      fields_missing: "Please fill in the additional required fields.",
      areas_needed: "Please choose enough areas or floors.",
      already_defined: "This area has this property already.",
      outdated: "The suggestion is no longer open.",
      name_needed: "Please give a name.",
      label_needed: "Every field needs a label.",
      field_exists: "Two fields have the same name.",
      options_needed: "A choice field needs choices.",
      unknown_type: "This property does not exist (any more).",
      element_type_needed: "A link needs the property it links to.",
    },
    cardArea: "Area",
    cardTypes: "Only these properties (empty = all)",
    yes: "yes",
    no: "no",
    elements: "elements",
    list: "List of properties and values",
    properties: "Properties",
    propertiesHint: "Ticked ones are in use. Properties switched off keep their data but are not shown, read or passed on.",
    builtin: "built in",
    own: "own",
    fieldsN: (n) => `${n} ${n === 1 ? "field" : "fields"}`,
    elementsN: (n) => `${n} ${n === 1 ? "element" : "elements"}`,
    addOwn: "Own property",
    deleteType: "Delete this own property? Its elements stay stored but are no longer shown.",
    fieldsAndDefaults: "Fields and defaults",
    builtinFieldsHint: "The fields of built-in properties are fixed. A default applies as long as nothing is entered at an element.",
    ownFieldsHint: "A default applies as long as nothing is entered at an element.",
    defaults: "Defaults",
    defaultOf: (label) => `Default: ${label}`,
    builtinDefault: (v) => `Without own default: ${v}`,
    noDefault: "none",
    requiredShort: "required",
    allowedShort: "allowed",
    entitiesShort: "entities",
    close: "Close",
    defaultGlazing: "Default glazing",
    sourcesHint: "Which integrations are read and whether clear findings are taken without asking is set at the integration:",
    sourcesLink: "Room properties › Configure",
    saved: "Saved.",
    typeName: "Name",
    cardinality: "How often per area",
    scopes: "Possible scopes",
    typeIcon: "Icon",
    fieldsTitle: "Fields",
    fieldLabel: "Label",
    fieldKind: "Kind",
    fieldRequired: "Required",
    fieldUnit: "Unit",
    fieldOptions: "Choices (comma separated)",
    fieldDomains: "Domains of the entities (comma separated, e.g. sensor)",
    fieldElementType: "Linked to elements of the property",
    linksHint: "Links can be kept at both ends; the other element is saved too.",
    addField: "Add field",
    removeField: "Remove field",
    newType: "New own property",
    ownHint: "Own property: names and units as in the list help other integrations.",
  },
};

function t(hass) {
  // Missing German texts fall back to English
  return (hass && String(hass.language || "").startsWith("de")) ? { ...STRINGS.en, ...STRINGS.de } : STRINGS.en;
}

function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function icon(path) {
  return `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="${path}"/></svg>`;
}
const ICON_EDIT = "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z";
const ICON_CLOSE = "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z";
const ICON_PLUS = "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z";

/* Home Assistant loads its form only where it needs it: load it once. */
let formLoading;
async function loadForm() {
  if (customElements.get("ha-form") && customElements.get("ha-selector")) return;
  if (!formLoading) {
    formLoading = (async () => {
      // The editor of a built-in card brings ha-form with it.
      if (window.loadCardHelpers) {
        try {
          const helpers = await window.loadCardHelpers();
          const card = await helpers.createCardElement({ type: "tile", entity: "sun.sun" });
          if (card?.constructor?.getConfigElement) await card.constructor.getConfigElement();
        } catch (err) {
          // Try the other way below.
        }
        if (customElements.get("ha-form")) return;
      }
      await customElements.whenDefined("partial-panel-resolver");
      const resolver = document.createElement("partial-panel-resolver");
      resolver.hass = { panels: [{ url_path: "tmp", component_name: "config" }] };
      resolver._updateRoutes();
      await resolver.routerOptions.routes.tmp.load();
      await customElements.whenDefined("ha-panel-config");
      const config = document.createElement("ha-panel-config");
      await config.routerOptions.routes.automation.load();
    })().catch(() => undefined);
  }
  await formLoading;
}

/* Talks to Home Assistant; shared by everything shown at the same time. */
class RpData {
  static get(hass) {
    if (!RpData.instance) RpData.instance = new RpData();
    RpData.instance.hass = hass;
    return RpData.instance;
  }

  constructor() {
    this.state = null;
    this.listeners = new Set();
    this.loading = null;
    this.unsubscribe = null;
    this.timer = null;
  }

  call(command, data = {}) {
    return this.hass.callWS({ type: `${DOMAIN}/panel/${command}`, ...data });
  }

  listen(callback) {
    this.listeners.add(callback);
    if (this.state) callback(this.state);
    this.load();
    this.subscribe();
    return () => {
      this.listeners.delete(callback);
      if (!this.listeners.size && this.unsubscribe) {
        this.unsubscribe.then((stop) => stop && stop());
        this.unsubscribe = null;
      }
    };
  }

  subscribe() {
    if (this.unsubscribe || !this.hass) return;
    this.unsubscribe = this.hass.connection
      .subscribeMessage(() => this.later(), { type: `${DOMAIN}/subscribe` })
      .catch(() => null);
  }

  later() {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.load(true), 300);
  }

  async load(force = false) {
    if (this.loading && !force) return this.loading;
    this.loading = this.call("state", { language: this.hass.language })
      .then((state) => {
        this.state = this.index(state);
        this.error = null;
      })
      .catch((err) => {
        this.error = err;
      })
      .finally(() => {
        this.loading = null;
        for (const callback of this.listeners) callback(this.state, this.error);
      });
    return this.loading;
  }

  index(state) {
    state.typeMap = Object.fromEntries(state.types.map((type) => [type.key, type]));
    state.byId = Object.fromEntries(state.elements.map((element) => [element.id, element]));
    return state;
  }

  async save(element) {
    const result = await this.call("save", element);
    await this.load(true);
    return result;
  }

  async remove(elementId) {
    await this.call("delete", { element_id: elementId });
    await this.load(true);
  }
}

/* Areas served by an element: its own, its floors, all for the house. */
function servedAreas(hass, element) {
  if (element.scope === "central") return Object.keys(hass.areas || {});
  const areas = new Set(element.area_ids || []);
  for (const floor of element.floor_ids || []) {
    for (const area of Object.values(hass.areas || {})) {
      if (area.floor_id === floor) areas.add(area.area_id);
    }
  }
  return [...areas];
}

function valueText(hass, field, value) {
  if (value === null || value === undefined || value === "") return "";
  const select = field.selector.select;
  if (select) {
    const values = Array.isArray(value) ? value : [value];
    return values.map((v) => (select.options.find((o) => o.value === v) || { label: v }).label).join(", ");
  }
  if (field.selector.entity) {
    const values = Array.isArray(value) ? value : [value];
    return values.map((id) => hass.states[id]?.attributes?.friendly_name || id).join(", ");
  }
  if (field.selector.boolean) return value ? t(hass).yes : t(hass).no;
  const unit = field.selector.number?.unit_of_measurement;
  if (field.name === "azimuth" || field.name === "tilt") return `${value}°`;
  return unit ? `${value} ${unit}` : String(value);
}

const COMPASS = {
  de: ["N", "NO", "O", "SO", "S", "SW", "W", "NW"],
  en: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
};

function direction(hass, azimuth) {
  const names = String(hass.language || "").startsWith("de") ? COMPASS.de : COMPASS.en;
  return `${names[Math.round(((Number(azimuth) % 360) + 360) % 360 / 45) % 8]} ${azimuth}°`;
}

function factText(hass, field, value, text) {
  if (field.name === "azimuth") return direction(hass, value);
  if (field.name === "tilt") return Number(value) === 90 ? "" : `${String(hass.language || "").startsWith("de") ? "Neigung" : "tilt"} ${value}°`;
  return text;
}

/* A few facts of an element for its card. */
function facts(hass, type, element) {
  const shown = [];
  for (const field of type.fields) {
    const value = element.attributes?.[field.name];
    if (value === null || value === undefined || value === "" || (Array.isArray(value) && !value.length)) continue;
    shown.push({ field, text: valueText(hass, field, value) });
  }
  const plain = shown.filter((f) => !f.field.selector.entity);
  const entities = shown.filter((f) => f.field.selector.entity);
  return {
    line: plain.map((f) => factText(hass, f.field, element.attributes[f.field.name], f.text)).filter(Boolean).slice(0, 4).join(" · "),
    entities: entities.map((f) => f.text).join(" · "),
  };
}

const BASE_CSS = `
  :host { display: block; color: var(--primary-text-color); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
  button { font: inherit; cursor: pointer; }
  .btn { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 14px; border-radius: 18px; border: 1px solid var(--primary-color); background: transparent; color: var(--primary-color); font-size: 14px; }
  .btn.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .btn.danger { border-color: var(--error-color); color: var(--error-color); }
  .btn.plain { border-color: transparent; }
  .btn:focus-visible, .card:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .muted { color: var(--secondary-text-color); font-size: 13px; }
  .warn { color: var(--warning-color, #b45309); font-size: 13px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px; }
  .card { display: flex; flex-direction: column; align-items: flex-start; gap: 3px; text-align: left; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--divider-color); background: var(--secondary-background-color, #f6f6f6); color: inherit; min-height: 44px; width: 100%; box-sizing: border-box; }
  .card.incomplete { border-color: var(--warning-color, #e8b45c); }
  .card .name { font-weight: 500; font-size: 15px; }
  .badge { font-size: 11px; border-radius: 8px; padding: 1px 6px; background: var(--divider-color); color: var(--secondary-text-color); }
  section { margin-bottom: 16px; }
  section h3 { display: flex; align-items: center; gap: 8px; margin: 0 0 8px; font-size: 16px; font-weight: 500; }
  section h3 span { flex: 1; }
`;

/* The properties of one room. Admins can edit them in place. */
class RpRoom extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.editing = false;
    this.areaId = null;
    this.types = null;
    this.allowEdit = true;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this.stop) this.stop = RpData.get(hass).listen((state, error) => { this.state = state; this.error = error; this.render(); });
    else RpData.get(hass);
  }

  get hass() { return this._hass; }

  disconnectedCallback() {
    if (this.stop) this.stop();
    this.stop = null;
  }

  connectedCallback() {
    if (this._hass && !this.stop) this.hass = this._hass;
  }

  setRoom(areaId, options = {}) {
    this.areaId = areaId;
    if ("editing" in options) this.editing = options.editing;
    if ("types" in options) this.types = options.types;
    if ("allowEdit" in options) this.allowEdit = options.allowEdit;
    if ("title" in options) this.showTitle = options.title;
    if ("titleText" in options) this.titleText = options.titleText;
    this.render();
  }

  get admin() { return Boolean(this._hass?.user?.is_admin) && this.allowEdit; }

  elementsHere() {
    const state = this.state;
    if (!state) return [];
    return state.elements.filter((element) => {
      if (this.areaId === "__house__") return element.scope !== "room";
      if (this.areaId === "__none__") return element.scope === "room" && !(element.area_ids || []).some((a) => this._hass.areas?.[a]);
      return servedAreas(this._hass, element).includes(this.areaId);
    });
  }

  render() {
    const s = t(this._hass);
    const root = this.shadowRoot;
    if (!this._hass) return;
    if (this.error && !this.state) {
      root.innerHTML = `<style>${BASE_CSS}</style><p class="muted">${esc(s.loadError)}</p>`;
      return;
    }
    if (!this.state) {
      root.innerHTML = `<style>${BASE_CSS}</style>`;
      return;
    }
    const elements = this.elementsHere();
    const types = this.state.types.filter((type) => !this.types || !this.types.length || this.types.includes(type.key));
    const area = this._hass.areas?.[this.areaId];
    const title = this.titleText || (this.areaId === "__house__" ? s.house : this.areaId === "__none__" ? s.noArea : (area?.name || this.areaId));
    let html = `<style>${BASE_CSS}
      .head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
      .head h2 { margin: 0; font-size: 22px; font-weight: 400; flex: 1; }
    </style>`;
    html += `<div class="head">`;
    if (this.showTitle !== false) html += `<h2>${esc(title)}</h2>`;
    else html += `<span style="flex:1"></span>`;
    if (this.admin) {
      html += `<button class="btn ${this.editing ? "primary" : ""}" data-action="toggle">${this.editing ? esc(s.done) : icon(ICON_EDIT) + esc(s.edit)}</button>`;
    }
    html += `</div>`;
    if (this.areaId === "__house__") html += `<p class="muted">${esc(s.houseHint)}</p>`;
    let shownAny = false;
    for (const type of types) {
      const own = elements.filter((element) => element.type === type.key);
      const canAdd = this.editing && this.areaId !== "__none__"
        && (this.areaId === "__house__" ? type.scopes.some((x) => x.value !== "room") : type.scopes.some((x) => x.value === "room"))
        && !(type.single && own.some((e) => e.scope === "room"));
      if (!own.length && !canAdd) continue;
      shownAny = true;
      html += `<section><h3><span>${esc(type.label)}</span>`;
      if (canAdd) html += `<button class="btn" data-action="add" data-type="${esc(type.key)}">${icon(ICON_PLUS)}${esc(s.add)}</button>`;
      html += `</h3>`;
      if (!own.length) html += `<p class="muted">${esc(s.nothing)}</p>`;
      html += `<div class="grid">`;
      for (const element of own) {
        const f = facts(this._hass, type, element);
        const tag = this.editing ? "button" : "div";
        const incomplete = element.missing?.length;
        html += `<${tag} class="card ${incomplete ? "incomplete" : ""}" data-action="open" data-id="${esc(element.id)}">`;
        html += `<span class="name">${esc(element.name || type.label)}`;
        if (element.scope === "group" && this.areaId !== "__house__") html += ` <span class="badge">${esc(s.shared)}</span>`;
        if (element.scope === "central" && this.areaId !== "__house__") html += ` <span class="badge">${esc(s.central)}</span>`;
        html += `</span>`;
        if (this.areaId === "__house__") html += `<span class="muted">${esc(element.title.split(" · ")[0])}</span>`;
        if (f.line) html += `<span style="font-size:13px">${esc(f.line)}</span>`;
        if (f.entities) html += `<span class="muted">${esc(f.entities)}</span>`;
        if (incomplete) html += `<span class="warn">${esc(s.missing)}: ${esc(this.missingLabels(type, element))}</span>`;
        html += `</${tag}>`;
      }
      html += `</div></section>`;
    }
    if (!shownAny) html += `<p class="muted">${esc(s.nothing)}</p>`;
    root.innerHTML = html;
    root.querySelectorAll("[data-action]").forEach((node) => node.addEventListener("click", (event) => this.onClick(event, node)));
  }

  missingLabels(type, element) {
    return element.missing.map((key) => {
      if (key === "area_ids") return type.envelope.area_ids;
      return (type.fields.find((f) => f.name === key) || { label: key }).label;
    }).join(", ");
  }

  onClick(event, node) {
    const action = node.dataset.action;
    if (action === "toggle") {
      this.editing = !this.editing;
      this.render();
    } else if (action === "add") {
      const type = this.state.typeMap[node.dataset.type];
      const scope = this.areaId === "__house__" ? (type.scopes.find((x) => x.value !== "room") || type.scopes[0]).value : "room";
      openEditor(this._hass, { type: type.key, scope, area_ids: this.areaId.startsWith("__") ? [] : [this.areaId] });
    } else if (action === "open" && this.editing) {
      openEditor(this._hass, this.state.byId[node.dataset.id]);
    }
  }
}

/* Opens the form of an element above everything. */
function openEditor(hass, element) {
  const editor = document.createElement("rp-editor");
  editor.hass = hass;
  editor.element = element;
  // Inside Home Assistant's root, like its own dialogs: the pickers get
  // their data (areas, translations) from there.
  const root = document.querySelector("home-assistant")?.shadowRoot || document.body;
  root.appendChild(editor);
}

const SHEET_CSS = `
  .back { position: fixed; inset: 0; background: rgba(0,0,0,.4); z-index: 100; display: flex; justify-content: flex-end; }
  .sheet { background: var(--card-background-color, #fff); width: min(480px, 100%); height: 100%; overflow-y: auto; box-sizing: border-box; padding: 16px 20px 24px; display: flex; flex-direction: column; gap: 12px; box-shadow: -2px 0 12px rgba(0,0,0,.2); }
  .top { display: flex; align-items: center; gap: 8px; }
  .top h2 { flex: 1; margin: 0; font-size: 20px; font-weight: 400; }
  .icon { background: none; border: 0; color: inherit; min-width: 44px; min-height: 44px; border-radius: 22px; }
  .actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 8px; }
  .error { color: var(--error-color); font-size: 14px; }
  a { color: var(--primary-color); }
`;

function showSheet(element) {
  const root = document.querySelector("home-assistant")?.shadowRoot || document.body;
  root.appendChild(element);
}

/* The form of one element. */
class RpEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.values = null;
    this.errorText = "";
  }

  set hass(hass) {
    this._hass = hass;
    if (this.form) this.form.hass = hass;
  }

  set element(element) {
    this._element = element;
  }

  async connectedCallback() {
    this.state = RpData.get(this._hass).state;
    const element = this._element;
    this.type = this.state.typeMap[element.type];
    this.scope = element.scope || this.type.scopes[0].value;
    this.values = {
      name: element.name || "",
      notes: element.notes || "",
      area: (element.area_ids || [])[0] || undefined,
      area_ids: element.area_ids || [],
      floor_ids: element.floor_ids || [],
      parent_id: element.parent_id || undefined,
      scope: this.scope,
      ...(element.attributes || {}),
      ...(element.links || {}),
    };
    this.keyHandler = (event) => { if (event.key === "Escape") this.close(); };
    document.addEventListener("keydown", this.keyHandler);
    this.renderShell();
    await loadForm();
    this.renderForm();
  }

  disconnectedCallback() {
    document.removeEventListener("keydown", this.keyHandler);
  }

  close() {
    this.remove();
  }

  schema() {
    const type = this.type;
    const v = this.values;
    const env = type.envelope;
    const schema = [{ name: "name", selector: { text: {} } }];
    if (type.scopes.length > 1) {
      schema.push({ name: "scope", required: true, selector: { select: { options: type.scopes, mode: "dropdown" } } });
    }
    if (v.scope === "room") schema.push({ name: "area", required: true, selector: { area: {} } });
    if (v.scope === "group") {
      schema.push({ name: "area_ids", selector: { area: { multiple: true } } });
      schema.push({ name: "floor_ids", selector: { floor: { multiple: true } } });
    }
    const parents = (this._element.id ? this._element.parents : this.state.new_parents[type.key]) || [];
    if (parents.length) schema.push({ name: "parent_id", selector: { select: { options: parents, mode: "dropdown" } } });
    for (const field of type.fields) {
      if (field.shown_if && !field.shown_if[1].includes(v[field.shown_if[0]])) continue;
      const required = field.required
        || (field.required_if && field.required_if[1].includes(v[field.required_if[0]]))
        || field.required_in.includes(v.scope);
      schema.push({ name: field.name, required: Boolean(required) && field.default === null, selector: field.selector });
    }
    for (const link of type.links || []) {
      // The other end of a link, shown even when empty so it can be found; this element is left out
      const options = link.options.filter((o) => o.value !== this._element.id);
      schema.push({ name: link.name, selector: { select: { options, multiple: true, mode: "dropdown" } } });
    }
    schema.push({ name: "notes", selector: { text: { multiline: true } } });
    this.labels = {
      name: env.name, scope: env.scope, area: env.area, area_ids: env.area_ids, floor_ids: env.floor_ids,
      parent_id: env.parent_id, notes: env.notes,
      ...Object.fromEntries(type.fields.map((f) => [f.name, f.label])),
      ...Object.fromEntries((type.links || []).map((l) => [l.name, l.label])),
    };
    this.helpers = Object.fromEntries(type.fields.filter((f) => f.description).map((f) => [f.name, f.description]));
    if ((type.links || []).length) this.helpers[type.links[0].name] = t(this._hass).linksHint;
    return schema;
  }

  renderShell() {
    const s = t(this._hass);
    const element = this._element;
    const title = element.id ? element.title : `${this.type.label}`;
    const sources = (element.sources || []).length ? `${s.source}: ${[...new Set(element.sources.map((k) => k.split(":")[0]))].map((k) => k === "entity" ? "Home Assistant" : k === "ha_hmip_thermostate" ? "HA HMIP Thermostate" : k).join(", ")}. ` : "";
    this.shadowRoot.innerHTML = `<style>${BASE_CSS}
      .back { position: fixed; inset: 0; background: rgba(0,0,0,.4); z-index: 100; display: flex; justify-content: flex-end; }
      .sheet { background: var(--card-background-color, #fff); width: min(460px, 100%); height: 100%; overflow-y: auto; box-sizing: border-box; padding: 16px 20px 24px; display: flex; flex-direction: column; gap: 12px; box-shadow: -2px 0 12px rgba(0,0,0,.2); }
      .top { display: flex; align-items: center; gap: 8px; }
      .top h2 { flex: 1; margin: 0; font-size: 20px; font-weight: 400; }
      .icon { background: none; border: 0; color: inherit; min-width: 44px; min-height: 44px; border-radius: 22px; }
      .actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 8px; }
      .error { color: var(--error-color); font-size: 14px; }
      a { color: var(--primary-color); }
    </style>
    <div class="back"><div class="sheet" role="dialog" aria-label="${esc(title)}">
      <div class="top"><h2>${esc(title)}</h2><button class="icon" data-action="close" aria-label="${esc(s.cancel)}">${icon(ICON_CLOSE)}</button></div>
      <div class="form"></div>
      <div class="error" role="alert"></div>
      <p class="muted">${esc(sources + s.yours)}</p>
      ${this.type.builtin ? "" : `<p class="muted">${esc(s.ownHint)} <a href="${LIST_URL}" target="_blank" rel="noopener noreferrer">${esc(s.list)} ↗</a></p>`}
      <div class="actions">
        <button class="btn primary" data-action="save">${esc(s.save)}</button>
        <button class="btn plain" data-action="close">${esc(s.cancel)}</button>
        <span style="flex:1"></span>
        ${element.id ? `<button class="btn danger" data-action="delete">${esc(s.delete)}</button>` : ""}
      </div>
    </div></div>`;
    this.shadowRoot.querySelector(".back").addEventListener("click", (event) => { if (event.target.classList.contains("back")) this.close(); });
    this.shadowRoot.querySelectorAll("[data-action]").forEach((node) => node.addEventListener("click", () => this.onAction(node.dataset.action)));
  }

  renderForm() {
    if (!this.form) {
      this.form = document.createElement("ha-form");
      this.form.computeLabel = (item) => this.labels[item.name] || item.name;
      this.form.computeHelper = (item) => this.helpers[item.name];
      this.form.addEventListener("value-changed", (event) => {
        this.values = { ...this.values, ...event.detail.value };
        this.form.schema = this.schema();
        this.form.data = this.values;
      });
      this.shadowRoot.querySelector(".form").appendChild(this.form);
    }
    this.form.hass = this._hass;
    this.form.schema = this.schema();
    this.form.data = this.values;
  }

  async onAction(action) {
    const s = t(this._hass);
    const data = RpData.get(this._hass);
    if (action === "close") return this.close();
    if (action === "delete") {
      if (!window.confirm(s.deleteAsk)) return;
      await data.remove(this._element.id);
      return this.close();
    }
    const v = this.values;
    const values = { name: v.name, notes: v.notes, parent_id: v.parent_id || null };
    if (v.scope === "room") values.area_ids = v.area ? [v.area] : [];
    if (v.scope === "group") { values.area_ids = v.area_ids || []; values.floor_ids = v.floor_ids || []; }
    for (const field of this.type.fields) {
      const shown = !field.shown_if || field.shown_if[1].includes(v[field.shown_if[0]]);
      values[field.name] = shown ? (v[field.name] ?? null) : null;
    }
    try {
      const links = Object.fromEntries((this.type.links || []).map((l) => [l.name, v[l.name] || []]));
      await data.save({ element_id: this._element.id, element_type: this.type.key, scope: v.scope, values, links });
      this.close();
    } catch (err) {
      this.shadowRoot.querySelector(".error").textContent = s.errors[err.code] || err.message || String(err);
    }
  }
}


/* An own property type, or the defaults of windows. */
class RpTypeEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  async connectedCallback() {
    const s = t(this.hass);
    this.keyHandler = (event) => { if (event.key === "Escape") this.remove(); };
    document.addEventListener("keydown", this.keyHandler);
    const title = this.row ? this.row.label : s.newType;
    this.shadowRoot.innerHTML = `<style>${BASE_CSS}${SHEET_CSS}
      .field { border: 1px solid var(--divider-color); border-radius: 10px; padding: 8px 10px; display: flex; flex-direction: column; gap: 4px; }
      .field .btn { align-self: flex-end; }
      h3 { margin: 8px 0 0; font-size: 16px; font-weight: 500; }
      ul.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
      ul.list li { display: flex; flex-direction: column; gap: 1px; padding: 6px 0; border-bottom: 1px solid var(--divider-color); }
    </style>
    <div class="back"><div class="sheet" role="dialog" aria-label="${esc(title)}">
      <div class="top"><h2>${esc(title)}</h2><button class="icon" data-action="close" aria-label="${esc(s.cancel)}">${icon(ICON_CLOSE)}</button></div>
      <div class="head"></div>
      <div class="fields"></div>
      <div class="error" role="alert"></div>
      <div class="defaults"></div>
      ${this.row?.builtin ? "" : `<p class="muted">${esc(s.ownHint)} <a href="${LIST_URL}" target="_blank" rel="noopener noreferrer">${esc(s.list)} ↗</a></p>`}
      <div class="actions">
        <button class="btn primary" data-action="save">${esc(s.save)}</button>
        <button class="btn plain" data-action="close">${esc(s.cancel)}</button>
      </div>
    </div></div>`;
    this.shadowRoot.querySelector(".back").addEventListener("click", (event) => { if (event.target.classList.contains("back")) this.remove(); });
    this.shadowRoot.querySelectorAll("[data-action]").forEach((node) => node.addEventListener("click", () => this.onAction(node.dataset.action)));
    await loadForm();
    if (this.row?.builtin) this.renderBuiltin();
    else this.renderType();
    if (this.row) this.renderDefaults();
  }

  disconnectedCallback() {
    document.removeEventListener("keydown", this.keyHandler);
  }

  form(schema, data, labels, helpers = {}) {
    const form = document.createElement("ha-form");
    form.hass = this.hass;
    form.computeLabel = (item) => labels[item.name] || item.name;
    form.computeHelper = (item) => helpers[item.name];
    form.schema = schema;
    form.data = data;
    return form;
  }

  fieldFacts(field) {
    const s = t(this.hass);
    const facts = [field.kind_label];
    if (field.unit) facts.push(field.unit);
    if (field.min !== null && field.max !== null && field.kind === "number") facts.push(`${field.min}…${field.max}`);
    if (field.required) facts.push(s.requiredShort);
    if (field.allowed.length) facts.push(`${s.allowedShort}: ${field.allowed.join(", ")}`);
    if (field.domains.length) facts.push(`${s.entitiesShort}: ${field.domains.join(", ")}`);
    return facts.join(" · ");
  }

  renderBuiltin() {
    const s = t(this.hass);
    const head = this.shadowRoot.querySelector(".head");
    let html = `<h3>${esc(s.fieldsAndDefaults)}</h3><p class="muted">${esc(s.builtinFieldsHint)}</p><ul class="list">`;
    for (const field of this.row.fields) {
      html += `<li><span>${esc(field.label)}</span><span class="muted">${esc(this.fieldFacts(field))}</span></li>`;
    }
    head.innerHTML = html + "</ul>";
  }

  shown(field, value) {
    if (value === null || value === undefined) return t(this.hass).noDefault;
    const select = field.selector.select;
    if (select) return (select.options.find((o) => o.value === value) || { label: value }).label;
    if (typeof value === "boolean") return value ? t(this.hass).yes : t(this.hass).no;
    return field.unit ? `${value} ${field.unit}` : String(value);
  }

  renderDefaults() {
    const s = t(this.hass);
    const fields = this.row.fields.filter((f) => f.can_default);
    if (!fields.length) return;
    const box = this.shadowRoot.querySelector(".defaults");
    box.innerHTML = `<h3>${esc(s.defaults)}</h3>${this.row.builtin ? "" : `<p class="muted">${esc(s.ownFieldsHint)}</p>`}`;
    this.defaultValues = Object.fromEntries(fields.map((f) => [f.name, f.own_default ?? undefined]));
    const schema = fields.map((f) => {
      const selector = f.kind === "bool"
        ? { select: { options: [{ value: "true", label: s.yes }, { value: "false", label: s.no }], mode: "dropdown" } }
        : f.selector;
      return { name: f.name, selector };
    });
    const values = Object.fromEntries(Object.entries(this.defaultValues).map(([k, v]) => [k, typeof v === "boolean" ? String(v) : v]));
    const labels = Object.fromEntries(fields.map((f) => [f.name, f.label]));
    const helpers = Object.fromEntries(fields.map((f) => [f.name, s.builtinDefault(this.shown(f, f.builtin_default))]));
    const form = this.form(schema, values, labels, helpers);
    form.addEventListener("value-changed", (event) => {
      form.data = event.detail.value;
      const next = {};
      for (const f of fields) {
        let v = event.detail.value[f.name];
        if (f.kind === "bool" && typeof v === "string") v = v === "true";
        next[f.name] = v === "" ? undefined : v;
      }
      this.defaultValues = next;
    });
    box.appendChild(form);
  }

  renderType() {
    const s = t(this.hass);
    const view = this.view;
    const d = this.definition || {};
    this.values = { name: d.name || "", cardinality: d.cardinality || "multiple", scopes: d.scopes || ["room"], icon: d.icon || "mdi:tag-outline" };
    this.fieldValues = (d.fields || []).map((f) => ({ ...f, options: (f.options || []).join(", "), domains: (f.domains || []).join(", ") }));
    const head = this.form(
      [
        { name: "name", required: true, selector: { text: {} } },
        { name: "cardinality", required: true, selector: { select: { options: view.cardinality, mode: "dropdown" } } },
        { name: "scopes", required: true, selector: { select: { options: view.scopes, multiple: true, mode: "list" } } },
        { name: "icon", selector: { icon: {} } },
      ],
      this.values,
      { name: s.typeName, cardinality: s.cardinality, scopes: s.scopes, icon: s.typeIcon },
    );
    head.addEventListener("value-changed", (event) => { this.values = event.detail.value; head.data = this.values; });
    this.shadowRoot.querySelector(".head").appendChild(head);
    this.renderFields();
  }

  fieldSchema(field) {
    const view = this.view;
    const schema = [
      { name: "label", required: true, selector: { text: {} } },
      { name: "kind", required: true, selector: { select: { options: view.kinds, mode: "dropdown" } } },
      { name: "required", selector: { boolean: {} } },
    ];
    if (field.kind === "number" || field.kind === "text") schema.push({ name: "unit", selector: { text: {} } });
    if (field.kind === "select") schema.push({ name: "options", required: true, selector: { text: {} } });
    if (field.kind === "entity" || field.kind === "entities") schema.push({ name: "domains", selector: { text: {} } });
    if (field.kind === "elements") schema.push({ name: "element_type", required: true, selector: { select: { options: view.element_types, mode: "dropdown" } } });
    return schema;
  }

  renderFields() {
    const s = t(this.hass);
    const box = this.shadowRoot.querySelector(".fields");
    box.innerHTML = `<h3>${esc(s.fieldsTitle)}</h3>`;
    const labels = { label: s.fieldLabel, kind: s.fieldKind, required: s.fieldRequired, unit: s.fieldUnit, options: s.fieldOptions, domains: s.fieldDomains, element_type: s.fieldElementType };
    this.fieldValues.forEach((field, index) => {
      const wrap = document.createElement("div");
      wrap.className = "field";
      const form = this.form(this.fieldSchema(field), field, labels);
      form.addEventListener("value-changed", (event) => {
        const kindChanged = event.detail.value.kind !== this.fieldValues[index].kind;
        this.fieldValues[index] = { ...this.fieldValues[index], ...event.detail.value };
        form.data = this.fieldValues[index];
        if (kindChanged) form.schema = this.fieldSchema(this.fieldValues[index]);
      });
      const remove = document.createElement("button");
      remove.className = "btn plain";
      remove.textContent = s.removeField;
      remove.addEventListener("click", () => { this.fieldValues.splice(index, 1); this.renderFields(); });
      wrap.append(form, remove);
      box.appendChild(wrap);
    });
    const add = document.createElement("button");
    add.className = "btn";
    add.innerHTML = `${icon(ICON_PLUS)}${esc(s.addField)}`;
    add.addEventListener("click", () => { this.fieldValues.push({ label: "", kind: "text", required: false }); this.renderFields(); });
    box.appendChild(add);
  }

  async onAction(action) {
    if (action === "close") return this.remove();
    const s = t(this.hass);
    const data = RpData.get(this.hass);
    try {
      if (!this.row?.builtin) {
        const definition = { ...this.values, fields: this.fieldValues };
        if (this.definition?.key) definition.key = this.definition.key;
        await data.call("type_save", { definition, language: this.hass.language });
      }
      if (this.row && this.defaultValues) {
        const defaults = {};
        for (const f of this.row.fields.filter((x) => x.can_default)) {
          // Removed fields of an own type are left out
          if (!this.row.builtin && !this.fieldValues.some((x) => x.key === f.name)) continue;
          defaults[f.name] = this.defaultValues[f.name] ?? null;
        }
        await data.call("type_defaults", { key: this.row.key, defaults, language: this.hass.language });
      }
      if (this.onSaved) this.onSaved();
      await data.load(true);
      this.remove();
    } catch (err) {
      this.shadowRoot.querySelector(".error").textContent = s.errors[err.code] || err.message || String(err);
    }
  }
}

/* The panel in the side bar. */
class RoomPropertiesPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.view = "room";
    this.areaId = null;
    this.suggestions = null;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this.room) this.room.hass = hass;
    if (this.menu) this.menu.hass = hass;
    if (first) this.start();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this.menu) this.menu.narrow = narrow;
  }

  set route(route) { this._route = route; }
  set panel(panel) { this._panel = panel; }

  start() {
    const params = new URLSearchParams(window.location.search);
    this.view = params.get("view") || "room";
    this.areaId = params.get("area");
    // ?edit=1 (e.g. the link at a room's device) opens the room ready to edit
    this.startEditing = params.get("edit") === "1";
    this.stop = RpData.get(this._hass).listen((state, error) => { this.state = state; this.error = error; this.renderNav(); this.renderMain(); });
    this.renderShell();
  }

  disconnectedCallback() {
    if (this.stop) this.stop();
    this.stop = null;
  }

  connectedCallback() {
    if (this._hass && !this.stop) {
      this.stop = RpData.get(this._hass).listen((state, error) => { this.state = state; this.error = error; this.renderNav(); this.renderMain(); });
    }
  }

  renderShell() {
    const s = t(this._hass);
    this.shadowRoot.innerHTML = `<style>${BASE_CSS}
      :host { background: var(--primary-background-color); display: flex; flex-direction: column; height: 100vh; overflow: hidden; }
      header { flex: none; display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 12px; background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff); flex-wrap: wrap; }
      header h1 { flex: 1; margin: 0 4px; font-size: 20px; font-weight: 400; }
      header .btn { border-color: currentColor; color: inherit; }
      .layout { flex: 1; min-height: 0; display: flex; align-items: stretch; }
      nav { flex: 1 1 240px; max-width: 300px; background: var(--card-background-color); border-right: 1px solid var(--divider-color); padding: 8px 0 16px; box-sizing: border-box; overflow-y: auto; overscroll-behavior: contain; }
      nav .floor { padding: 12px 16px 4px; font-size: 12px; font-weight: 500; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
      nav button { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 0 16px; background: none; border: 0; border-left: 4px solid transparent; color: inherit; text-align: left; font-size: 15px; }
      nav button[aria-current="true"] { background: var(--secondary-background-color); border-left-color: var(--primary-color); }
      nav button span:first-child { flex: 1; }
      nav .list { display: block; padding: 16px; font-size: 13px; color: var(--secondary-text-color); }
      main { flex: 999 1 520px; min-width: 0; padding: 20px; box-sizing: border-box; overflow-y: auto; overscroll-behavior: contain; }
      .picker { display: none; flex: none; padding: 12px 16px 0; }
      .picker select { width: 100%; min-height: 44px; font-size: 16px; }
      @media (max-width: 720px) {
        nav { display: none; }
        .picker { display: block; }
        main { padding: 12px 16px; }
        header h1 { font-size: 18px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        header .btn { display: none; }
      }
      .item { border: 1px solid var(--divider-color); border-radius: 10px; padding: 12px 14px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: var(--card-background-color); margin-bottom: 10px; }
      .item .text { flex: 1 1 320px; display: flex; flex-direction: column; gap: 3px; }
      .kind { font-size: 11px; font-weight: 500; letter-spacing: .05em; text-transform: uppercase; color: var(--secondary-text-color); }
      .pair { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 8px; margin-top: 4px; }
      .pair div { border: 1px dashed var(--divider-color); border-radius: 8px; padding: 6px 8px; font-size: 13px; }
      .toolbar { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }
      .toolbar h2 { margin: 0; font-size: 22px; font-weight: 400; flex: 1; }
      .check { display: flex; align-items: center; gap: 12px; flex: 1 1 260px; min-height: 44px; cursor: pointer; }
      .check input { width: 20px; height: 20px; accent-color: var(--primary-color); flex: none; }
      .check .text { display: flex; flex-direction: column; gap: 2px; }
      h3.sub { margin: 24px 0 4px; font-size: 16px; font-weight: 500; }
      .actions { display: flex; gap: 12px; align-items: center; margin-top: 8px; }
      main a { color: var(--primary-color); }
      select { font: inherit; min-height: 36px; border-radius: 6px; border: 1px solid var(--divider-color); background: var(--card-background-color); color: inherit; padding: 0 8px; }
    </style>
    <header><span class="menu"></span><h1>${esc(s.title)}</h1>
      <button class="btn" data-go="suggestions" aria-label="${esc(s.check)}"><span class="label">${esc(s.check)}</span> <span class="count"></span></button></header>
    <div class="picker"><select aria-label="${esc(s.title)}"></select></div>
    <div class="layout"><nav aria-label="${esc(s.title)}"></nav><main></main></div>`;
    this.menu = document.createElement("ha-menu-button");
    this.menu.hass = this._hass;
    this.menu.narrow = this._narrow;
    this.shadowRoot.querySelector(".menu").appendChild(this.menu);
    this.shadowRoot.querySelector("[data-go]").addEventListener("click", () => this.go("suggestions"));
  }

  go(view, areaId = null) {
    this.view = view;
    if (areaId) this.areaId = areaId;
    const url = new URL(window.location.href);
    url.search = view === "room" ? `?area=${encodeURIComponent(this.areaId || "")}` : `?view=${view}`;
    window.history.replaceState(null, "", url);
    this.renderNav();
    this.renderMain();
    // Nav and content scroll on their own: a new view starts at its top
    const main = this.shadowRoot.querySelector("main");
    if (main) main.scrollTop = 0;
  }

  rooms() {
    const hass = this._hass;
    const floors = Object.values(hass.floors || {}).sort((a, b) => (b.level ?? 0) - (a.level ?? 0) || a.name.localeCompare(b.name));
    const areas = Object.values(hass.areas || {}).sort((a, b) => a.name.localeCompare(b.name));
    const groups = floors.map((floor) => ({ name: floor.name, areas: areas.filter((a) => a.floor_id === floor.floor_id) }));
    const loose = areas.filter((a) => !a.floor_id || !hass.floors?.[a.floor_id]);
    if (loose.length) groups.push({ name: groups.length ? t(hass).noFloor : "", areas: loose });
    return groups.filter((g) => g.areas.length);
  }

  renderNav() {
    const s = t(this._hass);
    const nav = this.shadowRoot.querySelector("nav");
    if (!nav) return;
    const state = this.state;
    const count = (areaId) => state ? state.elements.filter((e) => servedAreas(this._hass, e).includes(areaId)).length : 0;
    const warn = (areaId) => state && state.elements.some((e) => e.missing.length && servedAreas(this._hass, e).includes(areaId));
    const groups = this.rooms();
    if (!this.areaId && groups.length) this.areaId = groups[0].areas[0].area_id;
    const current = (id) => this.view === "room" && this.areaId === id;
    let html = "";
    const button = (id, label, extra = "") => `<button data-area="${esc(id)}" aria-current="${current(id)}"><span>${esc(label)}</span>${extra}</button>`;
    for (const group of groups) {
      if (group.name) html += `<div class="floor">${esc(group.name)}</div>`;
      for (const area of group.areas) {
        const n = count(area.area_id);
        html += button(area.area_id, area.name, `${warn(area.area_id) ? `<span class="warn" aria-label="${esc(s.missing)}">!</span>` : ""}<span class="muted">${n || ""}</span>`);
      }
    }
    html += `<div class="floor"></div>`;
    html += button("__house__", s.house);
    if (state && state.elements.some((e) => e.scope === "room" && !(e.area_ids || []).some((a) => this._hass.areas?.[a]))) html += button("__none__", s.noArea);
    const incomplete = state ? state.elements.filter((e) => e.missing.length).length : 0;
    html += `<div class="floor"></div>`;
    html += `<button data-view="suggestions" aria-current="${this.view === "suggestions"}"><span>${esc(s.suggestions)}</span><span class="muted">${state?.suggestions || ""}</span></button>`;
    html += `<button data-view="incomplete" aria-current="${this.view === "incomplete"}"><span>${esc(s.incomplete)}</span><span class="${incomplete ? "warn" : "muted"}">${incomplete || ""}</span></button>`;
    html += `<button data-view="ignored" aria-current="${this.view === "ignored"}"><span>${esc(s.ignored)}</span></button>`;
    html += `<div class="floor"></div>`;
    html += `<button data-view="types" aria-current="${this.view === "types"}"><span>${esc(s.properties)}</span></button>`;
    html += `<a class="list" href="${LIST_URL}" target="_blank" rel="noopener noreferrer">${esc(s.list)} ↗</a>`;
    nav.innerHTML = html;
    nav.querySelectorAll("[data-area]").forEach((node) => node.addEventListener("click", () => this.go("room", node.dataset.area)));
    nav.querySelectorAll("[data-view]").forEach((node) => node.addEventListener("click", () => this.go(node.dataset.view)));
    const counter = this.shadowRoot.querySelector(".count");
    if (counter) counter.textContent = state?.suggestions ? `· ${state.suggestions}` : "";
    // Small screens: the same choices in one list
    const picker = this.shadowRoot.querySelector(".picker select");
    if (picker) {
      const option = (value, label, selected) => `<option value="${esc(value)}" ${selected ? "selected" : ""}>${esc(label)}</option>`;
      let options = "";
      for (const group of groups) {
        options += `<optgroup label="${esc(group.name || s.title)}">`;
        for (const area of group.areas) options += option(`room:${area.area_id}`, area.name, current(area.area_id));
        options += `</optgroup>`;
      }
      options += option("room:__house__", s.house, current("__house__"));
      options += option("suggestions", `${s.suggestions}${state?.suggestions ? ` (${state.suggestions})` : ""}`, this.view === "suggestions");
      options += option("incomplete", `${s.incomplete}${incomplete ? ` (${incomplete})` : ""}`, this.view === "incomplete");
      options += option("ignored", s.ignored, this.view === "ignored");
      options += option("types", s.properties, this.view === "types");
      picker.innerHTML = options;
      picker.onchange = () => {
        const [view, area] = picker.value.split(":");
        this.go(view, area || null);
      };
    }
  }

  async renderMain() {
    const main = this.shadowRoot.querySelector("main");
    if (!main) return;
    const s = t(this._hass);
    if (this.error && !this.state) {
      main.innerHTML = `<p class="muted">${esc(s.loadError)}</p>`;
      return;
    }
    if (this.view === "room") {
      if (!this.room || !main.contains(this.room)) {
        main.innerHTML = "";
        this.room = document.createElement("rp-room");
        this.room.hass = this._hass;
        main.appendChild(this.room);
      }
      const editing = this.startEditing || (this.room.areaId === this.areaId ? this.room.editing : false);
      if (this.state) this.startEditing = false;
      this.room.setRoom(this.areaId, { editing });
      return;
    }
    this.room = null;
    if (this.view === "incomplete") return this.renderIncomplete(main);
    if (this.view === "types") return this.renderTypes(main);
    if (!this.suggestions || this.loadedFor !== this.state?.suggestions) {
      this.loadedFor = this.state?.suggestions;
      try {
        this.suggestions = await RpData.get(this._hass).call("suggestions");
      } catch (err) {
        main.innerHTML = `<p class="muted">${esc(s.loadError)}</p>`;
        return;
      }
    }
    if (this.view === "ignored") return this.renderIgnored(main);
    this.renderSuggestions(main);
  }

  async renderTypes(main) {
    const s = t(this._hass);
    const data = RpData.get(this._hass);
    let view;
    try {
      view = await data.call("types", { language: this._hass.language });
    } catch (err) {
      main.innerHTML = `<p class="muted">${esc(s.loadError)}</p>`;
      return;
    }
    if (this.view !== "types") return;
    this.typesView = view;
    let html = `<div class="toolbar"><h2>${esc(s.properties)}</h2><button class="btn primary" data-do="add">${icon(ICON_PLUS)}${esc(s.addOwn)}</button></div>`;
    html += `<p class="muted">${esc(s.propertiesHint)} <a href="${LIST_URL}" target="_blank" rel="noopener noreferrer">${esc(s.list)} ↗</a></p>`;
    for (const type of view.types) {
      const facts = [type.builtin ? s.builtin : s.own, s.fieldsN(type.field_count)];
      if (type.elements) facts.push(s.elementsN(type.elements));
      html += `<div class="item"><label class="check"><input type="checkbox" data-key="${esc(type.key)}" ${type.enabled ? "checked" : ""}>`;
      html += `<span class="text"><span>${esc(type.label)}</span><span class="muted">${esc(facts.join(" · "))}</span></span></label>`;
      html += `<button class="btn" data-edit="${esc(type.key)}">${icon(ICON_EDIT)}${esc(s.edit)}</button>`;
      if (!type.builtin) html += `<button class="btn danger" data-delete="${esc(type.key)}">${esc(s.delete)}</button>`;
      html += `</div>`;
    }
    html += `<p class="muted">${esc(s.sourcesHint)} <a href="/config/integrations/integration/ha_room_properties">${esc(s.sourcesLink)}</a></p>`;
    html += `<p class="error warn" role="alert"></p>`;
    main.innerHTML = html;
    const fail = (err) => { main.querySelector(".error").textContent = s.errors[err.code] || err.message || String(err); };
    main.querySelectorAll("[data-key]").forEach((box) => box.addEventListener("change", async () => {
      try {
        await data.call("type_enable", { key: box.dataset.key, enabled: box.checked, language: this._hass.language });
        await data.load(true);
      } catch (err) {
        box.checked = !box.checked;
        fail(err);
      }
    }));
    const sheet = (row) => {
      const editor = document.createElement("rp-type-editor");
      editor.hass = this._hass;
      editor.view = view;
      editor.row = row;
      editor.definition = row?.definition || null;
      editor.onSaved = () => { if (this.view === "types") this.renderTypes(main); };
      showSheet(editor);
    };
    main.querySelector('[data-do="add"]').addEventListener("click", () => sheet(null));
    main.querySelectorAll("[data-edit]").forEach((node) => node.addEventListener("click", () => {
      sheet(view.types.find((x) => x.key === node.dataset.edit));
    }));
    main.querySelectorAll("[data-delete]").forEach((node) => node.addEventListener("click", async () => {
      if (!window.confirm(s.deleteType)) return;
      try {
        await data.call("type_delete", { key: node.dataset.delete, language: this._hass.language });
        await data.load(true);
        this.renderTypes(main);
      } catch (err) {
        fail(err);
      }
    }));
  }

  renderIncomplete(main) {
    const s = t(this._hass);
    const state = this.state;
    const items = state ? state.elements.filter((e) => e.missing.length) : [];
    let html = `<div class="toolbar"><h2>${esc(s.incomplete)}</h2></div>`;
    if (!items.length) html += `<p class="muted">${esc(s.allIncomplete)}</p>`;
    html += `<div class="grid">`;
    for (const element of items) {
      const type = state.typeMap[element.type];
      const room = document.createElement("rp-room");
      const labels = room.missingLabels.call({}, type, element);
      html += `<button class="card incomplete" data-id="${esc(element.id)}"><span class="name">${esc(element.title)}</span><span class="muted">${esc(type.label)}</span><span class="warn">${esc(s.missing)}: ${esc(labels)}</span></button>`;
    }
    html += `</div>`;
    main.innerHTML = html;
    main.querySelectorAll("[data-id]").forEach((node) => node.addEventListener("click", () => openEditor(this._hass, state.byId[node.dataset.id])));
  }

  typeLabel(card) {
    return this.state?.typeMap[card.type]?.label || card.type_label;
  }

  renderSuggestions(main) {
    const s = t(this._hass);
    const items = this.suggestions?.suggestions || [];
    const areaName = (id) => this._hass.areas?.[id]?.name || id;
    let html = `<div class="toolbar"><h2>${esc(s.suggestions)}</h2>`;
    html += `<button class="btn" data-do="rescan">${esc(s.rescan)}</button>`;
    if (items.length) html += `<button class="btn primary" data-do="all">${esc(s.takeAll)}</button>`;
    html += `</div>`;
    if (items.length) html += `<p class="muted">${esc(s.takeAllHint)}</p>`;
    else html += `<p class="muted">${esc(s.noSuggestions)}</p>`;
    const side = (card) => `<div><strong>${esc(card.title)}</strong> <span class="muted">${esc(this.typeLabel(card))}</span><br><span class="muted">${esc(card.origins.join(", "))}${card.details.length ? ": " + esc(card.details.join(", ")) : ""}</span></div>`;
    items.forEach((item, index) => {
      html += `<div class="item"><div class="text">`;
      if (item.kind === "conflict") {
        const type = this.state?.typeMap[item.element.type];
        const field = type?.fields.find((f) => f.name === item.field);
        const label = field ? field.label : item.field;
        const show = (value) => field ? valueText(this._hass, field, value) : String(value);
        html += `<span class="kind">${esc(s.kindConflict)}</span><span>${esc(item.element.title)}: ${esc(label)}</span>`;
        html += `<span class="muted">${esc(s.now)}: ${esc(show(item.current))} · ${esc(s.proposed)}: ${esc(show(item.value))} (${esc(item.source)})</span></div>`;
        html += `<button class="btn primary" data-index="${index}" data-act="accept">${esc(s.take)}</button>`;
        html += `<button class="btn" data-index="${index}" data-act="ignore">${esc(s.keep)}</button>`;
      } else if (item.same_as) {
        html += `<span class="kind">${esc(item.clear ? s.kindSameClear : s.kindSame)}</span>`;
        html += `<div class="pair">${side(item.element)}${side(item.same_as)}</div>`;
        html += `<span class="muted">${esc(item.clear ? s.clearHint : s.sameHint)}</span></div>`;
        html += `<button class="btn ${item.clear ? "primary" : ""}" data-index="${index}" data-act="merge">${esc(s.mergeWith)} ${esc(item.same_as.title)}</button>`;
        html += `<button class="btn ${item.clear ? "" : "primary"}" data-index="${index}" data-act="accept">${esc(s.separate)}</button>`;
        html += `<button class="btn plain" data-index="${index}" data-act="ignore">${esc(s.ignore)}</button>`;
      } else {
        html += `<span class="kind">${esc(item.guess ? s.kindGuess : s.kindNew)} · ${esc(item.element.type_label)}</span>`;
        html += `<span>${esc(item.element.title)}</span>`;
        html += `<span class="muted">${esc(item.element.origins.join(", "))}${item.element.details.length ? ": " + esc(item.element.details.join(", ")) : ""}</span>`;
        if (item.area_unsure) {
          const options = Object.values(this._hass.areas || {}).sort((a, b) => a.name.localeCompare(b.name))
            .map((a) => `<option value="${esc(a.area_id)}" ${item.element.area_ids.includes(a.area_id) ? "selected" : ""}>${esc(a.name)}</option>`).join("");
          html += `<label class="muted">${esc(s.areaUnsure)} <select data-area-for="${index}">${options}</select></label>`;
        } else if (item.element.area_ids.length) {
          html += `<span class="muted">${esc(item.element.area_ids.map(areaName).join(", "))}</span>`;
        }
        html += `</div>`;
        html += `<button class="btn primary" data-index="${index}" data-act="accept">${esc(s.take)}</button>`;
        html += `<button class="btn plain" data-index="${index}" data-act="ignore">${esc(s.ignore)}</button>`;
      }
      html += `</div>`;
    });
    html += `<p class="error warn" role="alert"></p>`;
    main.innerHTML = html;
    main.querySelectorAll("[data-act]").forEach((node) => node.addEventListener("click", () => this.answer(main, items[Number(node.dataset.index)], node.dataset.act, node.dataset.index)));
    main.querySelectorAll("[data-do]").forEach((node) => node.addEventListener("click", () => this.bulk(main, node.dataset.do)));
  }

  async answer(main, item, action, index) {
    const data = RpData.get(this._hass);
    const select = main.querySelector(`[data-area-for="${index}"]`);
    const message = { suggestion_id: item.id, action };
    if (select && action === "accept") message.area_id = select.value;
    try {
      this.suggestions = await data.call("answer", message);
    } catch (err) {
      main.querySelector(".error").textContent = t(this._hass).errors[err.code] || err.message;
      this.suggestions = await data.call("suggestions");
    }
    this.loadedFor = this.suggestions.suggestions.length;
    await data.load(true);
  }

  async bulk(main, what) {
    const data = RpData.get(this._hass);
    this.suggestions = await data.call(what === "all" ? "accept_all" : "rescan");
    this.loadedFor = this.suggestions.suggestions.length;
    await data.load(true);
  }

  renderIgnored(main) {
    const s = t(this._hass);
    const items = this.suggestions?.ignored || [];
    let html = `<div class="toolbar"><h2>${esc(s.ignored)}</h2></div>`;
    if (!items.length) html += `<p class="muted">${esc(s.noIgnored)}</p>`;
    items.forEach((item, index) => {
      const type = this.state?.typeMap[item.type];
      const field = type?.fields.find((f) => f.name === item.field);
      let what = item.title || item.key;
      if (item.field) what += `: ${field ? field.label : item.field} = ${field ? valueText(this._hass, field, item.value) : JSON.stringify(item.value)}`;
      const source = item.key.startsWith("entity:") ? "Home Assistant" : item.key.startsWith("ha_hmip_thermostate:") ? "HA HMIP Thermostate" : item.key.split(":")[0];
      const when = item.changed ? new Date(item.changed).toLocaleDateString(this._hass.language) : "";
      html += `<div class="item"><div class="text"><span>${esc(what)}</span><span class="muted">${esc([type?.label, source, when].filter(Boolean).join(" · "))}</span></div>`;
      html += `<button class="btn" data-index="${index}">${esc(s.allow)}</button></div>`;
    });
    main.innerHTML = html;
    main.querySelectorAll("[data-index]").forEach((node) => node.addEventListener("click", async () => {
      this.suggestions = await RpData.get(this._hass).call("unignore", { index: Number(node.dataset.index) });
      this.loadedFor = this.suggestions.suggestions.length;
      await RpData.get(this._hass).load(true);
    }));
  }
}

/* The room card for dashboards: type: custom:room-properties-card, area: <area id>. */
class RoomPropertiesCard extends HTMLElement {
  setConfig(config) {
    if (!config || !config.area) throw new Error("area is required");
    this.config = config;
    if (this.room) this.update();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this.room) {
      this.innerHTML = "";
      this.card = document.createElement("ha-card");
      this.room = document.createElement("rp-room");
      this.room.style.padding = "16px";
      this.card.appendChild(this.room);
      this.appendChild(this.card);
      this.room.hass = hass;
      this.update();
    } else {
      this.room.hass = hass;
    }
  }

  update() {
    this.room.setRoom(this.config.area, {
      types: this.config.types,
      title: this.config.title === "" ? false : true,
      titleText: this.config.title || null,
      allowEdit: this.config.edit !== false,
    });
  }

  getCardSize() { return 3; }

  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  static getConfigElement() { return document.createElement("room-properties-card-editor"); }

  static getStubConfig(hass) {
    return { area: Object.keys(hass?.areas || {})[0] || "" };
  }
}

class RoomPropertiesCardEditor extends HTMLElement {
  setConfig(config) {
    this.config = config;
    this.render();
  }

  set hass(hass) {
    this._hass = hass;
    this.render();
  }

  async render() {
    if (!this._hass || !this.config) return;
    await loadForm();
    const s = t(this._hass);
    if (!this.form) {
      this.form = document.createElement("ha-form");
      this.form.computeLabel = (item) => ({ area: s.cardArea, types: s.cardTypes, title: "Titel / Title" }[item.name] || item.name);
      this.form.addEventListener("value-changed", (event) => {
        this.config = { ...this.config, ...event.detail.value };
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: this.config }, bubbles: true, composed: true }));
      });
      this.appendChild(this.form);
    }
    const state = RpData.get(this._hass).state;
    const types = (state?.types || []).map((type) => ({ value: type.key, label: type.label }));
    this.form.hass = this._hass;
    this.form.schema = [
      { name: "area", required: true, selector: { area: {} } },
      { name: "title", selector: { text: {} } },
      { name: "types", selector: { select: { options: types, multiple: true } } },
    ];
    this.form.data = this.config;
    if (!state) RpData.get(this._hass).load().then(() => this.render());
  }
}

const ELEMENTS = [
  ["rp-room", RpRoom],
  ["rp-editor", RpEditor],
  ["rp-type-editor", RpTypeEditor],
  ["room-properties-panel", RoomPropertiesPanel],
  ["room-properties-card", RoomPropertiesCard],
  ["room-properties-card-editor", RoomPropertiesCardEditor],
];

function register() {
  for (const [name, element] of ELEMENTS) {
    if (!customElements.get(name)) customElements.define(name, element);
  }
  window.customCards = window.customCards || [];
  if (!window.customCards.some((card) => card.type === "room-properties-card")) {
    window.customCards.push({
      type: "room-properties-card",
      name: "Raumeigenschaften / Room properties",
      description: "Fenster, Behang, Heizung, Lüftung eines Raums; Admins können sie bearbeiten. / Windows, shading, heating, ventilation of a room; admins can edit them.",
      preview: false,
    });
  }
}

/*
 * Loaded on every page, this file may run before Home Assistant itself. Its app
 * then puts a new element registry in place, and what was defined before is
 * gone. So define only once Home Assistant's own elements are there.
 */
(function whenReady(tries) {
  if (customElements.get("home-assistant") || tries > 600) register();
  else setTimeout(() => whenReady(tries + 1), 50);
})(0);
