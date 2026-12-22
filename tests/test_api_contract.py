"""The API versions follow the rules: new or changed raises current, breaking raises compatible."""

import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent.parent
HINT = "then run python scripts/api_contract.py"


def _extends(old, new) -> bool:
    """Return if new only adds to old: optional parameters, more WebSocket keys."""
    if isinstance(old, list) and isinstance(new, list):
        return set(old) <= set(new)
    if isinstance(old, dict) and isinstance(new, dict) and "params" in old:
        if old["returns"] != new["returns"]:
            return False
        new_params = {p[0]: p for p in new["params"]}
        for param in old["params"]:
            if new_params.get(param[0]) != param:
                return False
        extra = [p for p in new["params"] if p[0] not in {q[0] for q in old["params"]}]
        positions_kept = [p[0] for p in new["params"][: len(old["params"])]] == [p[0] for p in old["params"]]
        return positions_kept and all(p[2] for p in extra)
    if isinstance(old, str) and isinstance(new, str) and old.startswith("class(") and new.startswith("class("):
        # A result may gain fields at the end
        return new[:-1].startswith(old[:-1])
    return False


def _items(contract: dict) -> dict:
    return {**{f"py:{k}": v for k, v in contract["python"].items()},
            **{f"ws:{k}": v for k, v in contract["websocket"].items()}}


def test_api_versions_follow_changes() -> None:
    stored = json.loads((ROOT / "tests" / "api_contract.json").read_text(encoding="utf-8"))
    now = json.loads(json.dumps(runpy.run_path(str(ROOT / "scripts" / "api_contract.py"))["contract"]()))
    assert now["compatible"] <= now["current"]
    if now == stored:
        return
    old, new = _items(stored), _items(now)
    gone = [k for k in old if k not in new]
    changed = [k for k in old if k in new and old[k] != new[k]]
    added = [k for k in new if k not in old]
    breaking = gone + [k for k in changed if not _extends(old[k], new[k])]
    if added or changed or gone:
        assert now["current"] > stored["current"], f"API changed {added + changed + gone}: raise API_VERSION_CURRENT, {HINT}"
    if breaking:
        assert now["compatible"] > stored["compatible"], f"Breaking change {breaking}: raise API_VERSION_COMPATIBLE, {HINT}"
    assert now == stored, f"Versions raised: {HINT}"


def test_rules() -> None:
    f = {"params": [["hass", "POSITIONAL_OR_KEYWORD", False, "H"]], "returns": "R"}
    optional = {"params": [*f["params"], ["x", "KEYWORD_ONLY", True, "int"]], "returns": "R"}
    required = {"params": [*f["params"], ["x", "KEYWORD_ONLY", False, "int"]], "returns": "R"}
    assert _extends(f, optional)
    assert not _extends(f, required)
    assert not _extends(f, {**f, "returns": "other"})
    assert _extends(["a"], ["a", "b"]) and not _extends(["a", "b"], ["a"])
