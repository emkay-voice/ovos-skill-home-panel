"""The skill around the pages: showing them, taps, the control panel and the screensaver."""
import pytest
from ovos_bus_client.message import Message


def responses(skill):
    return [m for m in skill.emitted if m.msg_type.endswith(".response")]


def test_shown_when_asked(skill):
    skill.handle_show(Message("intent", {}))
    names, index, kwargs = skill.shown[-1]
    assert names[0] == "home_0" and index == 0 and kwargs["override_idle"] == 180
    assert skill.gui["p0"]["id"] == "home:kitchen"             # the room the home says it stands in
    assert skill.gui["p0"]["kind"] == "here"
    assert len(names) == len(skill._pages)


def test_a_room_by_name(skill):
    skill.handle_show_room(Message("intent", {"room": "stuen"}))
    names, index, _ = skill.shown[-1]
    assert skill._pages[index]["id"] == "home:living-room"
    skill.handle_show_room(Message("intent", {"room": "garagen"}))
    assert skill.said[-1] == "I can't find a room called garagen."


def test_no_home(skill):
    skill._ask = lambda *a, **k: None
    skill.handle_show(Message("intent", {}))
    assert skill.said == ["The home isn't answering right now."] and not skill.shown


def test_the_skill_s_own_room_beats_the_home_s(skill):
    skill.settings["room"] = "home:bedroom"
    skill.handle_show(Message("intent", {}))
    assert skill.gui["p0"]["id"] == "home:bedroom"


def test_which_room_am_i_in(skill):
    skill.home.site_room = None
    skill.handle_show(Message("intent", {}))
    assert skill.gui["p0"]["kind"] == "pick"
    skill.handle_here(Message(f"{skill.skill_id}.here", {"room": "home:living-room"}))
    assert skill.settings["room"] == "home:living-room"
    assert skill.gui["p0"]["id"] == "home:living-room"


def test_a_tap_turns_it_on_or_off(skill):
    skill.handle_show(Message("intent", {}))
    skill.handle_tap(Message(f"{skill.skill_id}.tap", {"id": "demo:ceiling"}))
    assert skill.home.last("ovos.home.set") == {"target": {"devices": ["demo:ceiling"]}, "set": {"on": False}}
    tile = next(t for t in skill.gui["p0"]["tiles"] if t["id"] == "demo:ceiling")
    assert tile["on"] is False                                # shown at once
    # a blind opens and closes
    skill.handle_tap(Message(f"{skill.skill_id}.tap", {"id": "demo:blind"}))
    assert skill.home.last("ovos.home.set")["set"] == {"position": 0}
    # a scene starts
    skill.handle_tap(Message(f"{skill.skill_id}.tap", {"id": "demo:scene-night"}))
    assert skill.home.last("ovos.home.scene.activate") == {"id": "demo:scene-night"}
    # and the taps are counted as habits of this hour
    assert skill._habits["demo:ceiling"]["19"]["days"] == 1


def test_a_borrowed_home_that_may_only_be_looked_at(skill):
    skill.home.answer_set = {"ok": False, "error": {"code": "not_allowed", "peer": "Huset"}}
    skill.handle_tap(Message(f"{skill.skill_id}.tap", {"id": "demo:floor"}))
    assert skill.said == ["This device may only look at the home, not change anything. Huset decides that."]


def test_heat_goes_up_and_down_within_its_limits(skill):
    skill.handle_heat(Message(f"{skill.skill_id}.heat", {"id": "demo:heat", "step": 0.5}))
    assert skill.home.last("ovos.home.set")["set"] == {"target_temperature": 22.0}
    skill.home.data["devices"][4]["state"]["target_temperature"] = 29.8
    skill._home = None
    skill.handle_heat(Message(f"{skill.skill_id}.heat", {"id": "demo:heat", "step": 0.5}))
    assert skill.home.last("ovos.home.set")["set"] == {"target_temperature": 30.0}


def test_all_the_lights_off(skill):
    skill.handle_all_off(Message(f"{skill.skill_id}.all_off", {}))
    assert skill.home.last("ovos.home.set") == {"target": {"all": True, "kind": "light"}, "set": {"on": False}}


def test_a_tab_and_a_swipe(skill):
    skill.handle_show(Message("intent", {}))
    last = len(skill._pages) - 1
    skill.handle_go(Message(f"{skill.skill_id}.go", {"index": last}))
    assert skill.shown[-1][1] == last
    skill.handle_focus(Message("gui.page.focus", {"namespace": skill.skill_id, "page_number": 1}))
    assert skill._index == 1


def test_a_room_from_more_and_back_with_the_pin(skill):
    skill.handle_show(Message("intent", {}))
    skill.handle_view(Message(f"{skill.skill_id}.view", {"page": "home:living-room"}))
    assert skill.gui["p0"]["id"] == "home:living-room" and skill.shown[-1][1] == 0
    assert skill.gui["p0"]["tabs"][0]["index"] == -1
    skill.handle_go(Message(f"{skill.skill_id}.go", {"index": -1}))
    assert skill.gui["p0"]["id"] == "home:kitchen"
    # next time the screen shows them, the room here is first again
    skill.handle_view(Message(f"{skill.skill_id}.view", {"page": "home:living-room"}))
    skill._hide()
    skill.handle_show(Message("intent", {}))
    assert skill.gui["p0"]["id"] == "home:kitchen"


def test_the_pages_follow_the_house(skill):
    skill.handle_show(Message("intent", {}))
    shows = len(skill.shown)
    skill.handle_home_changed(Message("ovos.home.changed", {"devices": [{"id": "demo:plug", "state": {"on": True}}]}))
    tile = next(t for t in skill.gui["p0"]["tiles"] if t["id"] == "demo:plug")
    assert tile["on"] is True
    assert len(skill.shown) == shows                         # the same pages: only the data is sent


def test_voice_from_this_device_counts_as_a_habit(skill):
    skill._site_id = lambda: "kitchen-emkay"
    skill.handle_home_set(Message("ovos.home.set", {"target": {"devices": ["demo:floor"]}},
                                  {"session": {"site_id": "kitchen-emkay"}}))
    skill.handle_home_set(Message("ovos.home.set", {"target": {"devices": ["demo:plug"]}},
                                  {"session": {"site_id": "bedroom-emkay"}}))
    assert set(skill._habits) == {"demo:floor"}


# ---- as a screensaver ---------------------------------------------------------------------

def test_not_a_screensaver_unless_turned_on(skill):
    skill._clock.t += 3600
    skill._check()
    assert not skill.shown


def test_a_screensaver_when_it_is_quiet(skill):
    skill.settings["screensaver"] = True
    skill._clock.t += 4 * 60
    skill._check()
    assert not skill.shown
    skill._clock.t += 2 * 60
    skill._check()
    assert skill.shown[-1][2]["override_idle"] is True and skill._shown == "idle"
    # someone talks: it steps aside
    skill.handle_activity(Message("recognizer_loop:wakeword", {}))
    assert skill.released == 1 and skill._shown is None


@pytest.mark.parametrize("name", ["speak", "ovos.utterance.speak"])
def test_its_own_words_do_not_count_under_either_name(skill, name):
    skill.settings["screensaver"] = True
    skill._clock.t += 6 * 60
    skill._check()
    assert skill._shown == "idle"
    skill.handle_activity(Message(name, {"utterance": "x"}, {"skill_id": skill.skill_id}))
    assert skill.released == 0
    skill.handle_activity(Message(name, {"utterance": "x"}, {"skill_id": "someone.else"}))
    assert skill.released == 1


def test_a_page_that_keeps_the_screen_holds_it_back(skill):
    skill.settings["screensaver"] = True
    skill.handle_page(Message("gui.page.show", {"__from": "ovos-skill-exercise-coach.emkay-voice", "__idle": True}))
    skill._clock.t += 3600
    skill._check()
    assert not skill.shown
    # hygge's scenes are not "something happening": the buttons may come over them
    skill.handle_page_closed(Message("mycroft.gui.screen.close", {"skill_id": "ovos-skill-exercise-coach.emkay-voice"}))
    skill.handle_page(Message("gui.page.show", {"__from": "ovos-skill-hygge.emkay-voice", "__idle": True}))
    skill._clock.t += 3600
    skill._check()
    assert skill._shown == "idle"


def test_asked_goes_back_to_the_face_after_a_while(skill):
    skill.handle_show(Message("intent", {}))
    skill._clock.t += 200
    skill._check()
    assert skill.released == 1


# ---- the control panel ---------------------------------------------------------------------

def test_the_panel_lists_and_pins(skill):
    skill.handle_panel_devices(Message("ovos.homepanel.devices", {}))
    items = responses(skill)[-1].data["items"]
    assert items[0] == {"id": "demo:plug", "name": "Kaffemaskine", "room": "Køkken", "state": "Off", "on": False,
                        "pinned": False, "can": True}
    skill.handle_panel_pin(Message("ovos.homepanel.pin", {"id": "demo:plug"}))
    assert skill.settings["pinned"] == ["demo:plug"]
    skill.handle_panel_now(Message("ovos.homepanel.now", {}))
    now = responses(skill)[-1].data["items"]
    assert now[0] == {"id": "demo:plug", "name": "🔌 Kaffemaskine", "why": "Off"}
    assert {"id": "reading-0", "name": "Hoveddør", "why": "Open"} in now
    skill.handle_panel_unpin(Message("ovos.homepanel.unpin", {"id": "demo:plug"}))
    assert skill.settings["pinned"] == []


def test_the_panel_turns_things_on_and_off(skill):
    skill.handle_panel_toggle(Message("ovos.homepanel.toggle", {"id": "demo:floor"}))
    assert skill.home.last("ovos.home.set")["set"] == {"on": True}


def test_the_panel_rooms_and_forgetting(skill):
    skill.handle_panel_rooms(Message("ovos.homepanel.rooms", {}))
    items = responses(skill)[-1].data["items"]
    assert items[0] == {"id": "", "name": "The room the home says"} and len(items) == 5
    skill._habit("demo:floor")
    skill.handle_panel_forget(Message("ovos.homepanel.forget", {}))
    assert skill._habits == {} and skill._load_habits() == {}


def test_meters_on_the_control_panel(skill):
    skill.home.data["devices"].append(
        {"id": "demo:house", "name": "Temperatur i huset", "room": None, "kind": "sensor",
         "capabilities": {"temperature": {}, "humidity": {}}, "state": {"temperature": 21.3, "humidity": 44},
         "available": True})
    skill.handle_panel_gauges(Message("ovos.homepanel.gauges", {}))
    items = {i["key"]: i for i in responses(skill)[-1].data["items"]}
    assert items["demo:house|temperature"]["on"] and not items["demo:house|humidity"]["on"]
    skill.handle_panel_gauge_on(Message("ovos.homepanel.gauge_on", {"key": "demo:house|humidity"}))
    assert skill.settings["gauges"] == ["demo:house|temperature", "demo:house|humidity"]
    skill.handle_panel_gauge_off(Message("ovos.homepanel.gauge_off", {"key": "demo:house|temperature"}))
    assert skill.settings["gauges"] == ["demo:house|humidity"]


def test_who_is_home_comes_from_the_house_s_scanner(skill):
    answers = {"ovos.netscan.presence.get": {"devices": [{"id": "a", "name": "Mor", "state": "home"},
                                                         {"id": "b", "name": "Far", "state": "away"}]}}
    home = skill.home

    def ask(msg_type, data=None, timeout=None):
        return answers.get(msg_type) or home(msg_type, data, timeout)
    skill._ask = ask
    skill.handle_show(Message("intent", {}))
    now = next(p for p in skill._pages if p["id"] == "now")
    assert [(p["name"], p["home"]) for p in now["people"]] == [("Mor", True), ("Far", False)]
    answers["ovos.netscan.presence.get"]["devices"][1]["state"] = "home"
    skill.handle_presence(Message("ovos.presence.arrived", {"name": "Far"}))
    now = next(p for p in skill._pages if p["id"] == "now")
    assert [p["home"] for p in now["people"]] == [True, True]


def test_a_screen_is_told_when_there_is_something_to_show(skill):
    skill.handle_available_get(Message("ovos.homepanel.available.get", {}))
    said = [m.data for m in skill.emitted if m.msg_type == "ovos.homepanel.available"]
    assert said == [{"available": True}]
    assert responses(skill)[-1].data == {"available": True}
    # asked again: said only when it changes
    skill.handle_available_get(Message("ovos.homepanel.available.get", {}))
    assert len([m for m in skill.emitted if m.msg_type == "ovos.homepanel.available"]) == 1
    # the house took its things away: the button goes
    skill.home.data["devices"], skill.home.data["scenes"] = [], []
    skill.handle_home_updated(Message("ovos.home.updated", {}))
    assert [m.data for m in skill.emitted if m.msg_type == "ovos.homepanel.available"][-1] == {"available": False}


def test_taken_out_the_button_goes(skill):
    skill.handle_available_get(Message("ovos.homepanel.available.get", {}))
    skill.shutdown()
    assert [m.data for m in skill.emitted if m.msg_type == "ovos.homepanel.available"][-1] == {"available": False}


def test_a_screen_s_button_takes_them_away_again(skill):
    skill.handle_show(Message("intent", {}))
    skill.handle_panel_hide(Message("ovos.homepanel.hide", {}))
    assert skill.released == 1 and skill._shown is None
    assert skill.emitted[-1].msg_type == "ovos.homepanel.hidden"


def test_fills_the_screen_unless_turned_off(skill):
    assert skill._flag("fullscreen") is True
    skill.settings["fullscreen"] = False
    assert skill._flag("fullscreen") is False


def test_no_smart_home_says_how():
    from ovos_skill_home_panel import panel
    words = {"pages": {"none": "No buttons yet"}, "notes": {"none": "Connect one"}}
    out = panel.pages({"rooms": [], "devices": [], "scenes": []}, None, words)
    assert len(out) == 1 and out[0]["kind"] == "none" and out[0]["note"] == "Connect one"


def test_what_plays_is_asked_for_and_its_buttons_work(skill):
    skill.handle_show(Message("intent", {}))
    assert any(m.msg_type == "ovos.media.output.get" for m in skill.emitted) and skill.gui["p0"]["players"] == []
    radio = {"id": "kodi:2", "name": "Radio", "room": "Køkken", "state": "playing", "volume": 0.95, "title": "P8 Jazz"}
    skill.handle_outputs(Message("ovos.media.output.get.response", {"ok": True, "outputs": [radio]}))
    assert skill.gui["p0"]["players"][0]["name"] == "P8 Jazz"

    def tap(do):
        skill.handle_play(Message(f"{skill.skill_id}.play", {"id": "kodi:2", "do": do}))
        return skill.emitted[-1].msg_type, skill.emitted[-1].data
    assert tap("louder") == ("ovos.media.output.volume", {"output": "kodi:2", "volume": 1.0})
    assert tap("pause") == ("ovos.media.output.pause", {"output": "kodi:2"})
    assert skill.gui["p0"]["players"][0]["do"] == "resume"
    assert tap("stop") == ("ovos.media.output.stop", {"output": "kodi:2"})
    assert skill.gui["p0"]["players"] == []
    # an answer that isn't one, and a tap on something that is gone
    skill.handle_outputs(Message("ovos.media.output.get.response", {"ok": False, "error": {"code": "peer_unavailable"}}))
    sent = len(skill.emitted)
    skill.handle_play(Message(f"{skill.skill_id}.play", {"id": "gone", "do": "stop"}))
    assert len(skill.emitted) == sent
