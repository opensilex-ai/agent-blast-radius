"""The animated README pictures must match what the tool finds today.

If this fails, run: python docs/art/make_animated.py
"""

import html
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _maker():
    spec = importlib.util.spec_from_file_location("make_animated", ROOT / "docs" / "art" / "make_animated.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_animated_pictures_are_current():
    mk = _maker()
    demo = ROOT / "src" / "agent_blast_radius" / "demo"
    cases = {
        "blast-radius-demo.svg": (demo / "home", demo / "home" / "work" / "acme-api"),
        "example-yolo.svg": (ROOT / "examples" / "yolo",) * 2,
        "example-claude-code-hardened.svg": (ROOT / "examples" / "claude-code-hardened",) * 2,
    }
    for name, (home, project) in cases.items():
        committed = (ROOT / "docs" / "art" / name).read_text(encoding="utf-8")
        note = committed.split("<title>", 1)[1].split("</title>", 1)[0]
        assert mk.build(mk.scan(home, project), html.unescape(note)) == committed, f"{name} is stale"
