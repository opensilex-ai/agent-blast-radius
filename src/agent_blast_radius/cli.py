from __future__ import annotations

import argparse
import json
import os
import sys
from importlib import resources
from pathlib import Path

from . import __version__, render, report
from .scan import MANAGED_CLAUDE, scan

ORDER = {"low": 0, "medium": 1, "high": 2}
FORMATS = {
    "json": render.to_json, "svg": render.svg, "html": render.html_report, "mermaid": render.mermaid,
    "badge": render.badge, "sarif": report.sarif, "markdown": report.markdown,
}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:  # never crash on a console that can't print the arrows
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    if argv[:1] == ["diff"]:
        return diff_main(argv[1:])
    if argv[:1] == ["plugin"]:
        return plugin_main(argv[1:])

    p = argparse.ArgumentParser(
        prog="silex-blast-radius",
        description="See what your AI coding agents can reach. Reads local config files only; runs nothing, sends nothing. "
                    "Also: `silex-blast-radius diff OLD.json NEW.json` and `silex-blast-radius plugin PATH`.",
    )
    p.add_argument("project", nargs="?", default=".", help="project directory to scan (default: current directory)")
    p.add_argument("--home", default=None, help="home directory to read agent configs from (default: ~)")
    p.add_argument("--demo", action="store_true", help="scan the bundled example setup instead of your machine")
    p.add_argument("--format", choices=["text", *FORMATS], default="text", help="what to print to stdout")
    p.add_argument("--out", default=".", help="directory for blast-radius.svg and blast-radius.html (default: .)")
    p.add_argument("--no-files", action="store_true", help="don't write the SVG and HTML files")
    p.add_argument("--share", action="store_true", help="hide paths, hosts, names and rule arguments so the output is safe to post")
    p.add_argument("--badge", action="store_true", help="also write blast-radius-badge.svg for your README")
    p.add_argument("--json", dest="json_out", metavar="FILE", help="also write the JSON report to FILE")
    p.add_argument("--sarif", dest="sarif_out", metavar="FILE", help="also write SARIF 2.1.0 to FILE (GitHub code scanning)")
    p.add_argument("--markdown", dest="md_out", metavar="FILE", help="also write a Markdown summary to FILE (PR comments)")
    p.add_argument("--baseline", metavar="FILE", help="a JSON report from an earlier run: findings already in it are hidden and don't fail the build")
    p.add_argument("--fail-on", choices=["low", "medium", "high"], help="exit 1 if any new finding is at or above this severity (for CI)")
    p.add_argument("--max-score", type=int, metavar="N", help="exit 1 if the blast radius score is above N (for CI)")
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = p.parse_args(argv)

    if a.demo:
        with resources.as_file(resources.files("agent_blast_radius") / "demo") as demo:
            result = scan(demo / "home", demo / "home" / "work" / "acme-api")
            result.root = "demo"
            return _emit(result, a, demo=True)
    home = Path(a.home).expanduser() if a.home else Path.home()
    # Org-managed Claude Code settings apply to the real machine only, not to a --home you point at.
    managed = [] if a.home else MANAGED_CLAUDE
    return _emit(scan(home, Path(a.project).resolve(), managed), a)


def _emit(result, a, demo: bool = False) -> int:
    if a.baseline:
        from .analyze import fingerprint_dict

        base = _load_report(a.baseline, "--baseline")
        if base is None:
            return 2
        known = {fingerprint_dict(f) for f in base.get("findings", [])}
        for f in result.findings:
            f.suppressed = f.fingerprint in known
    if a.share:  # after --baseline, which matches on the real names
        from .share import anonymize

        result = anonymize(result)
    if a.format == "text":
        color = not a.no_color and sys.stdout.isatty() and "NO_COLOR" not in os.environ
        print(render.terminal(result, color=color))
    else:
        print(FORMATS[a.format](result))
    for path, fn in ((a.json_out, render.to_json), (a.sarif_out, report.sarif), (a.md_out, report.markdown)):
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(fn(result), encoding="utf-8")
    if not a.no_files and a.format == "text" and result.agents:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "blast-radius.svg").write_text(render.svg(result), encoding="utf-8")
        (out / "blast-radius.html").write_text(render.html_report(result), encoding="utf-8")
        if a.badge:
            (out / "blast-radius-badge.svg").write_text(render.badge(result), encoding="utf-8")
        print(f"Wrote {out / 'blast-radius.svg'} and {out / 'blast-radius.html'}" + (" (demo data)" if demo else ""))
        if not a.share:
            print("Posting it? Add --share to hide paths, hosts and names.")
    code = 0
    active = [f for f in result.findings if not f.suppressed]
    if a.fail_on and any(ORDER[f.severity] >= ORDER[a.fail_on] for f in active):
        code = 1
    if a.max_score is not None and result.score() > a.max_score:
        print(f"Blast radius score {result.score()} is above --max-score {a.max_score}", file=sys.stderr)
        code = 1
    return code


def _load_report(path: str, what: str) -> dict | None:
    """Read a JSON report, or explain on stderr why it can't be used."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"agent-blast-radius: {what} file not found: {path}", file=sys.stderr)
        return None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"agent-blast-radius: {what} is not a JSON report ({e.__class__.__name__}): {path}", file=sys.stderr)
        return None
    if not isinstance(d, dict) or "findings" not in d:
        print(f"agent-blast-radius: {what} is not a report from --format json or --json FILE: {path}", file=sys.stderr)
        return None
    return d


def diff_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="silex-blast-radius diff",
                                description="Compare two JSON reports (from --format json or --json FILE): what reach was added or removed.")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--format", choices=["text", "markdown", "json"], default="text")
    p.add_argument("--fail-on", choices=["low", "medium", "high"], help="exit 1 if a new finding is at or above this severity")
    a = p.parse_args(argv)
    old, new = _load_report(a.old, "OLD"), _load_report(a.new, "NEW")
    if old is None or new is None:
        return 2
    d = report.diff(old, new)
    if a.format == "json":
        print(json.dumps(d, indent=2))
    else:
        print(report.diff_text(d, md=a.format == "markdown"))
    if a.fail_on and any(ORDER[f["severity"]] >= ORDER[a.fail_on] for f in d["findings_new"]):
        return 1
    return 0


def plugin_main(argv: list[str]) -> int:
    from . import plugins

    p = argparse.ArgumentParser(
        prog="silex-blast-radius plugin",
        description="Check a Claude Code plugin before you install it: what it runs on its own, what it gives Claude, "
                    "and anything risky. Reads files only; runs and fetches nothing. For a plugin on GitHub, clone it first.",
    )
    p.add_argument("path", nargs="?", help="a plugin folder, or a marketplace folder (with .claude-plugin/marketplace.json)")
    p.add_argument("--installed", action="store_true", help="check every plugin Claude Code has installed or synced")
    p.add_argument("--home", default=None, help="home directory for --installed (default: ~)")
    p.add_argument("--format", choices=["text", "json", "markdown"], default="text")
    p.add_argument("--fail-on", choices=["low", "medium", "high"], help="exit 1 if any finding is at or above this severity")
    a = p.parse_args(argv)
    if bool(a.path) == a.installed:
        p.error("give a plugin folder, or --installed")
    if a.installed:
        reports = plugins.installed(Path(a.home).expanduser() if a.home else Path.home())
    else:
        path = Path(a.path).expanduser()
        if not path.is_dir():
            print(f"agent-blast-radius: not a folder: {a.path}", file=sys.stderr)
            return 2
        reports = plugins.check_path(path)
    out = {"json": plugins.to_json, "markdown": plugins.markdown}.get(a.format, plugins.text)(reports)
    print(out, end="" if out.endswith("\n") else "\n")
    if a.fail_on and any(ORDER[f.severity] >= ORDER[a.fail_on] for r in reports for f in r.findings):
        return 1
    return 0
