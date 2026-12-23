"""The animated README pictures must match what the tool finds today.

If this fails, run: python docs/art/make_animated.py
"""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_animated_pictures_are_current():
    spec = importlib.util.spec_from_file_location("make_animated", ROOT / "docs" / "art" / "make_animated.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    for job in mk.jobs():
        committed = (ROOT / "docs" / "art" / job[0]).read_text(encoding="utf-8")
        assert mk.render_job(job) == committed, f"docs/art/{job[0]} is stale"
