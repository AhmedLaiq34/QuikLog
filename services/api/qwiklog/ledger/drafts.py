"""Persist reviewable input and each owner-approved edit before any posting."""

from uuid import uuid4

from psycopg.types.json import Jsonb

from qwiklog.errors import Problem
from .review import inspect_payload, valid_id


def _save_revision(conn, shop_id, actor_id, draft_id, text, version, payload):
    issues, _, total, due = inspect_payload(conn, shop_id, payload)
    conn.execute(
        """INSERT INTO ledger_revisions (shop_id, draft_id, version, actor_id, payload)
           VALUES (%s,%s,%s,%s,%s)""",
        (shop_id, draft_id, version, actor_id, Jsonb(payload)),
    )
    return {"id": draft_id, "version": version, "text": text, "payload": payload,
            "total_paisa": total, "due_paisa": due, "issues": issues, "status": "draft"}


def create_draft(conn, shop_id, actor_id, text, payload, *, original_transcript=None):
    if not isinstance(text, str) or not text.strip():
        raise Problem(422, "Enter the original transaction text.")
    draft_id = str(uuid4())
    conn.execute(
        """INSERT INTO ledger_drafts (shop_id, id, text, version, status, actor_id, original_transcript)
           VALUES (%s,%s,%s,1,'draft',%s,%s)""",
        (shop_id, draft_id, text, actor_id, original_transcript),
    )
    return _save_revision(conn, shop_id, actor_id, draft_id, text, 1, payload)


def edit_draft(conn, shop_id, actor_id, draft_id, version, payload):
    draft_id = valid_id(draft_id)
    if draft_id is None:
        raise Problem(404, "Draft not found.")
    if type(version) is not int or version < 1:
        raise Problem(422, "Supply a positive draft version.")
    draft = conn.execute(
        """SELECT version, text, status FROM ledger_drafts
           WHERE shop_id = %s AND id = %s FOR UPDATE""", (shop_id, draft_id),
    ).fetchone()
    if not draft:
        raise Problem(404, "Draft not found.")
    if draft["status"] != "draft" or draft["version"] != version:
        raise Problem(409, "This draft was already posted or a newer version exists.")
    if isinstance(payload, dict) and "issues" not in payload:
        previous = conn.execute(
            """SELECT payload FROM ledger_revisions
               WHERE shop_id = %s AND draft_id = %s AND version = %s""",
            (shop_id, draft_id, version),
        ).fetchone()["payload"]
        payload = {**payload, "issues": previous.get("issues", [])}
    next_version = version + 1
    result = _save_revision(conn, shop_id, actor_id, draft_id, draft["text"], next_version, payload)
    conn.execute(
        "UPDATE ledger_drafts SET version = %s WHERE shop_id = %s AND id = %s",
        (next_version, shop_id, draft_id),
    )
    return result
