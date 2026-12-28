"""The house's buttons on the screen: the room you are in first, then the others – swiped.

The skill shows the home as pages of buttons: the room the device stands in,
"Right now" (what is worth a look at this moment), the scenes, every other
room, and the whole house. A tap turns a thing on or off; the pages follow
what happens in the house while they are shown.

It only talks to ovos-PHAL-plugin-home over the bus (``ovos.home.*``, its
SPEC.md), so it works with every brand behind it, on the house itself and on
a device that borrows the home (ovos-PHAL-plugin-peers).

Every OpenVoiceOS gets the same pages:

* ovos-gui-web draws them from gui/web/home_<n>.json, ovos-shell from
  gui/qt5/home_<n>.qml – one file per page, so the screen swipes between them
  as between any skill's pages;
* the control panel's page has the same things to turn on and off, from any
  browser, and the settings for "Right now" and the screensaver.

It can also come by itself as a screensaver, as the photo frame does: off
unless it is turned on.

panel.py builds the pages; this file is the skill around it.
"""
from __future__ import annotations

import collections
import datetime
import json
import threading
import time
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_bus_names import add_event_both, is_name
from ovos_bus_client.session import SessionManager
from ovos_utils import classproperty
from ovos_utils.log import LOG
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

from . import panel

BUS = "ovos.homepanel."
#: how long to wait for the home's answer
TIMEOUT = 3.0
#: the room the home says this device stands in is asked again after this (s)
SITE_FOR = 60.0
DEFAULTS = {
    "room": "",               # "" is the room the home says the device stands in
    "screensaver": False,     # come by itself when it is quiet, as a screensaver
    "fullscreen": True,       # fill the screen, the face out of the way (ovos-gui-web: "fullscreen")
    "idle_minutes": 5,
    **panel.NOW_DEFAULTS,
}
#: how often the skill looks whether it is quiet enough, and freshens "Right now" (s)
CHECK_SECONDS = 20
#: a while after loading: whether there is a home with things to show, said on the bus
AVAILABLE_FIRST = 10
#: how often the house's scanner is asked who is home
PRESENCE_SECONDS = 60
#: shown when asked: back to the face after this long without a touch (s)
ASKED_SECONDS = 180
#: what someone doing something sounds like on the bus
ACTIVITY = ("recognizer_loop:wakeword", "recognizer_loop:record_begin",
            "recognizer_loop:utterance", "speak")
#: other screensavers: their pages are not "something happening", and these
#: buttons may come over them (they step aside for a page that keeps the screen)
SCREENSAVERS = ("ovos-skill-hygge", "ovos-skill-photo-frame")
#: errors a borrowed home answers with (ovos-PHAL-plugin-peers): said as they are
PEER_ERRORS = {"peer_unavailable", "peer_timeout", "not_allowed"}


class HomePanelSkill(OVOSSkill):

    @classproperty
    def runtime_requirements(self):
        # everything is in the house: no internet, and the home answers or it doesn't
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    def __init__(self, *args, **kwargs):
        self._clock = time.monotonic             # the tests use their own
        self._now = datetime.datetime.now        # the tests use their own
        self._home = None                        # ovos.home.get's answer, kept up to date
        self._site = (None, -1e9)                # (the room the home says, when it was asked)
        self._on_since = {}                      # device id -> when it was turned on (clock)
        self._events = collections.deque(maxlen=50)   # (clock, wall time, event data)
        self._outputs = []                       # the house's speakers and screens (ovos.media.output)
        self._presence = None                    # the house's scanner: who is home (ovos.netscan)
        self._presence_at = -1e9
        self._habits = None                      # read from the skill's folder when first needed
        self._pages = []                         # the pages on the screen now
        self._index = 0                          # the page on the screen now
        self._viewing = None                     # a room or page chosen on "More", in the room here's place
        self._available = None                   # whether there is a home with things to show (said on the bus)
        self._shown = None                       # "idle" or "asked" while on the screen
        self._touched = 0.0                      # last tap, while asked
        self._quiet_since = time.monotonic()
        self._playing = False
        self._holding = {}
        self._timer = None
        self._lock = threading.RLock()
        super().__init__(*args, **kwargs)

    def initialize(self):
        self._quiet_since = self._clock()
        for msg_type in ACTIVITY:
            add_event_both(self, msg_type, self.handle_activity)   # and its ovos.* name, once
        self.add_event("gui.page.show", self.handle_page)
        self.add_event("gui.page.focus", self.handle_focus)
        self.add_event("mycroft.gui.screen.close", self.handle_page_closed)
        self.add_event("ovos.common_play.player.state", self.handle_player_state)
        # the home
        self.add_event("ovos.home.changed", self.handle_home_changed)
        self.add_event("ovos.home.updated", self.handle_home_updated)
        self.add_event("ovos.home.event", self.handle_home_event)
        self.add_event("ovos.home.set", self.handle_home_set)
        # what plays on the house's speakers and screens: asked when the pages come, never waited for
        self.add_event("ovos.media.output.get.response", self.handle_outputs)
        self.add_event("ovos.media.output.changed", self.handle_outputs)
        for msg_type in ("ovos.presence.arrived", "ovos.presence.left"):
            self.add_event(msg_type, self.handle_presence)
        # a tap on the screen (gui/web/home_<n>.json, gui/qt5/HomePage.qml)
        for event, handler in (("tap", self.handle_tap), ("heat", self.handle_heat),
                               ("play", self.handle_play), ("go", self.handle_go),
                               ("here", self.handle_here), ("view", self.handle_view),
                               ("all_off", self.handle_all_off)):
            self.add_event(f"{self.skill_id}.{event}", handler)
        # the control panel's page (controlpanel.json)
        for msg_type, handler in (("devices", self.handle_panel_devices), ("pin", self.handle_panel_pin),
                                  ("unpin", self.handle_panel_unpin), ("toggle", self.handle_panel_toggle),
                                  ("now", self.handle_panel_now), ("forget", self.handle_panel_forget),
                                  ("rooms", self.handle_panel_rooms), ("show", self.handle_panel_show),
                                  ("gauges", self.handle_panel_gauges), ("gauge_on", self.handle_panel_gauge_on),
                                  ("gauge_off", self.handle_panel_gauge_off),
                                  ("available.get", self.handle_available_get),
                                  ("hide", self.handle_panel_hide)):
            self.add_event(BUS + msg_type, handler)
        self.settings_change_callback = self._settings_changed
        self._later(CHECK_SECONDS, self._check)
        # whether there is something to show: a screen's button for the house's buttons comes and goes by it
        self._later(AVAILABLE_FIRST, lambda: self._announce(self._get_home()))

    def shutdown(self):
        if self._timer:
            self._timer.cancel()
        if self._available:
            self.bus.emit(Message(BUS + "available", {"available": False}))   # taken out: the button goes
        super().shutdown()

    # -- there is something to show ------------------------------------------------

    @staticmethod
    def _has_things(home):
        return bool(home and (home.get("devices") or home.get("scenes")))

    def _announce(self, home):
        """Say on the bus when it changes whether there is a home with things to show
        (ovos.homepanel.available), so a screen can show a button for the house's buttons only then."""
        available = self._has_things(home)
        if available != self._available:
            self._available = available
            self.bus.emit(Message(BUS + "available", {"available": available}))

    def handle_panel_hide(self, message):
        """Off the screen again – a screen's button for the house's buttons, tapped while they are shown."""
        self._hide()

    def handle_available_get(self, message):
        home = self._get_home()
        self._announce(home)
        self.bus.emit(message.response({"available": self._has_things(home)}))

    # -- settings and texts -------------------------------------------------

    def _setting(self, key):
        value = self.settings.get(key)
        return DEFAULTS[key] if value is None else value

    def _flag(self, key):
        value = self._setting(key)
        if isinstance(value, str):
            return value.strip().lower() not in ("false", "0", "no", "off", "")
        return bool(value)

    def _number(self, key, low, high):
        try:
            return max(low, min(high, float(self._setting(key))))
        except (TypeError, ValueError):
            return DEFAULTS[key]

    def _words(self):
        return self.resources.load_json_file("homepanel.json")

    def _say(self, key, **values):
        self.speak(self._words()["say"][key].format(**values))

    def _settings_changed(self):
        self._redraw()

    # -- the home ------------------------------------------------------------------

    def _ask(self, msg_type, data=None, timeout=TIMEOUT):
        """The home's answer, or None. A borrowed home's own error (peers) comes back as it is."""
        msg = Message(msg_type, data or {}, {"skill_id": self.skill_id})
        reply = self.bus.wait_for_response(msg, timeout=timeout)
        return reply.data if reply else None

    def _get_home(self, fresh=False):
        with self._lock:
            if self._home is not None and not fresh:
                return self._home
        answer = self._ask("ovos.home.get")
        if not answer or answer.get("ok") is False:
            return self._home
        home = {k: answer.get(k) or [] for k in ("rooms", "devices", "scenes", "people")}
        with self._lock:
            self._home = home
            panel.note_on(self._on_since, home, self._clock())
        self._announce(home)
        return home

    def _here(self, home):
        """The room this device stands in: the skill's own setting, else what the home says."""
        room = self._setting("room")
        if room and any(r["id"] == room for r in home.get("rooms") or []):
            return room
        said, when = self._site
        if self._clock() - when > SITE_FOR:
            answer = self._ask("ovos.home.site.get", {"site_id": self._site_id()}) or {}
            said = answer.get("room_id") or None
            self._site = (said, self._clock())
        return said

    @staticmethod
    def _site_id():
        try:
            return SessionManager.get().site_id
        except Exception:  # noqa: BLE001 - no session yet
            return None

    def _ask_outputs(self):
        """Ask what the house's speakers and screens do. The answer comes as an event (handle_outputs), so a
        house without any costs no waiting."""
        self.bus.emit(Message("ovos.media.output.get", {}, {"skill_id": self.skill_id}))

    def handle_outputs(self, message):
        """The speakers and screens, and what they play: the pages follow."""
        outputs = message.data.get("outputs")
        if not isinstance(outputs, list):
            return
        self._outputs = [dict(o) for o in outputs if isinstance(o, dict) and o.get("id")]
        self._redraw()

    def handle_home_changed(self, message):
        """Things changed: kept, and the pages follow."""
        with self._lock:
            if self._home is None:
                return
            devices = {d["id"]: d for d in self._home["devices"]}
            for change in message.data.get("devices") or []:
                dev = devices.get(change.get("id"))
                if dev is None:
                    continue
                dev.setdefault("state", {}).update(change.get("state") or {})
                if "available" in change:
                    dev["available"] = change["available"]
            panel.note_on(self._on_since, self._home, self._clock())
        self._redraw()

    def handle_home_updated(self, message):
        """Things came, went or were renamed: asked again."""
        self._get_home(fresh=True)
        self._redraw()

    def handle_home_event(self, message):
        self._events.append((self._clock(), self._now(), dict(message.data)))
        self._redraw()

    def handle_home_set(self, message):
        """A thing turned on or off from this device, by voice or by a tap: a habit counted."""
        if message.context.get("skill_id") == self.skill_id:
            return                                # our own tap, counted already
        session = message.context.get("session") or {}
        site = session.get("site_id")
        if site and site != self._site_id():
            return                                # said to another device
        for dev_id in ((message.data.get("target") or {}).get("devices") or []):
            self._habit(dev_id)

    def _habit(self, dev_id):
        habits = self._load_habits()
        panel.record_habit(habits, dev_id, self._now())
        self._save_habits()

    def _habits_file(self):
        return Path(self.file_system.path) / "habits.json"

    def _load_habits(self):
        if self._habits is None:
            try:
                self._habits = json.loads(self._habits_file().read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._habits = {}
        return self._habits

    def _save_habits(self):
        try:
            self._habits_file().write_text(json.dumps(self._habits or {}), encoding="utf-8")
        except OSError as e:
            LOG.warning(f"home panel: habits not kept: {e}")

    # -- the pages ---------------------------------------------------------------

    def _build(self, home=None):
        home = home or self._get_home()
        if home is None:
            return None
        home = dict(home, outputs=self._outputs)
        words = self._words()
        settings = dict(self.settings)
        now = panel.now_page(home, words, settings, self._on_since, list(self._events),
                             self._load_habits(), self._now(), self._clock(), self._who_is_home())
        return panel.pages(home, self._here(home), words, now, settings, self._viewing)

    def _who_is_home(self, fresh=False):
        """The house's network scanner's answer (who is home), asked at most once a minute – or None
        where there is no scanner (nothing here or lent answers ovos.netscan)."""
        if fresh or self._clock() - self._presence_at > PRESENCE_SECONDS:
            self._presence_at = self._clock()
            answer = self._ask("ovos.netscan.presence.get", timeout=2)
            if answer is not None and answer.get("ok") is not False:
                self._presence = answer.get("devices") or answer.get("people") or []
        return self._presence

    def handle_presence(self, message):
        """Someone came home or left (the scanner): asked again, and shown."""
        self._who_is_home(fresh=True)
        self._redraw()

    def _show(self, how="asked", page_id=None):
        """Put the pages on the screen, at `page_id` (or the first)."""
        built = self._build(self._get_home(fresh=True))
        if built is None:
            return False
        self._ask_outputs()
        index = panel.index_of(built, page_id) if page_id else 0
        with self._lock:
            self._pages, self._index = built, index or 0
            self._shown, self._touched = how, self._clock()
            for i, page in enumerate(built):
                self.gui[f"p{i}"] = page
            self.gui["fullscreen"] = self._flag("fullscreen")
            self.gui.show_pages([f"home_{i}" for i in range(len(built))], self._index,
                                override_idle=True if how == "idle" else ASKED_SECONDS)
        self.bus.emit(Message(BUS + "shown", {"pages": [p["id"] for p in built], "asked": how == "asked"}))
        return True

    def _redraw(self):
        """While the pages are shown: drawn again with what is in the house now. Only what changed is sent;
        a page that came or went shows them all again, at the same page."""
        if self._shown is None:
            return
        built = self._build()
        if built is None:
            return
        with self._lock:
            if [p["id"] for p in built] != [p["id"] for p in self._pages]:
                current = self._pages[self._index]["id"] if self._index < len(self._pages) else None
                index = panel.index_of(built, current) if current else 0
                self._pages, self._index = built, index or 0
                for i, page in enumerate(built):
                    self.gui[f"p{i}"] = page
                self.gui.show_pages([f"home_{i}" for i in range(len(built))], self._index,
                                    override_idle=True if self._shown == "idle" else ASKED_SECONDS)
                return
            for i, page in enumerate(built):
                if page != self._pages[i]:
                    self.gui[f"p{i}"] = page
            self._pages = built

    def _hide(self):
        with self._lock:
            if self._shown is None:
                return
            self._shown = None
            self._viewing = None                   # next time, the room here first
            self.gui.release()
        self.bus.emit(Message(BUS + "hidden", {}))

    # -- taps ------------------------------------------------------------------------------

    def _device(self, dev_id):
        home = self._get_home() or {}
        return next((d for d in home.get("devices") or [] if d["id"] == dev_id), None)

    def _set(self, target, values):
        answer = self._ask("ovos.home.set", {"target": target, "set": values})
        if answer is None:
            self._say("no_home")
            return False
        error = answer.get("error")
        if isinstance(error, dict) and error.get("code") in PEER_ERRORS:
            # the home is borrowed from another device, and that device didn't answer or doesn't allow it
            self._say(error["code"], peer=error.get("peer") or self._words()["say"]["the_house"])
            return False
        if answer.get("ok") is False or any(not r.get("ok", True) for r in answer.get("results") or []):
            self._say("failed")
            return False
        return True

    def _toggle(self, dev_id):
        """A thing tapped: on or off, open or closed; a scene started."""
        home = self._get_home() or {}
        if any(s["id"] == dev_id for s in home.get("scenes") or []):
            answer = self._ask("ovos.home.scene.activate", {"id": dev_id})
            if not answer or answer.get("ok") is False:
                self._say("failed")
            return
        dev = self._device(dev_id)
        if dev is None or not panel.tappable(dev):
            return
        if panel.blind_only(dev):
            values = {"position": 0 if panel.is_on(dev) else 100}
        else:
            values = {"on": not panel.is_on(dev)}
        if self._set({"devices": [dev_id]}, values):
            with self._lock:                      # shown at once; the home's own change follows
                dev.setdefault("state", {}).update(values)
                panel.note_on(self._on_since, home, self._clock())
            self._redraw()

    def handle_tap(self, message):
        dev_id = message.data.get("id")
        if not dev_id:
            return
        self._touched = self._clock()
        self._toggle(dev_id)
        self._habit(dev_id)

    def handle_heat(self, message):
        """− or + under a thing with a target temperature."""
        self._touched = self._clock()
        dev = self._device(message.data.get("id"))
        if dev is None or "target_temperature" not in panel.caps(dev):
            return
        cap = panel.caps(dev)["target_temperature"] or {}
        try:
            step = float(message.data.get("step") or 0)
        except (TypeError, ValueError):
            return
        now = (dev.get("state") or {}).get("target_temperature")
        target = (float(now) if now is not None else 20.0) + step
        target = max(float(cap.get("min", 5)), min(float(cap.get("max", 30)), target))
        if self._set({"devices": [dev["id"]]}, {"target_temperature": target}):
            with self._lock:
                dev.setdefault("state", {})["target_temperature"] = target
            self._redraw()

    def handle_play(self, message):
        """Pause, continue, stop, quieter or louder tapped, for one that plays."""
        self._touched = self._clock()
        out = next((o for o in self._outputs if o["id"] == message.data.get("id")), None)
        do = message.data.get("do")
        if out is None:
            return
        if do in ("quieter", "louder"):
            now = float(out.get("volume") or 0)
            level = round(max(0.0, min(1.0, now + (panel.VOLUME_STEP if do == "louder" else -panel.VOLUME_STEP))), 2)
            out["volume"] = level                 # shown at once; the speaker's own answer follows
            msg_type, data = "volume", {"output": out["id"], "volume": level}
        elif do in ("pause", "resume", "stop"):
            out["state"] = {"pause": "paused", "resume": "playing", "stop": "idle"}[do]
            msg_type, data = do, {"output": out["id"]}
        else:
            return
        self.bus.emit(Message(f"ovos.media.output.{msg_type}", data, {"skill_id": self.skill_id}))
        self._redraw()
        self._later(2, self._ask_outputs)         # what it really did

    def handle_go(self, message):
        """A tab tapped: that page – or, the 📌 tab (-1), back to the room here."""
        self._touched = self._clock()
        try:
            index = int(message.data.get("index"))
        except (TypeError, ValueError):
            return
        if index == -1:
            self._viewing = None
            self._show(self._shown or "asked")
        elif 0 <= index < len(self._pages):
            self._show(self._shown or "asked", self._pages[index]["id"])

    def handle_view(self, message):
        """A room or page tapped on "More": in the first place, in front."""
        page_id = message.data.get("page")
        if not page_id:
            return
        self._viewing = page_id
        self._show(self._shown or "asked")

    def handle_focus(self, message):
        """The screen turned to another page (a swipe): kept, so a redraw stays there."""
        if message.data.get("namespace") != self.skill_id:
            return
        index = message.data.get("page_number")
        if isinstance(index, int) and 0 <= index < len(self._pages):
            self._index = index
            self._touched = self._clock()

    def handle_here(self, message):
        """"Which room am I in?" answered with a tap: kept as the skill's own setting."""
        room = message.data.get("room")
        if not room:
            return
        self.settings["room"] = room
        self.settings.store()
        self._viewing = None
        self._show(self._shown or "asked")

    def handle_all_off(self, message):
        self._touched = self._clock()
        self._set({"all": True, "kind": "light"}, {"on": False})

    # -- voice -------------------------------------------------------------------------------

    @intent_handler("show.intent")
    def handle_show(self, message):
        if not self._show("asked"):
            self._say("no_home")

    @intent_handler("show_room.intent")
    def handle_show_room(self, message):
        home = self._get_home(fresh=True)
        if home is None:
            return self._say("no_home")
        said = message.data.get("room") or ""
        room = panel.find_room(home, said)
        if room is None:
            return self._say("no_room", room=said)
        self._viewing = room
        self._show("asked")

    def can_stop(self, message=None) -> bool:
        return self._shown is not None

    def stop(self):
        if self._shown is not None:
            self._hide()
            return True
        return False

    # -- quiet or busy: as a screensaver -------------------------------------------------

    def _later(self, seconds, fn, *args):
        """fn(*args) in `seconds`, beside the skill (on Emkay, on the browser's event loop)."""
        timer = threading.Timer(seconds, fn, args)
        timer.daemon = True
        timer.start()
        if fn == self._check:
            self._timer = timer

    def handle_activity(self, message):
        """Someone talks to the assistant, or it speaks: as a screensaver it steps aside."""
        if is_name(message.msg_type, "speak") and message.context.get("skill_id") == self.skill_id:
            return
        self._quiet_since = self._clock()
        if self._shown == "idle":
            self._hide()

    def handle_page(self, message):
        source = message.data.get("__from") or ""
        if source == self.skill_id or source.startswith(SCREENSAVERS):
            return                                # ours, or another screensaver
        keep = message.data.get("__idle")
        if keep is True:
            self._holding[source] = float("inf")
        elif isinstance(keep, (int, float)) and keep > 0:
            self._holding[source] = self._clock() + keep
        self._quiet_since = self._clock()
        self._shown = None                        # it took the screen
        self._viewing = None

    def handle_page_closed(self, message):
        source = message.data.get("skill_id")
        if source == self.skill_id:
            self._shown = None
            self._viewing = None
            return
        self._holding.pop(source, None)
        self._quiet_since = self._clock()

    def handle_player_state(self, message):
        self._playing = message.data.get("state") == 1
        self._quiet_since = self._clock()

    def _check(self):
        try:
            if self._shown == "asked" and self._clock() - self._touched > ASKED_SECONDS:
                self._hide()
            elif self._shown:
                self._ask_outputs()
                self._redraw()                    # "Right now" moves with the clock
            elif self._quiet_enough():
                self._show("idle")
        except Exception as e:  # noqa: BLE001 - the next look comes anyway
            LOG.warning(f"home panel: {e}")
        finally:
            self._later(CHECK_SECONDS, self._check)

    def _quiet_enough(self):
        now = self._clock()
        held = any(until > now for until in self._holding.values())
        return (self._flag("screensaver") and self._shown is None and not self._playing and not held
                and now - self._quiet_since >= self._number("idle_minutes", 1, 240) * 60)

    # -- the control panel -----------------------------------------------------------------

    def handle_panel_devices(self, message):
        """Every thing in the home, with its room and whether it is on "Right now" for good."""
        home = self._get_home(fresh=True) or {}
        words, pinned = self._words(), self._pinned()
        items = [{"id": d["id"], "name": d.get("name") or d["id"], "room": panel.room_name(home, d.get("room")),
                  "state": panel.state_text(d, words), "on": panel.is_on(d), "pinned": d["id"] in pinned,
                  "can": panel.tappable(d)}
                 for d in home.get("devices") or []]
        items.sort(key=lambda i: (panel.plain(i["room"]), panel.plain(i["name"])))
        self.bus.emit(message.response({"items": items, "home": bool(home)}))

    def _pinned(self):
        pinned = self._setting("pinned")
        return list(pinned) if isinstance(pinned, list) else []

    def _pin(self, message, on):
        dev_id = message.data.get("id")
        pinned = [p for p in self._pinned() if p != dev_id]
        if on and dev_id:
            pinned.append(dev_id)
        self.settings["pinned"] = pinned
        self.settings.store()
        self._redraw()
        self.bus.emit(message.response({"ok": True}))

    def handle_panel_pin(self, message):
        self._pin(message, True)

    def handle_panel_unpin(self, message):
        self._pin(message, False)

    def handle_panel_toggle(self, message):
        self._toggle(message.data.get("id"))
        self.bus.emit(message.response({"ok": True}))

    def handle_panel_now(self, message):
        """What "Right now" shows at this moment, and why."""
        home = self._get_home(fresh=True)
        page = None
        if home is not None:
            page = panel.now_page(home, self._words(), dict(self.settings), self._on_since, list(self._events),
                                  self._load_habits(), self._now(), self._clock(), self._who_is_home())
        items = []
        for t in (page or {}).get("tiles", []):
            items.append({"id": t["id"], "name": f"{t['icon']} {t['name']}", "why": t["state"]})
        for i, r in enumerate((page or {}).get("readings", [])):
            items.append({"id": f"reading-{i}", "name": r["name"], "why": r["value"]})
        for g in (page or {}).get("gauges", []):
            items.append({"id": g["key"], "name": g["name"], "why": " · ".join(x for x in (g["text"], g["sub"]) if x)})
        for p in (page or {}).get("people", []):
            items.append({"id": f"person-{p['name']}", "name": p["name"], "why": p["text"]})
        self.bus.emit(message.response({"items": items}))

    def handle_panel_gauges(self, message):
        """Every reading that can be a meter on "Right now", and whether it is one."""
        home = self._get_home(fresh=True) or {}
        options = panel.gauge_options(home, self._words())
        chosen = {g["key"] for g in panel.chosen_gauges(home, self._words(), dict(self.settings))}
        items = [{"key": g["key"], "name": g["name"], "text": " · ".join(x for x in (g["text"], g["sub"]) if x),
                  "on": g["key"] in chosen} for g in options]
        self.bus.emit(message.response({"items": items}))

    def _gauge(self, message, on):
        key = message.data.get("key")
        home = self._get_home() or {}
        keys = [g["key"] for g in panel.chosen_gauges(home, self._words(), dict(self.settings))]
        keys = [k for k in keys if k != key]
        if on and key:
            keys.append(key)
        self.settings["gauges"] = keys
        self.settings.store()
        self._redraw()
        self.bus.emit(message.response({"ok": True}))

    def handle_panel_gauge_on(self, message):
        self._gauge(message, True)

    def handle_panel_gauge_off(self, message):
        self._gauge(message, False)

    def handle_panel_forget(self, message):
        self._habits = {}
        self._save_habits()
        self._redraw()
        self.bus.emit(message.response({"ok": True}))

    def handle_panel_rooms(self, message):
        home = self._get_home(fresh=True) or {}
        rooms = sorted(({"id": r["id"], "name": r.get("name") or r["id"]} for r in home.get("rooms") or []),
                       key=lambda r: panel.plain(r["name"]))
        self.bus.emit(message.response({"items": [{"id": "", "name": self._words()["room_auto"]}] + rooms}))

    def handle_panel_show(self, message):
        shown = self._show("asked")
        self.bus.emit(message.response({"ok": shown} if shown else {"error": "homepanel.err.no_home"}))
