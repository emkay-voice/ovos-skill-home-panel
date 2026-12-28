# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-home-panel/main/icon.png' card_color='#000000' width='50' height='50' style='vertical-align:bottom'/> Home buttons

> **Alpha** – 0.1.0a1, the first version. It works, and it will change as it is used.

The home's buttons on the screen. The room the screen stands in comes first, then **Right now** – what is
worth a look at this moment – the scenes, the other rooms and the whole house. Swipe between them, or tap a
name at the top; tap a thing to turn it on or off. It can also come by itself as a screensaver.
Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

## Examples

- "Show the home buttons"
- "Show the buttons in the kitchen"
- "Show the house"

## The pages

<img src="https://raw.githubusercontent.com/emkay-voice/ovos-skill-home-panel/main/docs/screen-room.png" alt="A room's page on a landscape screen: the blind and the floor lamp to tap, − and + for the heat, the door that is open" width="560"> <img src="https://raw.githubusercontent.com/emkay-voice/ovos-skill-home-panel/main/docs/screen-now.png" alt="Right now on a phone: the lamp you usually turn on now, the light that has been on for four hours, the front door that is open" width="180"> <img src="https://raw.githubusercontent.com/emkay-voice/ovos-skill-home-panel/main/docs/screen-more.png" alt="More on a phone: every room with how many things are on, the room here first with a pin, then the heat and the whole house" width="180">

At the top, one line that never wraps: **📌 the room here · Right now · Scenes · More ▾**. Those few are swiped between; everything else is one tap away on *More*.

| Page | What is on it |
|---|---|
| 📌 **Here** | The room this screen stands in: its lights, plugs and blinds to tap, − and + for the heat, and what can only be read (temperatures, a door that is open). A room or page chosen on *More* takes its place, with a 📌 tab back to the room here; the next time the buttons are shown, the room here is first again. |
| **Right now** | What is worth a look at this moment – see below. Left out when there is nothing. |
| **Scenes** | The home's scenes, one tap each. Left out when there are none. |
| **More ▾** | Every room with something in it (the room here first, with 📌), how many things are on in each, and the pages below – tap one to open it in the first place. |

On *More*:

| Page | What is on it |
|---|---|
| **The rooms** | One page each, A to Z. A room with nothing in it is left out. |
| **Heat** | Every thermostat at once: its temperature as a meter, and − and + for each. Only with two or more. |
| **Plants** | The home's plants, the thirsty ones first, each with its soil as a meter. Only when there are plants. |
| **Whole house** | Only what is on or open, everywhere – and a button to turn every light off. |

Every page but *Here* can be turned off on the control panel's page.

Every thing has the icon Home Assistant shows for it – the lightbulb, the plug, the blinds, the thermostat – so it looks the way people already know it; a light that is on is yellow, as in Home Assistant, anything else that is on is Emkay's blue.

A tap on a light, a plug or a switch turns it on or off, on a blind opens or closes it, on a scene starts
it. A thing that is on is lit. The pages follow the house while they are shown: a lamp turned on by voice,
or by someone at the wall, lights up here too.

### What plays

When a speaker or a screen in the house plays something, its buttons come at the top of its room's page, and on *Right now* and
*Whole house*: what it is, pause or continue, stop, and the volume down and up. So the radio in the kitchen can be turned off from the
living room. A quiet speaker takes no room at all. The speakers and screens are those
[ovos-PHAL-plugin-media-output](https://github.com/emkay-voice/ovos-PHAL-plugin-media-output) knows – Chromecasts, Kodi, Snapcast, and
Home Assistant's.

### Which room is "here"?

The room the home says this device stands in (set on the home's own page in the control panel – ovos-PHAL-plugin-home's `ovos.home.site`).
Without one, the first page asks *"Which room am I in?"* with the rooms to tap – and the answer is kept. You can
also choose it on the control panel's page, which then decides it on this device.

### Right now

Simple rules, each turned on or off – and tuned – on the control panel's page:

- **Always here** – things you put on Right now for good (on the control panel's page).
- **Habits** – what you usually press from *this* device at this hour, once it has happened on a few
  different days (3 unless you change it). Counted only on the device, never sent anywhere, and forgotten
  with one button.
- **On for a long time** – a light or a plug that has been on for hours (3 unless you change it).
- **Open** – doors and windows that stand open.
- **Just happened** – a door opened, water, smoke, a battery low, a thing that stopped answering, or someone
  coming home or leaving, for a while after (30 minutes unless you change it).
- **Who is home** – once the house knows two or more people: from the house's network scanner
  ([ovos-PHAL-plugin-network-scanner](https://github.com/emkay-voice/ovos-PHAL-plugin-network-scanner)) and the
  home's people (Home Assistant's persons, a hub's presence). Home or away – never where.
- **Plants** that need water.
- **Meters** – a half ring for a reading. By default, as far as the home has them: the weather outside, a car's
  charge (with "charging · 214 km" under it), the price of a kWh, what the house uses now and the house's own
  temperatures – four at most. Choose which on the control panel's page.

No model and nothing in the cloud: rules you can read, on the device.

### As a screensaver

Off unless you turn it on. Then, after a few quiet minutes, the buttons come instead of another screensaver
(such as [Hygge](https://github.com/emkay-voice/ovos-skill-hygge)), and step aside the moment the wake word is
heard or something is said – as the [photo frame](https://github.com/emkay-voice/ovos-skill-photo-frame) does.
A skill that keeps the screen (an exercise on the coach's screen, karaoke's words) holds it back.

## Settings

On the **Home buttons** page in the control panel (under Home):

- what Right now shows, the things that are always on it, and its meters;
- the pages you don't use, turned off;
- the things in the home, to turn on and off from any browser – so every OpenVoiceOS has the buttons, screen
  or no screen;
- the room this screen stands in;
- whether it comes as a screensaver, and after how many quiet minutes.

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-home-panel.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `now_long_on` | `true` | *Right now* shows things that have been on for a long time |
| `long_on_hours` | `3` | Hours before it is a long time, 1–24 |
| `now_open` | `true` | *Right now* shows doors and windows that are open |
| `now_habits` | `true` | *Right now* shows what you usually press at this time of day. Counted on the device only |
| `habit_days` | `3` | Days before it is a habit, 1–14 |
| `now_events` | `true` | *Right now* shows what just happened in the house |
| `events_minutes` | `30` | Minutes it stays, 5–180 |
| `now_people` | `true` | *Right now* shows who is home, when the house knows two or more |
| `now_plants` | `true` | *Right now* shows plants that need water |
| `page_now` | `true` | The page *Right now* |
| `page_scenes` | `true` | The page *Scenes* |
| `page_heat` | `true` | The page *Heat* (with two or more thermostats) |
| `page_plants` | `true` | The page *Plants* |
| `page_rooms` | `true` | The pages of the other rooms |
| `page_all` | `true` | The page *The whole house* |
| `room` | `""` | The room this screen stands in. `""` is the room the home says |
| `fullscreen` | `true` | Fill the screen; a touch shows the face small for a moment |
| `screensaver` | `false` | Come by itself when it has been quiet for a while |
| `idle_minutes` | `5` | Quiet minutes before it comes, 1–60 |

For example, the kitchen's buttons as a screensaver:

```json
{
  "room": "Kitchen",
  "screensaver": true
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work at once.

The skill keeps `pinned` and `gauges` here too; leave them be.

## On every OpenVoiceOS

The skill only talks to **[ovos-PHAL-plugin-home](https://github.com/emkay-voice/ovos-PHAL-plugin-home)**
over the bus (its [SPEC.md](https://github.com/emkay-voice/ovos-PHAL-plugin-home/blob/main/SPEC.md)), so it shows
every brand behind it – IKEA DIRIGERA, Philips Hue, Shelly, Home Assistant and the rest – and works the same
on the house and on a device that borrows the house's home
([ovos-PHAL-plugin-peers](https://github.com/emkay-voice/ovos-PHAL-plugin-peers)). A device that may only look at
the home sees the buttons and is told so when it taps one.

The pages are `home_0` … `home_3`, one per page, so the screen swipes between them as between any skill's pages:

| Screen | Draws |
|---|---|
| [ovos-gui-web](https://github.com/emkay-voice/ovos-gui-web) (Emkay) | [gui/web/home_&lt;n&gt;.json](https://github.com/emkay-voice/ovos-skill-home-panel/blob/main/gui/web/home_0.json) – pages as data (`ovos-page/1`). Swiping between them needs ovos-gui-web 0.2.0a65 or later, the tabs in one line 0.2.0a84. |
| ovos-shell (Qt) | [gui/qt5/HomePage.qml](https://github.com/emkay-voice/ovos-skill-home-panel/blob/main/gui/qt5/HomePage.qml), through `home_<n>.qml` |
| No screen | The control panel's page |

`python tools/make_pages.py` makes the `home_<n>` files; [panel.py](https://github.com/emkay-voice/ovos-skill-home-panel/blob/main/panel.py)
builds what is on them, and the skill around it is [\_\_init\_\_.py](https://github.com/emkay-voice/ovos-skill-home-panel/blob/main/__init__.py).
The bus messages are in [docs/bus.yaml](https://github.com/emkay-voice/ovos-skill-home-panel/blob/main/docs/bus.yaml).

## Languages

Catalan, Danish, Dutch, English, French, Galician, German, Italian, Norwegian, Portuguese (Portugal and
Brazil), Spanish, Swedish and Basque – Emkay's languages. Danish and English are written by hand; the rest
are machine translated and welcome corrections, here or through
[OVOS Localize](https://openvoiceos.github.io/ovos-localize/).

## Category

**IoT**

## Tags

#home #smarthome #buttons #screen #screensaver #emkay

## Questions and ideas

Ask, share an idea or show what you made in [Smart home](https://github.com/orgs/emkay-voice/discussions/categories/smart-home) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-home-panel/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.

The things' icons are [Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers (Apache-2.0) – the icons Home Assistant uses. Only the few the pages need are kept, in [mdi.py](https://github.com/emkay-voice/ovos-skill-home-panel/blob/main/mdi.py), made by `tools/make_mdi.py`.
