# Copyright (C) 2026 Theo van Oostrum
"""The Linear client of craft: one GraphQL operation per call.

In a cloud session, the proxy adds the Linear API key: the cloud environment
has a network secret for `api.linear.app`. In a terminal, set `LINEAR_API_KEY`.
`LINEAR_API_URL` points the client at another server, such as a test fake.
"""

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

# A backslash that Linear puts before ASCII punctuation, the characters that
# Markdown can escape.
ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")
URL = os.environ.get("LINEAR_API_URL", "https://api.linear.app/graphql")
# The cloud proxy replaces this value with the real key.
PLACEHOLDER_KEY = "set-by-the-cloud-proxy"
KEY_HINT = (
    "Linear needs an API key. In a cloud session, add a network secret for "
    "api.linear.app (header Authorization, the key without Bearer). "
    "In a terminal, set LINEAR_API_KEY."
)


class LinearError(Exception):
    """Linear refused a request."""


def send(request: urllib.request.Request) -> dict[str, Any]:
    """Send a request to Linear; return its JSON, or an error list on a failure."""
    try:
        with urllib.request.urlopen(request) as response:  # noqa: S310 - fixed host.
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            out: dict[str, Any] = json.load(error)
        except ValueError:
            out = {"errors": [{"message": f"HTTP {error.code} {error.reason}"}]}
        if error.code == 401:  # noqa: PLR2004 - HTTP Unauthorized.
            out.setdefault("errors", []).append({"message": KEY_HINT})
        return out
    except urllib.error.URLError as error:
        return {"errors": [{"message": f"cannot reach Linear: {error.reason}"}]}


def error_message(errors: list[dict[str, Any]]) -> str:
    """Return the messages of Linear's errors, with the key hint when sign-in fails."""
    messages = [
        str(e.get("extensions", {}).get("userPresentableMessage") or e["message"])
        for e in errors
    ]
    if any("authenticat" in m.lower() for m in messages):
        messages.append(KEY_HINT)
    return "; ".join(dict.fromkeys(messages))


def gql(query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    """Send one GraphQL operation to Linear and return its data."""
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    key = os.environ.get("LINEAR_API_KEY", PLACEHOLDER_KEY)
    headers = {"Content-Type": "application/json", "Authorization": key}
    request = urllib.request.Request(URL, body, headers)  # noqa: S310 - fixed host.
    out = send(request)
    errors: list[dict[str, Any]] = out.get("errors") or []
    if errors:
        raise LinearError(error_message(errors))
    return out["data"]


def unescape(text: str) -> str:
    """Return stored text without the Markdown escapes that Linear adds."""
    return ESCAPED.sub(r"\1", text)
