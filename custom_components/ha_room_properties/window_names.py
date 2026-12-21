"""Names of windows, suggested from contacts and blinds of a room.

The names of such entities carry words for the kind of device or its state
("Rollladen", "Kontakt", "gekippt", "shutter", ...). Without them the
contact and the blind of the same window get the same name, and only one
window is suggested.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from difflib import SequenceMatcher

# Removed as a whole, before the single words
PHRASES = (
    "roof window",
    "roller shutter",
    "window contact",
    "window sensor",
    "volet roulant",
    "capteur de fenêtre",
)

# Words for the kind of device or its state, in several languages
WORDS = frozenset(
    {
        # German
        "rollladen",
        "rolladen",
        "rollläden",
        "rolläden",
        "rollo",
        "rollos",
        "jalousie",
        "jalousien",
        "raffstore",
        "raffstoren",
        "markise",
        "plissee",
        "fensterkontakt",
        "kontakt",
        "sensor",
        "melder",
        "öffnungsmelder",
        "fenstergriff",
        "griff",
        "geöffnet",
        "offen",
        "gekippt",
        "geschlossen",
        "zustand",
        "status",
        "position",
        # English
        "shutter",
        "shutters",
        "roller",
        "blind",
        "blinds",
        "cover",
        "shade",
        "curtain",
        "awning",
        "contact",
        "opening",
        "open",
        "opened",
        "tilted",
        "closed",
        "state",
        "handle",
        # French
        "volet",
        "volets",
        "store",
        "capteur",
        "ouvert",
        "ouverte",
        "basculé",
        # Dutch
        "rolluik",
        "zonwering",
        "gekanteld",
        # Italian
        "tapparella",
        "tapparelle",
        "persiana",
        "sensore",
        "contatto",
        "aperto",
        "aperta",
        # Spanish
        "contacto",
        "abierto",
        "abierta",
    }
)

# Words for the window itself: kept in the name, ignored when comparing
WINDOW_WORDS = frozenset(
    {"fenster", "window", "fenêtre", "raam", "finestra", "ventana", "venster"}
)
# Channels of an actuator, e.g. "Steuerung1", "ch14"
CHANNEL = re.compile(r"^(steuerung|kanal|channel|ch)\d*$")
# Codes of rooms at the start, e.g. "O 4", "E 2,3"
CODE = re.compile(r"^[A-Za-zÄÖÜ]{1,2}\s?\d+(?:[,/]\d+)*\s+")

# A name starting with another this long is the same window
MIN_PREFIX = 5
# Names this similar are taken for the same window.
SIMILAR = 0.8


@dataclass(slots=True)
class Suggestion:
    """A window suggested from one or more entities."""

    name: str
    entity_ids: list[str] = field(default_factory=list)


def _fold(text: str) -> str:
    """Return lower case text without accents, for comparing."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def _remove(text: str, phrase: str) -> str:
    """Remove a phrase as whole words, case and accents ignored."""
    words = phrase.split()
    if not words:
        return text
    pattern = r"(?<!\w)" + r"[\s_\-]+".join(re.escape(w) for w in words) + r"(?!\w)"
    return re.sub(pattern, " ", text, flags=re.IGNORECASE)


def clean(
    name: str, remove: Iterable[str] = (), extra_words: Iterable[str] = ()
) -> str:
    """Return the name without the kind of device, its state and the room.

    remove: names of the room and its area, removed as phrases.
    extra_words: own words of the user.
    """
    text = CODE.sub("", name.replace("_", " ").strip())
    for phrase in sorted({*PHRASES, *remove}, key=len, reverse=True):
        text = _remove(text, phrase)
    words = {_fold(w) for w in (*WORDS, *extra_words) if w}
    kept = [
        w
        for w in re.split(r"[\s\-–,:/()]+", text)
        if w and _fold(w) not in words and not CHANNEL.match(_fold(w))
    ]
    return " ".join(kept).strip()


def same(a: str, b: str) -> bool:
    """Return if two cleaned names mean the same window.

    "Fenster" and "Fenster rechts" are the same window, "Fenster" and "Tür"
    are not.
    """
    a, b = _fold(a), _fold(b)
    if a == b:
        return True
    # "Fenster" and "Fenster 2" are two windows.
    if re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return False
    window = {_fold(w) for w in WINDOW_WORDS}
    words_a, words_b = a.split(), b.split()
    if any(w in window for w in words_a) and any(w in window for w in words_b):
        rest_a = [w for w in words_a if w not in window]
        rest_b = [w for w in words_b if w not in window]
        if not rest_a or not rest_b:
            return True
        a, b = " ".join(rest_a), " ".join(rest_b)
    set_a, set_b = set(a.split()), set(b.split())
    if set_a <= set_b or set_b <= set_a:
        return True
    # "Terasse" and "Terassentür"
    short, long_ = sorted((a, b), key=len)
    if len(short) >= MIN_PREFIX and long_.startswith(short):
        return True
    return SequenceMatcher(None, a, b).ratio() >= SIMILAR


def suggest(
    entities: Iterable[tuple[str, str]],
    *,
    remove: Iterable[str] = (),
    extra_words: Iterable[str] = (),
    known: Iterable[str] = (),
    fallback: str = "",
) -> list[Suggestion]:
    """Return one suggestion per window.

    entities: entity id and name of contacts and blinds of the room.
    known: names of windows already entered, not suggested again.
    fallback: name when nothing is left after cleaning, e.g. "Fenster".
    """
    remove = list(remove)
    extra_words = list(extra_words)
    known = list(known)
    found: list[Suggestion] = []
    unnamed = 0
    for entity_id, name in entities:
        cleaned = clean(name, remove, extra_words)
        if not cleaned:
            # Nothing left: a window of its own, numbered.
            unnamed += 1
            found.append(Suggestion(f"{fallback} {unnamed}".strip(), [entity_id]))
            continue
        # A bare "Fenster" entered by hand hides only "Fenster", not
        # "Fenster rechts" of a contact.
        if any(
            _fold(cleaned) == _fold(k)
            or (_fold(k) not in WINDOW_WORDS and same(cleaned, k))
            for k in known
        ):
            continue
        for suggestion in found:
            if same(cleaned, suggestion.name):
                suggestion.entity_ids.append(entity_id)
                # The longer name usually says more, e.g. "Fenster rechts".
                if len(cleaned) > len(suggestion.name):
                    suggestion.name = cleaned
                break
        else:
            found.append(Suggestion(cleaned, [entity_id]))
    return found
