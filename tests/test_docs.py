"""The list of properties on GitHub stays current, the alias table consistent."""

from pathlib import Path
import runpy

from custom_components.ha_room_properties.property_types import BUILTIN_TYPES
from custom_components.ha_room_properties.query import FIELD_ALIASES, TYPE_ALIASES, normalize

ROOT = Path(__file__).resolve().parent.parent


def test_properties_list_is_current() -> None:
    script = runpy.run_path(str(ROOT / "scripts" / "gen_properties.py"))
    current = (ROOT / "docs" / "PROPERTIES.md").read_text(encoding="utf-8")
    assert current == script["main"](), "Run python scripts/gen_properties.py"


def test_aliases_are_clean() -> None:
    for type_key, aliases in TYPE_ALIASES.items():
        assert type_key in BUILTIN_TYPES
        assert all(a == normalize(a) for a in aliases)
    for type_key, table in FIELD_ALIASES.items():
        for target, aliases in table.items():
            assert all(a == normalize(a) for a in aliases), (type_key, target)
            if type_key != "*":
                # An alias never hides a real field of the type
                fields = {f.key for f in BUILTIN_TYPES[type_key].fields}
                assert not (set(aliases) - {target}) & fields, (type_key, target)
