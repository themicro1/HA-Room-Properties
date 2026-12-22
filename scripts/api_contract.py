"""Write tests/api_contract.json: the public API as it is now, with its versions.

tests/test_api_contract.py compares the API with this file:
- something new or changed (also optional): API_VERSION_CURRENT must be raised,
- something gone or behaving differently: API_VERSION_COMPATIBLE as well.
After raising the versions in const.py, run:

    python scripts/api_contract.py
"""

from __future__ import annotations

from dataclasses import fields
import inspect
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TARGET = ROOT / "tests" / "api_contract.json"


def contract() -> dict:
    from custom_components.ha_room_properties import api, websocket

    names: dict[str, object] = {}
    for name in api.__all__:
        item = getattr(api, name)
        if name.startswith("API_VERSION"):
            continue
        if inspect.isfunction(item):
            sig = inspect.signature(item)
            names[name] = {
                "params": [
                    [p.name, p.kind.name, p.default is not inspect.Parameter.empty, str(p.annotation)]
                    for p in sig.parameters.values()
                ],
                "returns": str(sig.return_annotation),
            }
        elif inspect.isclass(item) and hasattr(item, "__dataclass_fields__"):
            names[name] = "class(" + ", ".join(f"{f.name}: {f.type}" for f in fields(item)) + ")"
        elif inspect.isclass(item):
            names[name] = "class"
        else:
            names[name] = repr(item) if isinstance(item, str) else type(item).__name__
    commands = {}
    for item in vars(websocket).values():
        schema = getattr(item, "_ws_schema", None)
        command = getattr(item, "_ws_command", None)
        if command and "/panel/" not in command:
            keys = sorted(str(k) for k in (schema.schema if hasattr(schema, "schema") else {}) if str(k) not in ("type", "id"))
            commands[command] = keys
    return {
        "current": api.API_VERSION_CURRENT,
        "compatible": api.API_VERSION_COMPATIBLE,
        "python": dict(sorted(names.items())),
        "websocket": dict(sorted(commands.items())),
    }


if __name__ == "__main__":
    TARGET.write_text(json.dumps(contract(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {TARGET.relative_to(ROOT)}")
