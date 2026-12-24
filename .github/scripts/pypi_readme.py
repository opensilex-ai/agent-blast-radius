"""Rewrite README.md's relative links and images to absolute GitHub URLs for PyPI.

PyPI does not resolve relative paths, so docs/*.png and ../../issues links break there.
GitHub keeps the relative README; only the copy built into the release is rewritten.

Usage: python .github/scripts/pypi_readme.py README.md OWNER/REPO REF
"""
import re
import sys


def absolute(target: str, repo: str, ref: str, image: bool) -> str:
    if re.match(r"^([a-z][a-z0-9+.-]*:|#|/)", target, re.I):
        return target
    if target.startswith("../../"):
        return f"https://github.com/{repo}/{target[6:]}"
    if image:
        return f"https://raw.githubusercontent.com/{repo}/{ref}/{target}"
    return f"https://github.com/{repo}/blob/{ref}/{target}"


def rewrite(text: str, repo: str, ref: str) -> str:
    text = re.sub(r'(<img\b[^>]*?\bsrc=")([^"]+)(")',
                  lambda m: m[1] + absolute(m[2], repo, ref, True) + m[3], text)
    text = re.sub(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)",
                  lambda m: f"{m[1]}[{m[2]}]({absolute(m[3], repo, ref, m[1] == '!')})", text)
    # A link that wraps an image badge: [![alt](img)](target)
    return re.sub(r"(\)\]\()([^)\s]+)(\))",
                  lambda m: m[1] + absolute(m[2], repo, ref, False) + m[3], text)


if __name__ == "__main__":
    path, repo, ref = sys.argv[1:4]
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8") as f:
        f.write(rewrite(text, repo, ref))
