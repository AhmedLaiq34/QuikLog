"""Sign-in rate limits in PostgreSQL (ADR 003, D8), so several API workers agree.

Counts come from `auth_events` through `qwiklog_auth_counts`; identifiers and IPs are stored only as digests.
Sign-in: 5 failures per identifier and 30 per IP in 15 minutes. Register: 5 per IP an hour. Reset and invitation
codes: 10 failures per IP in 15 minutes. A refusal is 429 with Retry-After.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from qwiklog.errors import Problem
from qwiklog.platform.accounts import digest

TOO_MANY = "Too many attempts. Wait a while and try again."


def _setting(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        value = 0
    if value <= 0:
        raise Problem(503, f"Set {name} to a positive whole number.")
    return value


@dataclass(frozen=True)
class Limit:
    kind: str
    failures_only: bool
    per_identifier: int | None
    per_ip: int | None
    window_minutes: int


def limits() -> dict[str, Limit]:
    window = _setting("QWIKLOG_LOGIN_WINDOW_MINUTES", 15)
    return {
        "sign_in": Limit("sign_in", True, _setting("QWIKLOG_LOGIN_MAX_FAILURES", 5), 30, window),
        "register": Limit("register", False, None, 5, 60),
        "password_reset": Limit("password_reset", True, None, 10, 15),
        "invitation_accept": Limit("invitation_accept", True, None, 10, 15),
    }


def client_ip(request) -> str | None:
    """The peer, or the first X-Forwarded-For entry when QWIKLOG_TRUST_FORWARDED=1 (behind a known proxy)."""
    if os.getenv("QWIKLOG_TRUST_FORWARDED", "0") == "1":
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else None


def check(conn, name: str, *, identifier: str | None = None, ip: str | None = None) -> None:
    """429 with Retry-After when the window already holds the limit for this identifier or IP."""
    limit = limits()[name]
    since = datetime.now(timezone.utc) - timedelta(minutes=limit.window_minutes)
    row = conn.execute("SELECT * FROM public.qwiklog_auth_counts(%s, %s, %s, %s, %s)",
                       (limit.kind, limit.failures_only, digest(identifier) if identifier else None,
                        digest(ip) if ip else None, since)).fetchone()
    over = ((limit.per_identifier is not None and identifier and row["by_identifier"] >= limit.per_identifier)
            or (limit.per_ip is not None and ip and row["by_ip"] >= limit.per_ip))
    if over:
        problem = Problem(429, TOO_MANY)
        problem.retry_after = limit.window_minutes * 60
        raise problem
