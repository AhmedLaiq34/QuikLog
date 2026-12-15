"""Cross-site request checks for the session cookie (ADR 003, D7).

Every cookie request that is not GET, HEAD or OPTIONS must come from an allowed Origin (when the browser sends
one) and carry `X-CSRF-Token` equal to the token stored on its session row; `SameSite=Lax` is the third check.
Bearer requests carry no ambient credential and are exempt. Sign-in and register have no session yet: they get
the Origin check only, and take JSON bodies only.
"""

from __future__ import annotations

import os
import secrets

from qwiklog.errors import Problem

SAFE = {"GET", "HEAD", "OPTIONS"}
FOREIGN = "The request did not come from the Enterlogue page. Reload and try again."
DEFAULT_ORIGINS = "http://127.0.0.1:3000,http://localhost:3000"


def allowed_origins() -> set[str]:
    raw = os.getenv("QWIKLOG_ALLOWED_ORIGINS", DEFAULT_ORIGINS)
    return {origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()}


def check_origin(request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin.rstrip("/") not in allowed_origins():
        raise Problem(403, FOREIGN)


def check(request, stored_token: str | None) -> None:
    """For a cookie request: nothing to check on a safe method; otherwise Origin and the token."""
    if request.method in SAFE:
        return
    check_origin(request)
    sent = request.headers.get("x-csrf-token", "")
    if not stored_token or not sent or not secrets.compare_digest(sent.encode(), stored_token.encode()):
        raise Problem(403, FOREIGN)
