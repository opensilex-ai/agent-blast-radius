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
        assert media == sorted(media, key=lambda m: ("reduced-motion" not in m, "max-width" not in m, "dark" not in m)), media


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


def test_before_and_after_is_one_setup_and_the_readme_numbers_are_real():
    before, demo = ROOT / "examples" / "acme-api" / "before", ROOT / "src" / "agent_blast_radius" / "demo" / "home"
    files = lambda d: {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob("*") if p.is_file()}  # noqa: E731
    assert files(before) == files(demo)  # the setup in the main picture is the one that gets fixed
    d = load().data()
    a, b = d["before"].summary(), d["after"].summary()
    assert (a["agents"], a["mcp_servers"]) == (b["agents"], b["mcp_servers"])
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"**{a['score']} to {b['score']}, and from {a['findings']['high']} high-risk findings to {b['findings']['high']}.**" in readme
    assert f"**{a['score']} / 100, high**: {a['capabilities_without_approval']} of 12 kinds of access need no approval" in readme


def test_docs_never_point_at_the_other_package_on_pypi():
    for name in ("README.md", "skills/agent-blast-radius/SKILL.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not re.search(r"(uvx|pipx run|pip install) agent-blast-radius", text), name
        assert "silex-blast-radius" in text, name
        assert "no PyPI release yet" not in text, name
        assert "--from git+https://github.com/opensilex-ai/agent-blast-radius" not in text, name
        assert "pipx run --spec git+" not in text, name


def test_readme_keeps_the_pypi_name_warning():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "The package named `agent-blast-radius` on PyPI is a different project" in readme
    assert "uvx silex-blast-radius" in readme
    assert "no tagged release yet" not in readme


def test_small_text_is_readable_in_both_themes():
    def lum(h):
        v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v)
        return .2126 * r + .7152 * g + .0722 * b

    def contrast(a, b):
        hi, lo = sorted((lum(a), lum(b)), reverse=True)
        return (hi + .05) / (lo + .05)

    art = load()
    for name, c in art.THEMES.items():
        pairs = [(t, "bg") for t in ("ink", "label", "body", "mute", "never", "risk", "score", "warn", "good")]
        pairs += [("mute", "soft"), ("ink", "soft"), ("mute", "risk_fill"), ("risk", "risk_fill"), ("mute", "outer"), ("bg", "risk")]
        for a, b in pairs:
            assert contrast(c[a], c[b]) >= 4.5, (name, a, b, round(contrast(c[a], c[b]), 2))
        gel = art.Gel(art.Art(10, 10, name, ""))
        for kind in (*art.PEARL, "green"):  # words on labels, buttons and badges
            assert min(contrast(gel.ink(kind), s) for _at, s in gel.stops(kind)) >= 4.5, (name, kind)


def test_each_answer_has_its_own_colour_and_red_means_high_risk():
    art = load()
    assert len({art.PEARL[k] for k in ("free", "some", "asks", "high")}) == 4
    assert art.BAR["high"] != art.BAR["brand"]


def test_before_and_after_words_match_the_scan():
    art = load()
    d = art.data()
    words = {k: (art.answer(d["before"], k)[1], art.answer(d["after"], k)[1]) for k in ("payments", "network", "messaging", "code_host")}
    assert words.pop("code_host") == ("Never asks", "Asks, except git push")
    assert set(words.values()) == {("Never asks", "Asks first")}
    fy, fh = art.factors(d["before"]), art.factors(d["after"])
    assert sum(fy[k] != fh[k] for k in fy) == 4  # nothing else moved


def test_the_map_shows_every_grant_and_its_alt_text_is_true():
    art = load()
    r = art.data()["demo"]
    lines, fac = art.links(r), art.factors(r)
    assert set(lines) == {(e.agent, e.via, e.capability) for e in r.edges}
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    alt = re.search(r'reach\.svg" width="880" alt="([^"]+)"', readme).group(1)
    never = alt[alt.index("Eight never ask"):alt.index("Shell sometimes")].lower()
    free = [art.LABEL[k].lower() for k, f in fac.items() if f >= 1]
    assert len(free) == 8 and all(k in never for k in free)
    assert [k for k, f in fac.items() if f == .5] == ["shell"]
    assert [k for k, f in fac.items() if 0 < f < .5] == ["data_store", "browser"]
