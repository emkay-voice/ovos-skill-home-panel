"""What the house's buttons show: the pages, built from the home.

The home is ovos-PHAL-plugin-home's answer to ``ovos.home.get`` (its SPEC.md):
rooms, devices and scenes. Nothing here talks to the bus or knows OVOS, so the
pages and the rules of "Right now" are tested on their own.

A page is a dict the screen draws (gui/web/home_<n>.json, gui/qt5/home_<n>.qml):

    {"kind", "id", "title", "tab", "note", "players", "tiles", "heat", "readings", "rooms", "places", "all_off",
     "tabs"}

* ``tiles``: things to tap – a light, a plug, a blind, a scene – lit when on, with the icon Home
  Assistant shows for it (Material Design Icons, mdi.py) and an emoji for a screen that can't draw it;
* ``players``: what plays on the room's speakers and screens – pause, stop and the volume; nothing while they are quiet;
* ``heat``: − and + for each thing with a target temperature;
* ``readings``: what can only be read – temperatures, a door that is open;
* ``rooms``: only on the page that asks which room the device stands in;
* ``places``: only on "More" – every room and page, tapped to open it in the first place;
* ``tabs``: every page's name, the current one lit – tapped to go there (index -1: back to the room here).
"""
from __future__ import annotations

import base64
import datetime
import re
import unicodedata
from typing import Optional

from .mdi import PATHS as MDI

#: no more pages than this (the screen has a file for each)
MAX_PAGES = 4
#: no more on "Right now" than this
NOW_TILES = 9
NOW_READINGS = 6

ICONS = {"light": "💡", "outlet": "🔌", "switch": "🔘", "blind": "🪟", "climate": "🌡️",
         "air_purifier": "🍃", "fan": "🌀", "sensor": "📟", "button": "🔲", "vacuum": "🧹", "speaker": "🔊", "screen": "📺", "pause": "⏸️", "resume": "▶️", "stop": "⏹️",
         "quieter": "🔉", "louder": "🔊",
         "other": "⚙️", "scene": "🎬"}
#: the icon Home Assistant shows for each kind of thing (Material Design Icons): (on, off)
MDI_KIND = {"light": ("lightbulb", "lightbulb-outline"), "outlet": ("power-plug", "power-plug-off"),
            "switch": ("toggle-switch-variant", "toggle-switch-variant-off"), "blind": ("blinds-open", "blinds"),
            "climate": ("thermostat", "thermostat"), "fan": ("fan", "fan-off"),
            "air_purifier": ("air-purifier", "air-purifier"), "vacuum": ("robot-vacuum", "robot-vacuum"),
            "sensor": ("eye", "eye"), "button": ("gesture-tap-button", "gesture-tap-button"),
            "other": ("devices", "devices"), "scene": ("palette", "palette"),
            # a speaker or a screen that plays, and what can be done with it
            "speaker": ("speaker", "speaker"), "screen": ("television", "television"), "pause": ("pause", "pause"),
            "resume": ("play", "play"), "stop": ("stop", "stop"), "quieter": ("volume-minus", "volume-minus"),
            "louder": ("volume-plus", "volume-plus")}
#: a light that is on is yellow, as in Home Assistant; anything else that is on, Emkay's blue
COLOR_LIGHT, COLOR_ON, COLOR_OFF, COLOR_GONE = "#FDD835", "#22a7f0", "#c7d0dc", "#555555"
#: what is "on" in the sense of "left on" – and so goes on "Right now" when on for long
LEFT_ON = ("light", "outlet", "switch", "fan", "air_purifier")
#: what is read, in this order: capability -> state field
READ = (("temperature", "temperature"), ("humidity", "humidity"), ("contact", "open"),
        ("co2", "co2"), ("pm25", "pm25"), ("leak", "leak"), ("smoke", "smoke"),
        ("motion", "motion"), ("power", "power"), ("soil_moisture", "soil_moisture"), ("price", "price"))
#: events worth a line on "Right now" while they are recent
EVENTS = ("contact.opened", "leak.detected", "smoke.detected", "battery.low", "device.unavailable",
          "button.pressed", "person.arrived", "person.left")

#: what "Right now" does unless the settings say otherwise
NOW_DEFAULTS = {"pinned": [], "now_long_on": True, "long_on_hours": 3, "now_open": True,
                "now_habits": True, "habit_days": 3, "now_events": True, "events_minutes": 30,
                "now_people": True, "now_plants": True, "gauges": None,
                # the pages that can be turned off on the control panel (the room here always shows)
                "page_now": True, "page_scenes": True, "page_heat": True, "page_plants": True, "page_rooms": True,
                "page_all": True}
#: where a meter's half ring goes from and to
GAUGE_RANGE = {"temperature": (0, 30), "humidity": (0, 100), "battery": (0, 100), "co2": (400, 2000),
               "soil_moisture": (0, 100), "power": (0, 5000), "price": (0, 5)}
#: no more meters on "Right now" than this
NOW_GAUGES = 4
#: no more speakers and screens that play on a page than this
MAX_PLAYERS = 3
#: one tap on "quieter" or "louder"
VOLUME_STEP = 0.1
#: someone came home or left – lines on "Right now" too
PEOPLE_EVENTS = ("person.arrived", "person.left")


# ---- one thing ----------------------------------------------------------------

def number(value, words, digits=1) -> str:
    """21.5 -> "21,5" where the language writes a comma; 21.0 -> "21"."""
    try:
        v = round(float(value), digits)
    except (TypeError, ValueError):
        return str(value)
    text = str(int(v)) if v == int(v) else f"{v:.{digits}f}"
    return text.replace(".", words.get("decimal", "."))


def caps(dev: dict) -> dict:
    return dev.get("capabilities") or {}


def tappable(dev: dict) -> bool:
    """Turned on and off, or opened and closed, with a tap."""
    return "on_off" in caps(dev) or "position" in caps(dev)


def blind_only(dev: dict) -> bool:
    return "position" in caps(dev) and "on_off" not in caps(dev)


def is_on(dev: dict) -> bool:
    if dev.get("available") is False:
        return False
    state = dev.get("state") or {}
    if blind_only(dev):
        return (state.get("position") or 0) > 0
    return bool(state.get("on"))


def state_text(dev: dict, words: dict) -> str:
    """What the tile says under the name: "On", "60 %", "Closed", "40 % open"."""
    w = words["state"]
    if dev.get("available") is False:
        return w["unavailable"]
    state = dev.get("state") or {}
    if blind_only(dev):
        pos = state.get("position")
        if pos is None:
            return ""
        if pos <= 0:
            return w["closed"]
        if pos >= 100:
            return w["open"]
        return w["open_pct"].format(pct=number(pos, words, 0))
    on = state.get("on")
    if on is None:
        return ""
    if dev.get("kind") == "vacuum":
        return w["cleaning"] if on else w["docked"]
    if on and "brightness" in caps(dev) and state.get("brightness") is not None:
        return f"{number(state['brightness'], words, 0)} %"
    return w["on"] if on else w["off"]


def image(kind: str, on: bool, available: bool = True) -> str:
    """The thing's icon as Home Assistant shows it, coloured by its state – as a data: URI, which every
    GUI-1 screen takes (GUI-1 allows http(s) and data:image/ only)."""
    names = MDI_KIND.get(kind, MDI_KIND["other"])
    color = COLOR_GONE if not available else (COLOR_LIGHT if kind == "light" else COLOR_ON) if on else COLOR_OFF
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24">'
           f'<path fill="{color}" d="{MDI[names[0] if on else names[1]]}"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def tile(dev: dict, words: dict, why: Optional[str] = None) -> dict:
    on = is_on(dev)
    return {"id": dev["id"], "name": dev.get("name") or dev["id"],
            "icon": ICONS.get(dev.get("kind"), ICONS["other"]),
            "image": image(dev.get("kind"), on, dev.get("available") is not False),
            "state": why if why is not None else state_text(dev, words), "on": on}


def scene_tile(scene: dict, room_name: str = "") -> dict:
    return {"id": scene["id"], "name": scene.get("name") or scene["id"], "icon": ICONS["scene"],
            "image": image("scene", True), "state": room_name, "on": False}


def heat(dev: dict, words: dict) -> list:
    """− and + for a thing with a target temperature."""
    if "target_temperature" not in caps(dev) or dev.get("available") is False:
        return []
    cap = caps(dev)["target_temperature"] or {}
    step = float(cap.get("step") or 0.5)
    target = (dev.get("state") or {}).get("target_temperature")
    text = f"{number(target, words)}°" if target is not None else "–"
    name = dev.get("name") or dev["id"]
    return [{"id": dev["id"], "name": name, "symbol": "−", "target": text, "step": -step},
            {"id": dev["id"], "name": name, "symbol": "+", "target": text, "step": step}]


def readings(dev: dict, words: dict) -> list:
    """What can be read off a thing: "21,5°", "45 %", "Open"."""
    if dev.get("available") is False:
        return []
    state, have, w = dev.get("state") or {}, caps(dev), words["state"]
    name = dev.get("name") or dev["id"]
    out = []
    for cap, field in READ:
        value = state.get(field)
        if cap not in have or value is None:
            continue
        if cap == "temperature":
            text = f"{number(value, words)}°"
        elif cap == "humidity":
            text = f"{number(value, words, 0)} %"
        elif cap == "contact":
            text = w["open"] if value else w["closed"]
        elif cap == "co2":
            text = f"{number(value, words, 0)} ppm"
        elif cap == "pm25":
            text = f"{number(value, words, 0)} µg/m³"
        elif cap == "power":
            if not value:                       # a plug that draws nothing says nothing
                continue
            text = f"{number(value, words, 0)} W"
        elif cap == "soil_moisture":
            text = f"🪴 {number(value, words, 0)} %"
        elif cap == "price":
            text = f"{number(value, words, 2)} {(have.get('price') or {}).get('currency') or ''}".strip()
        elif not value:                         # leak, smoke, motion: only while there is some
            continue
        else:
            text = w["motion"] if cap == "motion" else w["detected"]
        out.append({"value": text, "name": name})
    return out


# ---- what plays ---------------------------------------------------------------------

def playing(home: dict, room_id: Optional[str] = None) -> list:
    """The house's speakers and screens that play or are paused (``ovos.media.output.get``'s outputs), in a
    room or everywhere. A quiet one is left out: there is nothing to do with it."""
    found = [o for o in home.get("outputs") or [] if o.get("state") in ("playing", "paused")]
    if room_id is not None:
        found = [o for o in found if find_room(home, o.get("room") or "") == room_id]
    return sorted(found, key=lambda o: (o["state"] != "playing", plain(o.get("room") or ""), plain(o.get("name") or "")))


def players(home: dict, words: dict, room_id: Optional[str] = None) -> list:
    """Tiles for each one that plays: what it is, pause or continue, stop, and the volume down and up."""
    w, out = words.get("player") or {}, []
    for o in playing(home, room_id)[:MAX_PLAYERS]:
        on, volume = o["state"] == "playing", o.get("volume")
        kind = "screen" if o.get("video") or o.get("tv") else "speaker"
        name = o.get("name") or o["id"]
        where = [] if room_id is not None else [o.get("room") or ""]
        sub = where + ([name] if o.get("title") else [])
        if not on:
            sub.append(w.get("paused", "paused"))

        def button(do, label, state="", icon=None, lit=False):
            icon = icon or do
            return {"id": o["id"], "do": do, "name": label, "state": state, "icon": ICONS[icon],
                    "image": image(icon, lit), "on": lit}
        hold = "pause" if on else "resume"
        out.append(button(hold, o.get("title") or name, " · ".join(x for x in sub if x), kind, on))
        out.append(button(hold, w.get(hold, hold)))
        out.append(button("stop", w.get("stop", "stop")))
        if volume is not None:                      # one that doesn't tell its volume can't be turned up
            level = f"{number(float(volume) * 100, words, 0)} %"
            out.append(button("quieter", w.get("quieter", "−"), level))
            out.append(button("louder", w.get("louder", "+"), level))
    return out


# ---- meters -------------------------------------------------------------------------

def is_car(dev: dict) -> bool:
    """Something charged that goes places: its battery is worth a meter (a remote's isn't)."""
    return bool({"charging", "plugged", "range"} & set(caps(dev)))


def gauge_options(home: dict, words: dict) -> list:
    """Every reading that can be a meter: temperatures, humidity and CO₂ of sensors, and a car's
    charge. Each with a key ("<device>|<field>") the settings keep."""
    out = []
    for dev in sorted(home.get("devices") or [], key=lambda d: plain(d.get("name") or "")):
        if dev.get("available") is False:
            continue
        state, have = dev.get("state") or {}, caps(dev)
        fields = []
        if dev.get("kind") in ("sensor", "weather"):
            fields += [f for f in ("temperature", "humidity", "co2", "price") if f in have]
        if "battery" in have and is_car(dev):
            fields.append("battery")
        if "power" in have and dev.get("kind") == "sensor":
            fields.append("power")
        for field in fields:
            value = state.get(field)
            if value is None:
                continue
            out.append(gauge(dev, field, value, home, words))
    return out


def thing_name(dev: dict, words: dict) -> str:
    """Its name – the weather is "Outside", whatever the hub calls it ("Home", "Forecast")."""
    if dev.get("kind") == "weather":
        return (words.get("weather") or {}).get("name") or dev.get("name") or dev["id"]
    return dev.get("name") or dev["id"]


def gauge(dev: dict, field: str, value, home: dict, words: dict) -> dict:
    low, high = GAUGE_RANGE[field]
    state, w = dev.get("state") or {}, words.get("car") or {}
    currency = (caps(dev).get("price") or {}).get("currency") or ""
    if field == "price":
        high = max(high, float(value) * 1.5)       # a dearer country's prices still fit
    text = {"temperature": f"{number(value, words)}°", "humidity": f"{number(value, words, 0)} %",
            "co2": f"{number(value, words, 0)} ppm", "battery": f"{number(value, words, 0)} %",
            "soil_moisture": f"{number(value, words, 0)} %", "power": f"{number(value, words, 0)} W",
            "price": f"{number(value, words, 2)} {currency}".strip()}[field]
    sub = []
    if field == "price":
        sub.append((words.get("price") or {}).get("per_kwh", "/kWh"))
    elif dev.get("kind") == "weather" and state.get("condition"):
        sub.append((words.get("weather") or {}).get(state["condition"], ""))
    elif field == "battery":
        if state.get("charging"):
            sub.append(w.get("charging", "charging"))
        elif state.get("plugged"):
            sub.append(w.get("plugged", "plugged in"))
        if state.get("range") is not None:
            sub.append(f"{number(state['range'], words, 0)} km")
    else:
        sub.append(room_name(home, dev.get("room")))
    return {"key": f"{dev['id']}|{field}", "id": dev["id"], "field": field, "name": thing_name(dev, words),
            "value": value, "min": low, "max": high, "text": text, "sub": " · ".join(x for x in sub if x)}


def default_gauges(options: list, home: dict) -> list:
    """Unless chosen on the control panel, in this order: the weather outside, a car's charge, the price of a
    kWh, what the house uses now, the house's own temperatures (sensors in no room)."""
    devices = {d["id"]: d for d in home.get("devices") or []}

    def rank(g):
        dev = devices.get(g["id"], {})
        if dev.get("kind") == "weather":
            return 0 if g["field"] == "temperature" else None
        if g["field"] == "power":
            # the house's own use: a meter in no room, or one that also counts the energy (an electricity
            # meter, wherever the hub put it) – not a lamp's plug
            return 3 if not dev.get("room") or "energy" in caps(dev) else None
        if g["field"] in ("battery", "price"):
            return {"battery": 1, "price": 2}[g["field"]]
        if g["field"] == "temperature" and not dev.get("room"):
            return 4
        return None
    ranked = sorted((r, i, g["key"]) for i, g in enumerate(options) if (r := rank(g)) is not None)
    return [key for _, _, key in ranked]


def chosen_gauges(home: dict, words: dict, settings: dict) -> list:
    options = gauge_options(home, words)
    keys = setting(settings, "gauges")
    if not isinstance(keys, list):
        keys = default_gauges(options, home)
    by_key = {g["key"]: g for g in options}
    return [by_key[k] for k in keys if k in by_key][:NOW_GAUGES]


# ---- who is home -------------------------------------------------------------------

def people(home: dict, presence: Optional[list], words: dict) -> list:
    """Who is home: the home's people (Home Assistant's persons, a hub's presence) and the house's
    network scanner, one per name – home if either says so. Home or away, never where."""
    w = words.get("people") or {}
    found: dict = {}
    for p in home.get("people") or []:
        if p.get("name"):
            found[plain(p["name"])] = {"name": p["name"], "home": p.get("home"), "since": p.get("since")}
    for p in presence or []:
        name = p.get("name") or ""
        if not name:
            continue
        here = str(p.get("state", "")).lower() == "home" if "state" in p else p.get("home")
        known = found.setdefault(plain(name), {"name": name, "home": None, "since": None})
        if here:
            known["home"] = True
        elif known["home"] is None and here is not None:
            known["home"] = False
    out = []
    for p in sorted(found.values(), key=lambda p: (p["home"] is not True, plain(p["name"]))):
        if p["home"] is None:
            continue
        text = w.get("home", "home") if p["home"] else w.get("away", "away")
        out.append({"name": p["name"], "home": bool(p["home"]), "text": text})
    return out


# ---- plants ----------------------------------------------------------------------------

def is_plant(dev: dict) -> bool:
    return dev.get("kind") == "plant" or bool({"soil_moisture", "thirsty"} & set(caps(dev)))


def thirsty(dev: dict) -> bool:
    state = dev.get("state") or {}
    if "thirsty" in state:
        return bool(state["thirsty"])
    return state.get("soil_moisture") is not None and float(state["soil_moisture"]) < 15


def plants_page(home: dict, words: dict) -> Optional[dict]:
    """The plants: the thirsty ones first, each with its soil as a meter."""
    plants = [d for d in home.get("devices") or [] if is_plant(d) and d.get("available") is not False]
    if not plants:
        return None
    w = words.get("plant") or {}
    plants.sort(key=lambda d: (not thirsty(d), plain(room_name(home, d.get("room"))), plain(d.get("name") or "")))
    meters, reads = [], []
    for d in plants:
        why = w.get("thirsty", "thirsty") if thirsty(d) else w.get("ok", "fine")
        soil = (d.get("state") or {}).get("soil_moisture")
        if soil is not None:
            g = gauge(d, "soil_moisture", soil, home, words)
            g["sub"] = " · ".join(x for x in (room_name(home, d.get("room")), why) if x)
            meters.append(g)
        else:
            reads.append({"value": why, "name": " · ".join(x for x in (d.get("name"), room_name(home, d.get("room"))) if x)})
    t = words["pages"].get("plants", "Plants")
    return _page("plants", "plants", t, t, gauges=meters, readings=reads)


# ---- heat ------------------------------------------------------------------------------

def heat_page(home: dict, words: dict) -> Optional[dict]:
    """All the heat at once: each thermostat's temperature as a meter, and its − and +. Only with two or
    more – one thermostat is on its room's page."""
    climates = sorted((d for d in home.get("devices") or []
                       if "target_temperature" in caps(d) and d.get("available") is not False),
                      key=lambda d: (plain(room_name(home, d.get("room"))), plain(d.get("name") or "")))
    if len(climates) < 2:
        return None
    meters = []
    for d in climates:
        st = d.get("state") or {}
        if st.get("temperature") is None:
            continue
        g = gauge(d, "temperature", st["temperature"], home, words)
        target = st.get("target_temperature")
        g["sub"] = " · ".join(x for x in (room_name(home, d.get("room")),
                                          f"→ {number(target, words)}°" if target is not None else "") if x)
        meters.append(g)
    t = words["pages"].get("heat", "Heat")
    # − and + say the room too: two radiators are both "Radiator"
    ups = [dict(h, name=" · ".join(x for x in (h["name"], room_name(home, d.get("room"))) if x))
           for d in climates for h in heat(d, words)]
    return _page("heat", "heat", t, t, gauges=meters, heat=ups)


# ---- rooms -----------------------------------------------------------------------

def plain(text: str) -> str:
    """Lower case, without punctuation: "Køkken" and "køkkenet" compare."""
    return re.sub(r"[^\w ]+", " ", unicodedata.normalize("NFC", (text or "").lower())).strip()


def find_room(home: dict, said: str) -> Optional[str]:
    """The room a few words name: "the kitchen", "køkkenet", "stuen" for "Stue"."""
    said = plain(said)
    if not said:
        return None
    best = (0, None)
    for room in home.get("rooms") or []:
        for name in [room.get("name") or ""] + list(room.get("aliases") or []):
            name = plain(name)
            if len(name) < 2:
                continue
            if said == name:
                score = 100
            elif re.search(rf"\b{re.escape(name)}\b", said):
                score = 80 + len(name)
            elif any(word.startswith(name) or (len(word) >= 3 and name.startswith(word))
                     for word in said.split()):
                score = 50 + len(name)
            else:
                continue
            if score > best[0]:
                best = (score, room["id"])
    return best[1]


def room_name(home: dict, room_id: Optional[str]) -> str:
    for room in home.get("rooms") or []:
        if room["id"] == room_id:
            return room.get("name") or room_id
    return ""


def in_room(home: dict, room_id: str) -> list:
    return sorted((d for d in home.get("devices") or [] if d.get("room") == room_id),
                  key=lambda d: plain(d.get("name") or ""))


# ---- pages -------------------------------------------------------------------

def _page(kind, pid, title, tab, **parts) -> dict:
    page = {"kind": kind, "id": pid, "title": title, "tab": tab, "note": "", "players": [], "tiles": [], "heat": [],
            "readings": [], "rooms": [], "all_off": "", "gauges": [], "people": [], "places": []}
    page.update(parts)
    return page


def room_page(home: dict, room_id: str, words: dict, kind="room", tab=None) -> dict:
    devices = in_room(home, room_id)
    name = room_name(home, room_id)
    page = _page(kind, room_id, name, tab or name, players=players(home, words, room_id),
                 tiles=[tile(d, words) for d in devices if tappable(d)],
                 heat=[h for d in devices for h in heat(d, words)],
                 readings=[r for d in devices for r in readings(d, words)])
    page["tiles"] += [scene_tile(s) for s in home.get("scenes") or [] if s.get("room") == room_id]
    if not (page["players"] or page["tiles"] or page["heat"] or page["readings"]):
        page["note"] = words["notes"]["empty_room"]
    return page


def scenes_page(home: dict, words: dict) -> Optional[dict]:
    scenes = sorted(home.get("scenes") or [], key=lambda s: plain(s.get("name") or ""))
    if not scenes:
        return None
    t = words["pages"]["scenes"]
    return _page("scenes", "scenes", t, t, tiles=[scene_tile(s, room_name(home, s.get("room"))) for s in scenes])


def all_page(home: dict, words: dict) -> dict:
    """The whole house: only what is on or open – and a button to turn every light off."""
    devices = sorted(home.get("devices") or [],
                     key=lambda d: (plain(room_name(home, d.get("room"))), plain(d.get("name") or "")))
    tiles = [tile(d, words, " · ".join(x for x in (room_name(home, d.get("room")), state_text(d, words)) if x))
             for d in devices if tappable(d) and is_on(d)]
    reads = []
    for d in devices:
        reads += [dict(r, name=" · ".join(x for x in (r["name"], room_name(home, d.get("room"))) if x))
                  for r in readings(d, words)
                  if r["value"] in (words["state"]["open"], words["state"]["detected"])]
    t = words["pages"]["all"]
    page = _page("all", "all", t, t, players=players(home, words), tiles=tiles, readings=reads)
    if any(d.get("kind") == "light" and is_on(d) for d in devices):
        page["all_off"] = words["all_off"]
    if not tiles and not reads and not page["players"]:
        page["note"] = words["notes"]["nothing_on"]
    return page


def pick_page(home: dict, words: dict) -> dict:
    """The device's room isn't known: the rooms, to tap the one it stands in."""
    rooms = sorted(({"id": r["id"], "name": r.get("name") or r["id"]} for r in home.get("rooms") or []),
                   key=lambda r: plain(r["name"]))
    t = words["pages"]["pick"]
    return _page("pick", "pick", t, t, note=words["notes"]["pick"], rooms=rooms)


def lit(home: dict, room_id: Optional[str] = None) -> int:
    """How many things are on, in a room or the whole house."""
    return sum(1 for d in home.get("devices") or []
               if (room_id is None or d.get("room") == room_id) and tappable(d) and is_on(d))


def _others(home: dict, here: Optional[str]) -> list:
    """The rooms with something in them, here first."""
    used = {d.get("room") for d in home.get("devices") or []} | {s.get("room") for s in home.get("scenes") or []}
    rooms = sorted((r for r in home.get("rooms") or [] if r["id"] in used or r["id"] == here),
                   key=lambda r: (r["id"] != here, plain(r.get("name") or "")))
    return rooms


def more_pages(home: dict, here: Optional[str], words: dict, settings: dict) -> dict:
    """What "More" leads to, page id -> the page: the rooms, heat, plants, the whole house – those the
    settings haven't turned off."""
    out = {}
    if flag(settings, "page_rooms"):
        for r in _others(home, here):
            out[r["id"]] = room_page(home, r["id"], words)
    warm = heat_page(home, words) if flag(settings, "page_heat") else None
    if warm:
        out["heat"] = warm
    green = plants_page(home, words) if flag(settings, "page_plants") else None
    if green:
        out["plants"] = green
    if flag(settings, "page_all"):
        out["all"] = all_page(home, words)
    return out


def more_page(home: dict, here: Optional[str], words: dict, choices: dict, viewing: Optional[str]) -> dict:
    """ "More": a tile for each room and each page there, to open in the first place."""
    w = words["pages"]
    on_text = words.get("more", {}).get("on", "{n} on")
    places = []
    for pid, page in choices.items():
        if page["kind"] == "room":
            n = lit(home, pid)
            name = f"📌 {page['title']}" if pid == here else page["title"]
            places.append({"id": pid, "name": name, "sub": on_text.format(n=n) if n else "",
                           "on": pid == viewing or (viewing is None and pid == here)})
        else:
            n = lit(home) if pid == "all" else 0
            places.append({"id": pid, "name": page["title"], "sub": on_text.format(n=n) if n else "",
                           "on": pid == viewing})
    t = w.get("more", "More")
    return _page("more", "more", t, f"{t} ▾", places=places)


def pages(home: dict, here: Optional[str], words: dict, now: Optional[dict] = None,
          settings: Optional[dict] = None, viewing: Optional[str] = None) -> list:
    """The pages swiped between – few, so the tabs stay one line: the room here (📌), or another room or
    page chosen on "More" in its place; right now; scenes; and "More", where every room, the heat, the
    plants and the whole house are. Each page carries the tabs; with another room in front, a 📌 tab
    goes back to the room here."""
    settings = settings or {}
    if not (home.get("devices") or home.get("scenes")):
        # no smart home yet: say how to get one, rather than an empty page
        t = words["pages"].get("none", "No buttons yet")
        page = _page("none", "none", t, t, note=words["notes"].get("none", ""))
        page["tabs"] = [{"index": 0, "name": t, "current": True}]
        return [page]
    rooms = {r["id"] for r in home.get("rooms") or []}
    choices = more_pages(home, here, words, settings)
    out = []
    if viewing and viewing != here and viewing in choices:
        out.append(dict(choices[viewing]))
    elif here in rooms:
        viewing = None
        out.append(room_page(home, here, words, kind="here", tab=f"📌 {room_name(home, here)}"))
    elif rooms:
        viewing = None
        out.append(pick_page(home, words))
    else:
        viewing = None
    if now and flag(settings, "page_now"):
        out.append(now)
    scenes = scenes_page(home, words) if flag(settings, "page_scenes") else None
    if scenes:
        out.append(scenes)
    if choices:
        out.append(more_page(home, here, words, choices, viewing))
    if not out:
        out.append(all_page(home, words))
    back = viewing is not None and here in rooms
    for i, page in enumerate(out):
        # just the pin: the tabs stay one line on a phone
        tabs = [{"index": -1, "name": "📌", "current": False}] if back else []
        page["tabs"] = tabs + [{"index": j, "name": p["tab"], "current": i == j} for j, p in enumerate(out)]
    return out


def index_of(pages_: list, page_id: str) -> Optional[int]:
    return next((i for i, p in enumerate(pages_) if p["id"] == page_id), None)


# ---- "Right now" ---------------------------------------------------------------------

def note_on(on_since: dict, home: dict, now: float) -> None:
    """Keep when each thing was turned on (a thing already on counts from now)."""
    for dev in home.get("devices") or []:
        if is_on(dev):
            on_since.setdefault(dev["id"], now)
        else:
            on_since.pop(dev["id"], None)


def record_habit(habits: dict, dev_id: str, when: datetime.datetime) -> None:
    """A thing was pressed from this device at this hour: counted once a day."""
    slot = habits.setdefault(dev_id, {}).setdefault(str(when.hour), {"days": 0, "last": ""})
    day = when.date().isoformat()
    if slot.get("last") != day:
        slot["days"] = int(slot.get("days", 0)) + 1
        slot["last"] = day


def habits_due(habits: dict, hour: int, min_days: int) -> list:
    """What is usually pressed at this hour, most often first."""
    found = []
    for dev_id, hours in habits.items():
        slot = hours.get(str(hour)) or {}
        if slot.get("days", 0) >= min_days:
            found.append((slot["days"], dev_id))
    return [dev_id for _, dev_id in sorted(found, reverse=True)]


def setting(settings: dict, key: str):
    value = settings.get(key)
    return NOW_DEFAULTS[key] if value is None or value == "" else value


def flag(settings: dict, key: str) -> bool:
    value = setting(settings, key)
    if isinstance(value, str):
        return value.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(value)


def num(settings: dict, key: str, low: float, high: float) -> float:
    try:
        return max(low, min(high, float(setting(settings, key))))
    except (TypeError, ValueError):
        return NOW_DEFAULTS[key]


def now_page(home: dict, words: dict, settings: dict, on_since: dict, events: list, habits: dict,
             now: datetime.datetime, clock: float, presence: Optional[list] = None) -> Optional[dict]:
    """"Right now": what is worth a look at this moment, by the rules the settings turn on.

    * players – what plays on the house's speakers and screens;
    * pinned – what the user put here for good;
    * habits – what is usually pressed from this device at this hour;
    * long on – a light or a plug that has been on for hours;
    * open – a door or a window that stands open;
    * events – what just happened in the house (a door opened, water, a battery low).

    `events` are (clock, wall time, ovos.home.event's data). None when there is nothing
    to show: the page is left out."""
    devices = {d["id"]: d for d in home.get("devices") or []}
    tiles, seen = [], set()

    def add(dev_id, why=None):
        dev = devices.get(dev_id)
        if dev is None or dev_id in seen or not tappable(dev) or len(tiles) >= NOW_TILES:
            return
        seen.add(dev_id)
        tiles.append(tile(dev, words, why))

    pinned = setting(settings, "pinned")
    for dev_id in pinned if isinstance(pinned, list) else []:
        add(dev_id)
    if flag(settings, "now_habits"):
        for dev_id in habits_due(habits, now.hour, int(num(settings, "habit_days", 1, 60))):
            add(dev_id, words["why"]["habit"])
    if flag(settings, "now_long_on"):
        hours = num(settings, "long_on_hours", 0.5, 48)
        long_on = sorted(((clock - since, dev_id) for dev_id, since in on_since.items()
                          if clock - since >= hours * 3600), reverse=True)
        for seconds, dev_id in long_on:
            if devices.get(dev_id, {}).get("kind") in LEFT_ON and is_on(devices[dev_id]):
                add(dev_id, words["why"]["long_on"].format(hours=number(seconds / 3600, words, 0)))
    reads = []
    if flag(settings, "now_open"):
        for dev in devices.values():
            if "contact" in caps(dev) and (dev.get("state") or {}).get("open") and dev.get("available") is not False:
                reads.append({"value": words["state"]["open"], "name": dev.get("name") or dev["id"]})
    if flag(settings, "now_events"):
        since = clock - num(settings, "events_minutes", 1, 24 * 60) * 60
        for when, wall, ev in sorted(events, key=lambda e: e[0], reverse=True):
            if when < since or ev.get("type") not in EVENTS:
                continue
            dev = devices.get(ev.get("device")) or {}
            name = dev.get("name") or ev.get("device") or (ev.get("data") or {}).get("name") or ""
            what = words["events"][ev["type"]]
            reads.append({"value": wall.strftime("%H:%M"), "name": f"{name}: {what}" if name else what})
    if flag(settings, "now_plants"):
        for dev in devices.values():
            if is_plant(dev) and thirsty(dev) and dev.get("available") is not False:
                reads.append({"value": (words.get("plant") or {}).get("thirsty", "thirsty"),
                              "name": dev.get("name") or dev["id"]})
    reads = reads[:NOW_READINGS]
    who = people(home, presence, words) if flag(settings, "now_people") else []
    if len(who) < 2:
        who = []                              # one person in the house is no news
    meters = chosen_gauges(home, words, settings)
    plays = players(home, words)
    if not tiles and not reads and not who and not meters and not plays:
        return None
    t = words["pages"]["now"]
    return _page("now", "now", t, t, players=plays, tiles=tiles, readings=reads, people=who, gauges=meters)
