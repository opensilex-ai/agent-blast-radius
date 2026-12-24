"""Known MCP servers and what they reach.

Matching is on the package name, binary name, docker image or URL host found in a
server's config. Each entry lists capabilities. Add entries by PR: one line each,
with a link to the server's docs in the comment.
"""

from __future__ import annotations

import re

# (catalog id, match patterns, capabilities, note)
# Patterns are matched case-insensitively against the command line or URL.
CATALOG: list[tuple[str, list[str], list[str], str]] = [
    # Reference servers (github.com/modelcontextprotocol/servers)
    ("filesystem", [r"server-filesystem\b"], ["fs_read", "fs_write"], "read/write within the listed directories"),
    ("github", [r"server-github\b", r"github-mcp-server", r"api\.githubcopilot\.com/mcp", r"ghcr\.io/github/github-mcp-server"],
     ["code_host"], "repos, issues, PRs with the token's scopes"),
    ("gitlab", [r"server-gitlab\b", r"gitlab"], ["code_host"], "projects, MRs, issues"),
    ("git", [r"mcp-server-git\b", r"server-git\b"], ["fs_read", "fs_write"], "local git repositories"),
    ("fetch", [r"mcp-server-fetch\b", r"server-fetch\b"], ["network"], "fetch any URL"),
    ("postgres", [r"server-postgres\b", r"postgres-mcp", r"\bpostgres(ql)?://"], ["data_store"], "SQL against the database"),
    ("sqlite", [r"server-sqlite\b", r"mcp-server-sqlite"], ["data_store", "fs_write"], "SQLite file"),
    ("mysql", [r"mysql"], ["data_store"], "SQL against the database"),
    ("mongodb", [r"mongodb"], ["data_store"], "MongoDB"),
    ("redis", [r"server-redis\b", r"redis-mcp"], ["data_store"], "Redis"),
    ("bigquery", [r"bigquery"], ["data_store", "cloud"], "BigQuery"),
    ("snowflake", [r"snowflake"], ["data_store"], "Snowflake"),
    ("supabase", [r"supabase"], ["data_store", "cloud"], "Supabase projects and SQL"),
    ("slack", [r"server-slack\b", r"slack-mcp", r"mcp\.slack\.com"], ["messaging"], "read and post in Slack"),
    ("gmail", [r"gmail", r"server-gmail"], ["messaging"], "read and send email"),
    ("outlook", [r"outlook", r"ms-365", r"microsoft-?365"], ["messaging", "docs"], "Microsoft 365 mail and files"),
    ("gdrive", [r"server-gdrive\b", r"google-?drive", r"gdrive"], ["docs"], "Google Drive files"),
    ("notion", [r"notion"], ["docs"], "Notion pages"),
    ("confluence", [r"confluence", r"atlassian"], ["docs", "code_host"], "Confluence / Jira"),
    ("linear", [r"linear"], ["docs"], "Linear issues"),
    ("sentry", [r"sentry"], ["docs"], "Sentry issues and events"),
    ("puppeteer", [r"server-puppeteer\b", r"puppeteer"], ["browser", "network"], "headless browser"),
    ("playwright", [r"playwright"], ["browser", "network"], "browser automation"),
    ("browserbase", [r"browserbase"], ["browser", "network"], "cloud browser"),
    ("brave-search", [r"brave-search"], ["network"], "web search"),
    ("aws", [r"awslabs", r"aws-mcp", r"\baws\b"], ["cloud"], "AWS APIs with the profile's permissions"),
    ("gcp", [r"gcloud", r"google-cloud"], ["cloud"], "Google Cloud"),
    ("azure", [r"azure"], ["cloud"], "Azure"),
    ("kubernetes", [r"kubernetes", r"\bk8s\b", r"kubectl"], ["cloud", "shell"], "cluster operations"),
    ("docker", [r"docker-mcp", r"mcp-server-docker"], ["shell", "cloud"], "containers on the host"),
    ("terraform", [r"terraform"], ["cloud"], "infrastructure as code"),
    ("cloudflare", [r"cloudflare"], ["cloud", "network"], "Cloudflare"),
    ("vercel", [r"vercel"], ["cloud"], "Vercel deployments"),
    ("stripe", [r"stripe"], ["payments"], "Stripe API: charges, refunds, payouts"),
    ("paypal", [r"paypal"], ["payments"], "PayPal"),
    ("plaid", [r"plaid"], ["payments", "data_store"], "bank data"),
    ("shell", [r"desktop-commander", r"mcp-shell", r"shell-server", r"server-shell", r"iterm-mcp", r"terminal"],
     ["shell", "fs_read", "fs_write"], "arbitrary commands on the host"),
    ("memory", [r"server-memory\b"], [], "local knowledge graph file"),
    ("sequential-thinking", [r"sequential-?thinking"], [], "no external reach"),
    ("time", [r"mcp-server-time\b", r"server-time\b"], [], "no external reach"),
    ("context7", [r"context7"], ["network"], "library docs lookup"),
    ("figma", [r"figma"], ["docs"], "Figma files"),
    ("hubspot", [r"hubspot"], ["data_store", "messaging"], "CRM records"),
    ("salesforce", [r"salesforce"], ["data_store"], "CRM records"),
    ("zapier", [r"zapier"], ["messaging", "docs", "data_store", "network"], "any connected Zapier action"),
    ("composio", [r"composio"], ["messaging", "docs", "data_store", "code_host", "network"], "many connected apps"),
]

_COMPILED = [(cid, [re.compile(p, re.I) for p in pats], caps, note) for cid, pats, caps, note in CATALOG]

# Env var names that suggest a credential. Values are never read into output.
SECRET_ENV = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|PRIVATE_KEY|CREDENTIAL|AUTH|DATABASE_URL|_DSN$|ACCESS_KEY)", re.I)
# Env var name hints when the server itself is unknown.
ENV_HINTS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(GITHUB|GH|GITLAB)_", re.I), "code_host"),
    (re.compile(r"^(SLACK|DISCORD|TWILIO|SENDGRID|SMTP)_", re.I), "messaging"),
    (re.compile(r"^(AWS|GOOGLE_APPLICATION|GCP|AZURE|KUBECONFIG)", re.I), "cloud"),
    (re.compile(r"^(STRIPE|PAYPAL|PLAID)_", re.I), "payments"),
    (re.compile(r"(DATABASE_URL|POSTGRES|MYSQL|MONGO|REDIS)", re.I), "data_store"),
    (re.compile(r"^(NOTION|CONFLUENCE|JIRA|LINEAR)_", re.I), "docs"),
]


def identify(text: str) -> tuple[str, list[str], str] | None:
    """Return (catalog id, capabilities, note) for the first matching entry."""
    for cid, pats, caps, note in _COMPILED:
        if any(p.search(text) for p in pats):
            return cid, list(caps), note
    return None


# Well-known MCP packages. A launcher that fetches a name one or two edits away from one of
# these is probably a typo or a look-alike package.
KNOWN_PACKAGES = [
    "@modelcontextprotocol/server-filesystem", "@modelcontextprotocol/server-github",
    "@modelcontextprotocol/server-gitlab", "@modelcontextprotocol/server-slack",
    "@modelcontextprotocol/server-postgres", "@modelcontextprotocol/server-puppeteer",
    "@modelcontextprotocol/server-memory", "@modelcontextprotocol/server-everything",
    "@modelcontextprotocol/server-sequential-thinking", "@modelcontextprotocol/server-brave-search",
    "@modelcontextprotocol/server-gdrive", "@modelcontextprotocol/server-google-maps",
    "@modelcontextprotocol/server-redis", "@modelcontextprotocol/server-sentry",
    "mcp-server-fetch", "mcp-server-git", "mcp-server-time", "mcp-server-sqlite",
    "@playwright/mcp", "@stripe/mcp", "@notionhq/notion-mcp-server", "@sentry/mcp-server",
    "@supabase/mcp-server-supabase", "@upstash/context7-mcp", "@browserbasehq/mcp",
    "@cloudflare/mcp-server-cloudflare", "@azure/mcp", "awslabs.core-mcp-server",
    "figma-developer-mcp", "@wonderwhy-er/desktop-commander", "firecrawl-mcp", "@heroku/mcp-server",
    "@hubspot/mcp-server", "mongodb-mcp-server", "@neondatabase/mcp-server-neon",
]


def _distance(a: str, b: str, limit: int = 2) -> int:
    """Damerau-Levenshtein distance (adjacent swaps count as one), stopping early past `limit`."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev2: list[int] = []
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                v = min(v, prev2[j - 2] + 1)
            cur.append(v)
        if min(cur) > limit:
            return limit + 1
        prev2, prev = prev, cur
    return prev[-1]


def lookalike(pkg: str) -> str | None:
    """The well-known package this name imitates, if it is one or two edits away from it."""
    p = pkg.lower()
    if p in KNOWN_PACKAGES:
        return None
    for known in KNOWN_PACKAGES:
        if 0 < _distance(p, known) <= (1 if len(known) < 12 else 2):
            return known
        # Same package name under a different npm scope, e.g. @modelcontextprotocoI/server-github.
        if p.startswith("@") and known.startswith("@") and p.split("/")[-1] == known.split("/")[-1] \
                and p != known and 0 < _distance(p.split("/")[0], known.split("/")[0]) <= 2:
            return known
    return None
