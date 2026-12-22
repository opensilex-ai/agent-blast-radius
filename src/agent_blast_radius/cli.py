from __future__ import annotations

import argparse
import os
import sys
from importlib import resources
from pathlib import Path

from . import __version__, render
from .scan import scan

ORDER = {"low": 0, "medium": 1, "high": 2}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="agent-blast-radius",
        description="See what your AI coding agents can reach. Reads local config files only; runs nothing, sends nothing.",
    )
    p.add_argument("project", nargs="?", default=".", help="project directory to scan (default: current directory)")
    p.add_argument("--home", default=None, help="home directory to read agent configs from (default: ~)")
    p.add_argument("--demo", action="store_true", help="scan the bundled example setup instead of your machine")
    p.add_argument("--format", choices=["text", "json", "svg", "html", "mermaid", "badge"], default="text", help="what to print to stdout")
    p.add_argument("--out", default=".", help="directory for blast-radius.svg and blast-radius.html (default: .)")
    p.add_argument("--no-files", action="store_true", help="don't write the SVG and HTML files")
    p.add_argument("--share", action="store_true", help="hide project paths and custom server names so the output is safe to post")
    p.add_argument("--badge", action="store_true", help="also write blast-radius-badge.svg for your README")
    p.add_argument("--fail-on", choices=["low", "medium", "high"], help="exit 1 if any finding is at or above this severity (for CI)")
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = p.parse_args(argv)
    try:  # never crash on a console that can't print the arrows
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

    if a.demo:
        with resources.as_file(resources.files("agent_blast_radius") / "demo") as demo:
            result = scan(demo / "home", demo / "home" / "work" / "acme-api")
            result.root = "demo"
            return _emit(result, a, demo=True)
    home = Path(a.home).expanduser() if a.home else Path.home()
    return _emit(scan(home, Path(a.project).resolve()), a)


def _emit(result, a, demo: bool = False) -> int:
    if a.share:
        from .share import anonymize

        result = anonymize(result)
    if a.format == "text":
        color = not a.no_color and sys.stdout.isatty() and "NO_COLOR" not in os.environ
        print(render.terminal(result, color=color))
    else:
        print({"json": render.to_json, "svg": render.svg, "html": render.html_report, "mermaid": render.mermaid, "badge": render.badge}[a.format](result))
    if not a.no_files and a.format == "text" and result.agents:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "blast-radius.svg").write_text(render.svg(result), encoding="utf-8")
        (out / "blast-radius.html").write_text(render.html_report(result), encoding="utf-8")
        if a.badge:
            (out / "blast-radius-badge.svg").write_text(render.badge(result), encoding="utf-8")
        print(f"Wrote {out / 'blast-radius.svg'} and {out / 'blast-radius.html'}" + (" (demo data)" if demo else ""))
        if not a.share:
            print("Posting it? Add --share to hide project paths and custom server names.")
    if a.fail_on and any(ORDER[f.severity] >= ORDER[a.fail_on] for f in result.findings):
        return 1
    return 0
