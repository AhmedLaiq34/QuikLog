"""Short-lived, authenticated reporting choices shared by API workers."""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from tempfile import NamedTemporaryFile
import time

from .errors import Problem


def _key():
    path = Path(os.getenv("QWIKLOG_CONTINUATION_KEY_FILE", ".local/continuation.key"))
    try:
        if not path.exists():
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=path.parent) as file:
                file.write(secrets.token_bytes(32))
                file.flush()
                try:
                    os.link(file.name, path)
                except FileExistsError:
                    pass
        key = path.read_bytes()
        if len(key) != 32:
            raise ValueError
        return key
    except (OSError, ValueError):
        raise Problem(503, "Question follow-up storage is unavailable.") from None


def _binding(shop, actor, question, day):
    return hashlib.sha256(json.dumps([str(shop), str(actor), question, str(day)]).encode()).hexdigest()


def issue(shop, actor, question, day, prepared):
    record = {"binding": _binding(shop, actor, question, day),
              "expires": int(time.time()) + 900, "state": prepared["continuation_state"],
              "choices": [str(row["id"]) for row in prepared["choices"]]}
    data = base64.urlsafe_b64encode(json.dumps(record, separators=(",", ":")).encode()).decode()
    return data + "." + hmac.digest(_key(), data.encode(), "sha256").hex()


def read(token, shop, actor, question, day, selection):
    data, _, signature = token.partition(".")
    expected = hmac.digest(_key(), data.encode(), "sha256").hex()
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        raise Problem(409, "This question changed. Ask it again to refresh the choices.")
    record = json.loads(base64.urlsafe_b64decode(data))
    if (record["binding"] != _binding(shop, actor, question, day)
            or record["expires"] <= time.time() or (selection is not None and str(selection) not in record["choices"])):
        raise Problem(409, "These choices expired or changed. Ask the question again.")
    return record["state"]


# --- the Ask thread (Phase 4 plan, step 13). The question-bound issue/read above stay until step 22. ---

THREAD_TTL = 1800          # 30 minutes
THREAD_TURNS = 3
_THREAD_GONE = "This conversation expired or belongs to someone else. Ask the question again."


def _sign(record):
    data = base64.urlsafe_b64encode(json.dumps(record, separators=(",", ":"), ensure_ascii=False).encode()).decode()
    return data + "." + hmac.digest(_key(), data.encode(), "sha256").hex()


def issue_thread(shop, actor, thread):
    """Sign a thread: its last turns and the labels carried. Bound to shop, person and 30 minutes, not to
    the question or the day."""
    record = {"v": 1, "shop": str(shop), "actor": str(actor), "expires": int(time.time()) + THREAD_TTL,
              "turns": thread["turns"][-THREAD_TURNS:], "labels": thread["labels"]}
    return _sign(record)


def read_thread(token, shop, actor):
    """The thread of a token, or 409 when it is forged, altered, expired, or another shop's or person's."""
    data, _, signature = str(token).partition(".")
    expected = hmac.digest(_key(), data.encode(), "sha256").hex()
    if not signature or not hmac.compare_digest(expected.encode(), signature.encode()):
        raise Problem(409, _THREAD_GONE)
    try:
        record = json.loads(base64.urlsafe_b64decode(data))
        valid = (record["v"] == 1 and record["shop"] == str(shop) and record["actor"] == str(actor)
                 and record["expires"] > time.time())
    except (ValueError, KeyError, TypeError):
        valid = False
    if not valid:
        raise Problem(409, _THREAD_GONE)
    return {"turns": record["turns"], "labels": record["labels"]}
