"""URL validation for learner-supplied links. Links are stored and displayed, never fetched or verified."""

from __future__ import annotations

import re
from urllib.parse import urlparse

GITHUB_REPO = re.compile(r"^https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}/?$")


def check_url(value: str) -> str:
    value = value.strip()
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or "." not in parsed.hostname:
        raise ValueError("Enter a full http(s) link, for example https://example.com/page")
    if parsed.username or parsed.password:
        raise ValueError("Links must not contain a user name or password")
    if any(c.isspace() for c in value) or len(value) > 500:
        raise ValueError("That link is not valid")
    return value


def check_github_repo(value: str) -> str:
    value = check_url(value).rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]
    if not GITHUB_REPO.match(value):
        raise ValueError("Enter a GitHub repository link such as https://github.com/owner/repository")
    return value
