"""What plays on the house's speakers and screens, on the pages."""
from ovos_skill_home_panel import panel

RADIO = {"id": "kodi:2", "name": "Radio", "room": "Køkken", "state": "playing", "volume": 0.4, "title": "P8 Jazz"}
TV = {"id": "kodi:1", "name": "Fjernsyn", "room": "Stue", "state": "paused", "volume": None, "title": "Big Buck Bunny",
      "video": True}
QUIET = {"id": "cast:3", "name": "Højttaler", "room": "Soveværelse", "state": "idle", "volume": 0.2}


def test_a_quiet_house_has_no_players(home, da):
    home["outputs"] = [QUIET]
    assert all(p["players"] == [] for p in panel.pages(home, "home:kitchen", da))


def test_what_plays_is_first_in_its_room(home, da):
    home["outputs"] = [TV, RADIO, QUIET]
    here = panel.pages(home, "home:kitchen", da)[0]["players"]
    assert [(t["do"], t["name"]) for t in here] == [("pause", "P8 Jazz"), ("pause", "Pause"), ("stop", "Stop"),
                                                    ("quieter", "Lavere"), ("louder", "Højere")]
    assert here[0]["state"] == "Radio" and here[0]["on"] and here[3]["state"] == "40 %"
    # paused, and one that doesn't tell its volume
    there = panel.room_page(home, "home:living-room", da)["players"]
    assert [t["do"] for t in there] == ["resume", "resume", "stop"]
    assert there[0]["state"] == "Fjernsyn · på pause" and not there[0]["on"]


def test_the_whole_house_says_where(home, da):
    home["outputs"] = [TV, RADIO]
    every = panel.all_page(home, da)["players"]
    assert [t["state"] for t in every if t["name"] in ("P8 Jazz", "Big Buck Bunny")] == \
        ["Køkken · Radio", "Stue · Fjernsyn · på pause"]
