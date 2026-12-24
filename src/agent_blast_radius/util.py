from __future__ import annotations

import json
import re
from pathlib import Path


def load_jsonc(path: Path):
    """Parse JSON that may contain // and /* */ comments and trailing commas."""
    text = path.read_text(encoding="utf-8", errors="replace")
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    cleaned = re.sub(r",(\s*[}\]])", r"\1", "".join(out))
    return json.loads(cleaned) if cleaned.strip() else {}


_TOKENISH = [
    re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,})"),
    re.compile(r"\b(github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(r"\b(xox[abposr]-[A-Za-z0-9-]{10,})"),
    re.compile(r"\b(sk_(live|test)_[A-Za-z0-9]{10,})"),
    re.compile(r"\b(sk-[A-Za-z0-9_-]{20,})"),
    re.compile(r"\b(AKIA[0-9A-Z]{16})"),
    re.compile(r"\b(sk-ant-[A-Za-z0-9_-]{20,})"),
    re.compile(r"\b(AIza[0-9A-Za-z_-]{30,})"),
    re.compile(r"\b(glpat-[A-Za-z0-9_-]{20,})"),
    re.compile(r"\b(npm_[A-Za-z0-9]{30,})"),
    re.compile(r"\b(hf_[A-Za-z0-9]{30,})"),
    re.compile(r"(?<=://)([^/:@\s]+:[^/@\s]{3,})(?=@)"),  # user:password@ in a connection string
    re.compile(r"(?i)((?:token|key|secret|password|passwd)=)[^&\s]+"),
]


def looks_secret(value: str) -> bool:
    return any(p.search(value) for p in _TOKENISH[:-1]) or bool(_TOKENISH[-1].search(value))


def redact(text: str) -> str:
    """Remove credential-looking substrings and URL userinfo/query strings."""
    text = re.sub(r"(\w+://)[^/@\s]+@", r"\1<redacted>@", text)
    text = re.sub(r"(https?://[^\s?]+)\?\S*", r"\1?<redacted>", text)
    for p in _TOKENISH[:-1]:
        text = p.sub("<redacted>", text)
    text = _TOKENISH[-1].sub(lambda m: m.group(1) + "<redacted>", text)
    text = _FLAG.sub(lambda m: m.group(1) + "<redacted>", text)
    text = _HEADER.sub(lambda m: m.group(1) + "<redacted>", text)
    text = _USERPASS.sub(lambda m: m.group(1) + "<redacted>", text)
    return text


# "Authorization: Bearer abc", "X-Api-Key: abc" and "curl -u name:password", but not "Bearer $TOKEN".
_HEADER = re.compile(r"(?i)((?:\b(?:bearer|basic)\s+|\b(?:authorization|[\w-]*(?:api-?key|token|secret))\s*:\s*(?!bearer|basic)))(?![$<*{])[^\s\"')]{6,}")
_USERPASS = re.compile(r"((?:^|\s)(?:-u|--user)[\s=]+)(?![$<])[^\s:\"')]+:[^\s\"')]+")
_FLAG = re.compile(r"(?i)(--?(?:token|api[-_]?key|access[-_]?key|secret|password|passwd|auth|bearer)[\s=])(?!<redacted>)\S+")


_REF = re.compile(r"\$\{?[A-Za-z_][A-Za-z0-9_:.-]*\}?|\$\{env:[^}]+\}|\{env:[^}]+\}|<[^>]*>")


def is_env_reference(value: str) -> bool:
    """True if the value points at a variable (e.g. "Bearer ${TOKEN}") instead of holding the secret."""
    rest = _REF.sub("", value)
    rest = re.sub(r"(?i)^\s*(bearer|token|basic)\s*", "", rest).strip()
    return len(rest) < 8 and not looks_secret(value)


def pretty(path: Path, home: Path) -> str:
    try:
        return "~/" + path.resolve().relative_to(home.resolve()).as_posix()
    except ValueError:
        return path.as_posix()
