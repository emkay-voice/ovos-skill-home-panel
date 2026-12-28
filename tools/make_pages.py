"""Writes the screen's pages: one file per page, so the screen swipes between them.

    python tools/make_pages.py

The skill shows its pages as home_0 … home_3 (panel.MAX_PAGES), each reading its
own part of the skill's data, p0 … p3. Every page looks the same, so the files
are made here from one description:

* gui/web/home_<n>.json – ovos-gui-web (ovos-page/1, its docs/PAGES.md);
* gui/qt5/home_<n>.qml  – ovos-shell, each just HomePage.qml with its own part.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_PAGES = 4          # panel.MAX_PAGES – tests/test_panel.py checks they agree


def web_page(p: str) -> dict:
    """Page `p` ("p3") as ovos-page/1."""
    return {
        "format": "ovos-page/1",
        "align": "top",
        "children": [
            # the few pages' names, in one line; tapped to go there (the screen's own swipe does the same)
            {"type": "list", "style": "tabs", "each": f"{{{{{p}.tabs}}}}",
             "item": {"title": "{{.name}}", "on": "{{.current}}", "event": "go", "data": {"index": "{{.index}}"}}},
            {"type": "heading", "text": f"{{{{{p}.title}}}}"},
            {"type": "text", "text": f"{{{{{p}.note}}}}", "muted": True, "if": f"{{{{{p}.note}}}}"},
            # who is home ("Right now", with two or more people): lit when home
            {"type": "list", "style": "tiles", "each": f"{{{{{p}.people}}}}", "if": f"{{{{{p}.people}}}}",
             "item": {"title": "{{.name}}", "subtitle": "{{.text}}", "on": "{{.home}}"}},
            # what plays on the speakers and screens: pause, stop, the volume
            {"type": "list", "style": "grid", "each": f"{{{{{p}.players}}}}", "if": f"{{{{{p}.players}}}}",
             "item": {"image": "{{.image}}", "label": "{{.name}}", "subtitle": "{{.state}}", "on": "{{.on}}",
                      "event": "play", "data": {"id": "{{.id}}", "do": "{{.do}}"}}},
            # meters: a temperature, a car's charge
            {"type": "list", "style": "gauges", "each": f"{{{{{p}.gauges}}}}", "if": f"{{{{{p}.gauges}}}}",
             "item": {"value": "{{.value}}", "min": "{{.min}}", "max": "{{.max}}", "title": "{{.text}}",
                      "label": "{{.name}}", "subtitle": "{{.sub}}"}},
            # what is tapped: Home Assistant's icon for it, its name and its state; lit when on
            {"type": "list", "style": "grid", "each": f"{{{{{p}.tiles}}}}", "if": f"{{{{{p}.tiles}}}}",
             "item": {"image": "{{.image}}", "label": "{{.name}}", "subtitle": "{{.state}}", "on": "{{.on}}",
                      "event": "tap", "data": {"id": "{{.id}}"}}},
            # − and + for the heat
            {"type": "list", "style": "tiles", "each": f"{{{{{p}.heat}}}}", "if": f"{{{{{p}.heat}}}}",
             "item": {"label": "{{.name}}", "title": "{{.symbol}}", "subtitle": "{{.target}}",
                      "event": "heat", "data": {"id": "{{.id}}", "step": "{{.step}}"}}},
            # what is only read
            {"type": "list", "style": "tiles", "each": f"{{{{{p}.readings}}}}", "if": f"{{{{{p}.readings}}}}",
             "item": {"title": "{{.value}}", "subtitle": "{{.name}}"}},
            # "More": every room and page, tapped to open it in the first place
            {"type": "list", "style": "tiles", "each": f"{{{{{p}.places}}}}", "if": f"{{{{{p}.places}}}}",
             "item": {"title": "{{.name}}", "subtitle": "{{.sub}}", "on": "{{.on}}", "event": "view",
                      "data": {"page": "{{.id}}"}}},
            # "which room am I in?"
            {"type": "list", "style": "grid", "each": f"{{{{{p}.rooms}}}}", "if": f"{{{{{p}.rooms}}}}",
             "item": {"title": "{{.name}}", "event": "here", "data": {"room": "{{.id}}"}}},
            {"type": "buttons", "if": f"{{{{{p}.all_off}}}}",
             "children": [{"type": "button", "label": f"{{{{{p}.all_off}}}}", "event": "all_off"}]},
        ],
    }


QML = '''// home_{n}: page {n} of the house's buttons (made by tools/make_pages.py)
HomePage {{
    part: "p{n}"
}}
'''


def main():
    web, qt = ROOT / "gui" / "web", ROOT / "gui" / "qt5"
    web.mkdir(parents=True, exist_ok=True)
    qt.mkdir(parents=True, exist_ok=True)
    for n in range(MAX_PAGES):
        (web / f"home_{n}.json").write_text(json.dumps(web_page(f"p{n}"), ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
        (qt / f"home_{n}.qml").write_text(QML.format(n=n), encoding="utf-8")
    print(f"{MAX_PAGES} pages")


if __name__ == "__main__":
    main()
