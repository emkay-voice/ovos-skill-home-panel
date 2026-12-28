"""The pages and "Right now", built from a home – no bus."""
import datetime
import json

from conftest import ROOT, load
from ovos_skill_home_panel import panel

NOW = datetime.datetime(2026, 12, 20, 19, 30)
CLOCK = 100000.0


def by_id(pages):
    return {p["id"]: p for p in pages}


def test_few_pages_to_swipe_and_the_rest_on_more(home, da):
    now = {"kind": "now", "id": "now", "title": "Lige nu", "tab": "Lige nu", "tiles": [], "heat": [],
           "readings": [{"value": "Åben", "name": "Hoveddør"}], "rooms": [], "note": "", "all_off": ""}
    pages = panel.pages(home, "home:kitchen", da, now)
    assert [p["id"] for p in pages] == ["home:kitchen", "now", "scenes", "more"]
    assert pages[0]["kind"] == "here" and pages[0]["tab"] == "📌 Køkken"
    assert pages[-1]["tab"] == "Mere ▾"
    # every page has every tab, its own lit
    for i, page in enumerate(pages):
        assert [t["index"] for t in page["tabs"]] == list(range(len(pages)))
        assert [t["current"] for t in page["tabs"]] == [j == i for j in range(len(pages))]
    # "More": the room here first (📌, lit), the other rooms with something in them, then the whole house
    places = pages[-1]["places"]
    assert [p["id"] for p in places] == ["home:kitchen", "home:bedroom", "home:living-room", "all"]
    assert places[0]["name"] == "📌 Køkken" and places[0]["on"]
    assert "home:attic" not in [p["id"] for p in places]


def test_a_room_chosen_on_more_comes_first_with_a_way_back(home, da):
    pages = panel.pages(home, "home:kitchen", da, None, None, viewing="home:living-room")
    assert [p["id"] for p in pages] == ["home:living-room", "scenes", "more"]
    tabs = pages[0]["tabs"]
    assert tabs[0] == {"index": -1, "name": "📌", "current": False}
    assert [t["name"] for t in tabs[1:]] == ["Stue", "Scener", "Mere ▾"] and tabs[1]["current"]
    assert [p["id"] for p in pages[-1]["places"] if p["on"]] == ["home:living-room"]
    # the whole house, or a page that isn't there (any more), the same way
    assert panel.pages(home, "home:kitchen", da, None, None, viewing="all")[0]["id"] == "all"
    assert panel.pages(home, "home:kitchen", da, None, None, viewing="nowhere")[0]["id"] == "home:kitchen"


def test_more_counts_what_is_on(home, da):
    home["devices"].append({"id": "demo:x", "name": "Lampe", "room": "home:bedroom", "kind": "light",
                            "capabilities": {"on_off": {}}, "state": {"on": True}})
    places = {p["id"]: p for p in panel.pages(home, "home:kitchen", da)[-1]["places"]}
    assert places["home:bedroom"]["sub"].startswith(str(panel.lit(home, "home:bedroom")))
    assert places["home:bedroom"]["sub"].endswith("tændt")


def test_no_now_and_no_scenes_leave_their_pages_out(home, words):
    home["scenes"] = []
    pages = panel.pages(home, "home:kitchen", words, None)
    assert [p["kind"] for p in pages] == ["here", "more"]


def test_a_device_whose_room_is_not_known_asks(home, words):
    pages = panel.pages(home, None, words)
    assert pages[0]["kind"] == "pick"
    assert pages[0]["note"] == words["notes"]["pick"]
    assert [r["name"] for r in pages[0]["rooms"]] == ["Køkken", "Loft", "Soveværelse", "Stue"]
    # no room is "here": the kitchen is on "More" like the others
    assert "home:kitchen" in [p["id"] for p in pages[-1]["places"]]


def test_never_more_pages_than_the_screen_has_files(home, words):
    home["rooms"] += [{"id": f"home:r{i}", "name": f"Rum {i:02}"} for i in range(30)]
    home["devices"] += [{"id": f"demo:l{i}", "name": "Lampe", "room": f"home:r{i}", "kind": "light",
                         "capabilities": {"on_off": {}}, "state": {"on": False}} for i in range(30)]
    now = {"kind": "now", "id": "now", "title": "x", "tab": "x"}
    pages = panel.pages(home, "home:kitchen", words, now)
    assert len(pages) == panel.MAX_PAGES
    assert len(pages[-1]["places"]) > 30, "every room is on More"
    assert len(list((ROOT / "gui" / "web").glob("home_*.json"))) == panel.MAX_PAGES
    assert len(list((ROOT / "gui" / "qt5").glob("home_*.qml"))) == panel.MAX_PAGES


def test_a_room_page(home, da):
    page = panel.room_page(home, "home:living-room", da)
    tiles = {t["id"]: t for t in page["tiles"]}
    assert set(tiles) == {"demo:floor", "demo:blind"}
    floor = dict(tiles["demo:floor"])
    assert floor.pop("image").startswith("data:image/svg+xml;base64,")
    assert floor == {"id": "demo:floor", "name": "Standerlampe", "icon": "💡", "state": "Slukket", "on": False}
    assert tiles["demo:blind"]["state"] == "40 % åben" and tiles["demo:blind"]["on"] is True
    assert page["heat"] == [
        {"id": "demo:heat", "name": "Radiator", "symbol": "−", "target": "21,5°", "step": -0.5},
        {"id": "demo:heat", "name": "Radiator", "symbol": "+", "target": "21,5°", "step": 0.5}]
    assert page["readings"] == [{"value": "Åben", "name": "Hoveddør"}, {"value": "20,8°", "name": "Radiator"}]


def test_what_a_tile_says(home, words):
    devices = {d["id"]: d for d in home["devices"]}
    assert panel.state_text(devices["demo:ceiling"], words) == "60 %"
    assert panel.state_text(devices["demo:bedlamp"], words) == words["state"]["unavailable"]
    vacuum = {"id": "v", "kind": "vacuum", "capabilities": {"on_off": {}}, "state": {"on": False}}
    assert panel.state_text(vacuum, words) == words["state"]["docked"]
    blind = devices["demo:blind"]
    blind["state"]["position"] = 0
    assert panel.state_text(blind, words) == words["state"]["closed"] and not panel.is_on(blind)
    blind["state"]["position"] = 100
    assert panel.state_text(blind, words) == words["state"]["open"]


def test_home_assistant_s_icons_coloured_by_state():
    import base64

    def svg(uri):
        return base64.b64decode(uri.split(",", 1)[1]).decode()
    on, off = svg(panel.image("light", True)), svg(panel.image("light", False))
    assert panel.COLOR_LIGHT in on and panel.MDI["lightbulb"] in on
    assert panel.COLOR_OFF in off and panel.MDI["lightbulb-outline"] in off
    assert panel.COLOR_ON in svg(panel.image("outlet", True)) and panel.MDI["power-plug"] in svg(panel.image("outlet", True))
    assert panel.COLOR_GONE in svg(panel.image("light", False, available=False))
    assert panel.MDI["devices"] in svg(panel.image("something-new", False))
    # every kind of thing the contract has, and every icon there is
    for names in panel.MDI_KIND.values():
        assert all(n in panel.MDI for n in names)


def test_the_whole_house_shows_what_is_on_or_open(home, da):
    page = panel.all_page(home, da)
    assert [t["id"] for t in page["tiles"]] == ["demo:ceiling", "demo:blind"]
    assert page["tiles"][0]["state"] == "Køkken · 60 %"
    assert page["readings"] == [{"value": "Åben", "name": "Hoveddør · Stue"}]
    assert page["all_off"] == "Sluk alt lyset"
    for d in home["devices"]:
        d["state"].update(on=False, position=0, open=False)
    page = panel.all_page(home, da)
    assert not page["tiles"] and not page["all_off"] and page["note"] == da["notes"]["nothing_on"]


def test_scenes(home, words):
    page = panel.scenes_page(home, words)
    assert [{k: v for k, v in t.items() if k != "image"} for t in page["tiles"]] == [
        {"id": "demo:scene-night", "name": "Godnat", "icon": "🎬", "state": "", "on": False}]
    home["scenes"][0]["room"] = "home:bedroom"
    assert panel.room_page(home, "home:bedroom", words)["tiles"][-1]["id"] == "demo:scene-night"


def test_finding_a_room_by_what_was_said(home):
    assert panel.find_room(home, "køkkenet") == "home:kitchen"
    assert panel.find_room(home, "the stue") == "home:living-room"
    assert panel.find_room(home, "madkøkkenet") == "home:kitchen"
    assert panel.find_room(home, "garagen") is None
    assert panel.find_room(home, "") is None


# ---- "Right now" -----------------------------------------------------------------------

def now_page(home, words, settings=None, on_since=None, events=(), habits=None, clock=CLOCK):
    return panel.now_page(home, words, settings or {}, on_since or {}, list(events), habits or {}, NOW, clock)


def test_nothing_worth_a_look_is_no_page(home, words):
    for d in home["devices"]:
        d["state"]["open"] = False
    assert now_page(home, words) is None


def test_a_door_that_stands_open(home, da):
    page = now_page(home, da)
    assert page["readings"] == [{"value": "Åben", "name": "Hoveddør"}]
    assert now_page(home, da, {"now_open": False}) is None


def test_pinned_things_come_first(home, words):
    page = now_page(home, words, {"pinned": ["demo:floor", "demo:gone"]})
    assert [t["id"] for t in page["tiles"]] == ["demo:floor"]
    assert page["tiles"][0]["state"] == words["state"]["off"]


def test_a_light_that_has_been_on_for_long(home, da):
    on_since = {}
    panel.note_on(on_since, home, CLOCK - 4 * 3600)
    assert set(on_since) == {"demo:ceiling", "demo:blind"}
    page = now_page(home, da, on_since=on_since)
    # the light, on for 4 hours; not the blind – open is not "left on"
    assert [(t["id"], t["state"]) for t in page["tiles"]] == [("demo:ceiling", "Tændt i 4 t")]
    assert now_page(home, da, {"long_on_hours": 5, "now_open": False}, on_since=on_since) is None
    # turned off: forgotten
    home["devices"][0]["state"]["on"] = False
    panel.note_on(on_since, home, CLOCK)
    assert "demo:ceiling" not in on_since


def test_a_habit_is_counted_once_a_day(home, da):
    habits = {}
    for day in (17, 17, 18, 19):
        panel.record_habit(habits, "demo:floor", datetime.datetime(2026, 12, day, 19, 5))
    assert habits["demo:floor"]["19"]["days"] == 3
    page = now_page(home, da, {"now_open": False}, habits=habits)
    assert [(t["id"], t["state"]) for t in page["tiles"]] == [("demo:floor", "Plejer du nu")]
    assert now_page(home, da, {"now_open": False, "habit_days": 4}, habits=habits) is None
    assert now_page(home, da, {"now_open": False, "now_habits": False}, habits=habits) is None


def test_what_just_happened(home, da):
    events = [(CLOCK - 60, NOW.replace(minute=29), {"type": "contact.opened", "device": "demo:door"}),
              (CLOCK - 7200, NOW.replace(hour=17), {"type": "leak.detected", "device": "demo:door"}),
              (CLOCK - 30, NOW, {"type": "motion.detected", "device": "demo:door"})]
    page = now_page(home, da, {"now_open": False}, events=events)
    assert page["readings"] == [{"value": "19:29", "name": "Hoveddør: blev åbnet"}]
    assert now_page(home, da, {"now_open": False, "now_events": False}, events=events) is None


def test_settings_from_the_control_panel_may_be_text(home, words):
    assert panel.flag({"now_open": "false"}, "now_open") is False
    assert panel.num({"long_on_hours": "2"}, "long_on_hours", 0.5, 48) == 2
    assert panel.num({"long_on_hours": "x"}, "long_on_hours", 0.5, 48) == 3


# ---- the screen's files ------------------------------------------------------------------

def test_every_web_page_reads_its_own_part():
    for n in range(panel.MAX_PAGES):
        page = load(ROOT / "gui" / "web" / f"home_{n}.json")
        assert page["format"] == "ovos-page/1"
        text = json.dumps(page)
        assert f"{{{{p{n}." in text and f"{{{{p{n + 1}." not in text
        qml = (ROOT / "gui" / "qt5" / f"home_{n}.qml").read_text()
        assert f'part: "p{n}"' in qml


def test_the_web_pages_send_what_the_skill_hears():
    events = set()

    def walk(node):
        if isinstance(node, dict):
            if "event" in node:
                events.add(node["event"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(load(ROOT / "gui" / "web" / "home_0.json"))
    assert events == {"go", "tap", "heat", "play", "here", "view", "all_off"}
    qml = (ROOT / "gui" / "qt5" / "HomePage.qml").read_text()
    for event in events:
        assert f'root.send("{event}"' in qml
