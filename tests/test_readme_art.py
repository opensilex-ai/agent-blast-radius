"""The README pictures must match what the tool finds today.

If this fails, run: python docs/art/readme_art.py
"""

import importlib.util
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load():
    spec = importlib.util.spec_from_file_location("readme_art", ROOT / "docs" / "art" / "readme_art.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pictures_are_current():
    for name, svg in load().build().items():
        assert (ROOT / "docs" / "art" / name).read_text(encoding="utf-8") == svg, f"docs/art/{name} is stale"


def test_filled_share_of_the_wheel_is_the_score():
    art = load()
    for result in art.data().values():
        wheel = art.Wheel(art.Art(10, 10, "light", ""), 0, 0, 100)
        filled = sum((b - a) / 2 * (wheel.radius(f) ** 2 - wheel.r0**2) for (a, b), f in zip(wheel.span.values(), art.factors(result).values()) if f)
        whole = art.math.pi * (wheel.R**2 - wheel.r0**2)
        assert round(100 * filled / whole) == result.score()


def test_readme_pictures_exist_and_phones_come_first():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for path in re.findall(r'(?:src|srcset)="([^"]+)"', readme):
        assert (ROOT / path).is_file(), path
    for block in re.findall(r"<picture>.*?</picture>", readme, re.S):
        media = re.findall(r'media="([^"]+)"', block)
        assert media == sorted(media, key=lambda m: ("max-width" not in m, "dark" not in m)), media


def test_pictures_need_nothing_from_outside():
    for path in (ROOT / "docs" / "art").glob("*.svg"):
        svg = path.read_text(encoding="utf-8")
        ET.fromstring(svg)  # one repeated attribute and browsers show nothing
        assert "<script" not in svg and "@import" not in svg and "@font-face" not in svg
        assert set(re.findall(r'https?://[^"\s)]+', svg)) <= {"http://www.w3.org/2000/svg"}, path.name


def test_desktop_words_come_from_the_app():
    words = load().strings()
    app = (ROOT / "desktop" / "ui" / "i18n.js").read_text(encoding="utf-8")
    for key in ("attention", "scoreLine", "firstScan", "fullReport", "rescan", "local", "ABR001", "ABR002", "ABR003", "ABR004"):
        assert words[key] and f'"{words[key]}"' in app, key
