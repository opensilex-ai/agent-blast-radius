"""--share: make output safe to post. Keeps the shape, drops names you might not want public."""

from __future__ import annotations

import copy
import re

from .model import Scan, Source

_ABS = re.compile(r"(?<![\w~.])(/[^\s,)\"']+|[A-Za-z]:\\\\[^\s,)\"']+)")
_HOMEPATH = re.compile(r"~/(?!\.)[^\s,)\"']+")  # ~/work/client-x, but keep ~/.claude.json
_PROJ = re.compile(r'projects\["[^"]*"\]')


def _clean(text: str, names: dict[str, str]) -> str:
    text = _PROJ.sub('projects["<project>"]', text)
    text = _ABS.sub("<path>", text)
    text = _HOMEPATH.sub("~/<path>", text)
    for old, new in names.items():
        text = re.sub(rf"(?<![\w-]){re.escape(old)}(?![\w-])", new, text)
    return text


def anonymize(scan: Scan) -> Scan:
    s = copy.deepcopy(scan)
    names: dict[str, str] = {}
    n = 0
    for srv in s.servers:
        if not srv.identified_as and srv.name not in names:
            n += 1
            names[srv.name] = f"server-{n}"

    def src(x: Source) -> Source:
        return Source(_clean(x.file, names), _clean(x.key, names))

    s.root = "<project>"
    for srv in s.servers:
        srv.name = names.get(srv.name, srv.name)
        srv.target = srv.identified_as or "<custom>"
        srv.source = src(srv.source)
    for e in s.edges:
        e.via = names.get(e.via, e.via)
        e.detail = _clean(e.detail, names)
        e.source = src(e.source)
    for f in s.findings:
        f.title = _clean(f.title, names)
        f.why = _clean(f.why, names)
        f.evidence = [src(x) for x in f.evidence]
    s.files_read = [_clean(x, names) for x in s.files_read]
    s.warnings = [_clean(x, names) for x in s.warnings]
    return s
