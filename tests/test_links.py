"""Links kept from both ends: windows and blinds, groups and own types."""

from homeassistant.core import HomeAssistant

from .conftest import setup_entry


async def _save(ws, element_type: str, values: dict, links: dict | None = None, element_id: str | None = None, scope: str = "room") -> dict:
    extra = {"element_id": element_id} if element_id else {}
    if links is not None:
        extra["links"] = links
    result, error = await ws("panel/save", element_type=element_type, scope=scope, values=values, **extra)
    assert error is None, error
    return result


async def test_window_and_blind_from_both_ends(hass: HomeAssistant, areas, ws) -> None:
    entry = await setup_entry(hass)
    hub = entry.runtime_data
    bad = areas["Bad"]
    window = await _save(ws, "window", {"area_ids": [bad], "name": "Fenster", "azimuth": 180, "tilt": 90})
    blind = await _save(ws, "shading", {"area_ids": [bad], "name": "Rollladen", "kind": "roller_shutter"})
    state, _ = await ws("panel/state")
    window_type = next(t for t in state["types"] if t["key"] == "window")
    link = next(lnk for lnk in window_type["links"] if lnk["name"] == "link:shading:window_ids")
    assert link["label"] in ("Behang davor", "Shading in front")
    assert {o["value"] for o in link["options"]} == {blind["id"]}
    # Set at the window: stored at the blind
    result = await _save(ws, "window", {}, {"link:shading:window_ids": [blind["id"]]}, element_id=window["id"])
    assert hub.get(blind["id"]).attributes["window_ids"] == [window["id"]]
    assert result["links"]["link:shading:window_ids"] == [blind["id"]]
    # Removed at the window: gone at the blind
    await _save(ws, "window", {}, {"link:shading:window_ids": []}, element_id=window["id"])
    assert not hub.get(blind["id"]).attributes.get("window_ids")


async def test_children_of_a_group(hass: HomeAssistant, areas, ws) -> None:
    entry = await setup_entry(hass)
    hub = entry.runtime_data
    group = await _save(ws, "climate", {"area_ids": [areas["Bad"], areas["Büro"]], "function": "heat"}, scope="group")
    room = await _save(ws, "climate", {"area_ids": [areas["Küche"]], "function": "heat"})
    await _save(ws, "climate", {}, {"link:children": [room["id"]]}, element_id=group["id"], scope="group")
    assert hub.get(room["id"]).parent_id == group["id"]
    # No loop: the group cannot belong to its own child
    await _save(ws, "climate", {}, {"link:children": [group["id"]]}, element_id=room["id"])
    assert hub.get(group["id"]).parent_id is None


async def test_own_type_links_both_ways(hass: HomeAssistant, areas, ws) -> None:
    entry = await setup_entry(hass)
    hub = entry.runtime_data
    await ws(
        "panel/type_save",
        definition={"name": "Melder", "cardinality": "multiple", "scopes": ["room"],
                    "fields": [{"label": "Fenster", "kind": "elements", "element_type": "window"}]},
    )
    _, error = await ws(
        "panel/type_save",
        definition={"name": "Ohne", "cardinality": "multiple", "scopes": ["room"], "fields": [{"label": "X", "kind": "elements"}]},
    )
    assert error["code"] == "element_type_needed"
    window = await _save(ws, "window", {"area_ids": [areas["Bad"]], "azimuth": 90, "tilt": 90})
    own = await _save(ws, "custom_melder", {"area_ids": [areas["Bad"]]})
    await _save(ws, "window", {}, {"link:custom_melder:fenster": [own["id"]]}, element_id=window["id"])
    assert hub.get(own["id"]).attributes["fenster"] == [window["id"]]


async def test_choices_show_the_kind(hass: HomeAssistant, areas, ws) -> None:
    await setup_entry(hass)
    # A blind named like its window: the choice shows the kind
    await _save(ws, "window", {"area_ids": [areas["Bad"]], "name": "Fenster", "azimuth": 90, "tilt": 90})
    await _save(ws, "shading", {"area_ids": [areas["Bad"]], "name": "Fenster", "kind": "roller_shutter"})
    state, _ = await ws("panel/state")
    link = next(t for t in state["types"] if t["key"] == "window")["links"][0]
    assert link["options"][0]["label"].endswith("– Roller shutter") or link["options"][0]["label"].endswith("– Rollladen")
