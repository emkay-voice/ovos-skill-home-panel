"""Shared fixtures. The package is installed (pip install -e .), so it is imported as ovos_skill_home_panel."""
import copy
import datetime
import itertools
import json
import os
import tempfile
from pathlib import Path

# keep the tests' configuration and data out of the user's folders
_TMP = tempfile.mkdtemp(prefix="home-panel-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]
_ids = itertools.count(1)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


#: a small home, as ovos-PHAL-plugin-home answers ovos.home.get (its SPEC.md)
HOME = {
    "rooms": [
        {"id": "home:kitchen", "name": "Køkken", "aliases": ["madkøkkenet"]},
        {"id": "home:living-room", "name": "Stue", "aliases": []},
        {"id": "home:bedroom", "name": "Soveværelse", "aliases": []},
        {"id": "home:attic", "name": "Loft", "aliases": []},             # nothing in it
    ],
    "devices": [
        {"id": "demo:ceiling", "name": "Loftlampe", "room": "home:kitchen", "kind": "light",
         "capabilities": {"on_off": {}, "brightness": {}}, "state": {"on": True, "brightness": 60}, "available": True},
        {"id": "demo:plug", "name": "Kaffemaskine", "room": "home:kitchen", "kind": "outlet",
         "capabilities": {"on_off": {}, "power": {}}, "state": {"on": False, "power": 0}, "available": True},
        {"id": "demo:floor", "name": "Standerlampe", "room": "home:living-room", "kind": "light",
         "capabilities": {"on_off": {}}, "state": {"on": False}, "available": True},
        {"id": "demo:blind", "name": "Rullegardin", "room": "home:living-room", "kind": "blind",
         "capabilities": {"position": {}}, "state": {"position": 40}, "available": True},
        {"id": "demo:heat", "name": "Radiator", "room": "home:living-room", "kind": "climate",
         "capabilities": {"target_temperature": {"min": 5, "max": 30, "step": 0.5}, "temperature": {}},
         "state": {"target_temperature": 21.5, "temperature": 20.8}, "available": True},
        {"id": "demo:door", "name": "Hoveddør", "room": "home:living-room", "kind": "sensor",
         "capabilities": {"contact": {}}, "state": {"open": True}, "available": True},
        {"id": "demo:bedlamp", "name": "Sengelampe", "room": "home:bedroom", "kind": "light",
         "capabilities": {"on_off": {}}, "state": {"on": False}, "available": False},
    ],
    "scenes": [{"id": "demo:scene-night", "name": "Godnat", "room": None, "aliases": []}],
}


@pytest.fixture
def home():
    return copy.deepcopy(HOME)


@pytest.fixture(params=["en-US", "da-DK"])
def words(request):
    return load(ROOT / "locale" / request.param / "homepanel.json")


@pytest.fixture
def da():
    return load(ROOT / "locale" / "da-DK" / "homepanel.json")


class Clock:
    """A clock the tests move on by hand."""

    def __init__(self):
        self.t = 100000.0

    def __call__(self):
        return self.t


class Home:
    """ovos-PHAL-plugin-home, as far as the skill asks it: answers and remembers what was sent."""

    def __init__(self, data):
        self.data = data
        self.sent = []
        self.site_room = "home:kitchen"
        self.answer_set = {"ok": True, "results": []}

    def __call__(self, msg_type, data=None, timeout=None):
        self.sent.append((msg_type, data or {}))
        if msg_type == "ovos.home.get":
            return {"ok": True, "contract": "0.1", **copy.deepcopy(self.data)}
        if msg_type == "ovos.home.site.get":
            return {"ok": True, "room_id": self.site_room, "room": ""}
        if msg_type in ("ovos.home.set", "ovos.home.scene.activate"):
            return self.answer_set
        return None

    def last(self, msg_type):
        return next((d for t, d in reversed(self.sent) if t == msg_type), None)


@pytest.fixture
def skill():
    from ovos_utils.fakebus import FakeBus
    from ovos_skill_home_panel import HomePanelSkill
    HomePanelSkill.__del__ = lambda self: None
    bus = FakeBus()
    s = HomePanelSkill(bus=bus, skill_id=f"ovos-skill-home-panel.test{next(_ids)}")
    s.home = Home(copy.deepcopy(HOME))
    s._ask = s.home
    s.said, s.shown, s.released, s.timers, s.emitted = [], [], 0, [], []
    s.speak = lambda text, *a, **k: s.said.append(text)
    s.gui.show_pages = lambda names, index=0, **k: s.shown.append((list(names), index, k))

    def release():
        s.released += 1
    s.gui.release = release
    s._later = lambda seconds, fn, *args: s.timers.append((seconds, fn, args))
    s._clock = Clock()
    s._now = lambda: datetime.datetime(2026, 12, 20, 19, 30)
    s._quiet_since = s._clock()
    emit = bus.emit

    def emitted(message):
        s.emitted.append(message)
        emit(message)
    bus.emit = emitted
    yield s
    s.shutdown()
