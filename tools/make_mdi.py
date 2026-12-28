"""Writes mdi.py: the Material Design Icons the pages use – the icons Home Assistant shows.

    npm pack @mdi/svg && tar xzf mdi-svg-*.tgz
    python tools/make_mdi.py package/svg

Only the icons in WANTED are kept, as their path data (each is one path on a 24 x 24 grid).
Material Design Icons are Apache-2.0, by Pictogrammers (pictogrammers.com).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: the icons panel.py uses (panel.MDI_KIND)
WANTED = ["lightbulb", "lightbulb-outline", "power-plug", "power-plug-off", "toggle-switch-variant",
          "toggle-switch-variant-off", "blinds-open", "blinds", "thermostat", "fan", "fan-off", "air-purifier",
          "robot-vacuum", "eye", "gesture-tap-button", "devices", "palette",
          "speaker", "television", "play", "pause", "stop", "volume-minus", "volume-plus"]


def main(svg_dir: str):
    lines = ['"""Material Design Icons (pictogrammers.com, Apache-2.0) – the icons Home Assistant shows.',
             "",
             'Made by tools/make_mdi.py from @mdi/svg; each is the path of a 24 x 24 icon."""',
             "", "PATHS = {"]
    for name in WANTED:
        svg = (Path(svg_dir) / f"{name}.svg").read_text(encoding="utf-8")
        paths = re.findall(r'<path d="([^"]+)"', svg)
        assert len(paths) == 1, name
        lines.append(f'    "{name}": "{paths[0]}",')
    lines.append("}")
    (ROOT / "mdi.py").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(WANTED)} icons")


if __name__ == "__main__":
    main(sys.argv[1])
