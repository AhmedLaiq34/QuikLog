"""Persist reviewable input and the immutable revisions of each draft."""

from uuid import uuid4

from psycopg.types.json import Jsonb

from qwiklog.errors import Problem
from .posting import merchandise, preview_after_reversal, replaced_by
from .posting.base import stock_effects
from .review import inspect_payload, valid_id


def insert_draft(conn, shop_id, actor_id, text, original_transcript=None, replaces_event_id=None):
    """A new draft. A replacement names the entry it replaces here, once: nothing may change it later.
    A draft that replaces nothing leaves the column out, so it can still be saved on a schema before 009."""
    draft_id = str(uuid4())
    columns, values = "", ()
    if replaces_event_id is not None:
        columns, values = ", replaces_event_id", (replaces_event_id,)
    conn.execute(
        f"""INSERT INTO ledger_drafts (shop_id, id, text, version, status, actor_id, original_transcript{columns})
            VALUES (%s,%s,%s,1,'draft',%s,%s{', %s' * len(values)})""",
        (shop_id, draft_id, text, actor_id, original_transcript, *values),
    )
    return draft_id


def save_revision(conn, shop_id, actor_id, draft_id, version, payload):
    conn.execute(
        """INSERT INTO ledger_revisions (shop_id, draft_id, version, actor_id, payload)
           VALUES (%s,%s,%s,%s,%s)""",
        (shop_id, draft_id, version, actor_id, Jsonb(payload)),
    )
    if version > 1:
        conn.execute(
            "UPDATE ledger_drafts SET version = %s WHERE shop_id = %s AND id = %s",
            (version, shop_id, draft_id),
        )


def lock_revision(conn, shop_id, draft_id, version, *, draft_type=None):
    """Lock a draft at its current version. With a draft type, only a draft of that type opens:
    "merchandise" (a sale or purchase), "settlement", or an entry kind."""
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
    previous = conn.execute(
        """SELECT payload FROM ledger_revisions
           WHERE shop_id = %s AND draft_id = %s AND version = %s""",
        (shop_id, draft_id, version),
    ).fetchone()["payload"]
    if draft_type is not None and (previous.get("draft_type") or "merchandise") != draft_type:
        raise Problem(409, "Use the editor for this draft's transaction type.")
    return draft_id, draft["text"], previous


def _save_merchandise(conn, shop_id, actor_id, draft_id, text, version, payload):
    with preview_after_reversal(conn, shop_id, actor_id, replaced_by(conn, shop_id, draft_id)):
        issues, posting = merchandise.prepare(conn, shop_id, payload)
        _, _, total, due, _ = inspect_payload(conn, shop_id, payload)  # the card shows the figures its issues block
        stock = stock_effects(conn, shop_id, posting)
    save_revision(conn, shop_id, actor_id, draft_id, version, payload)
    return {"id": draft_id, "version": version, "text": text, "payload": payload,
            "total_paisa": total, "due_paisa": due,
            "issues": issues, "status": "draft", "effects": {"stock": stock}}


def create_draft(conn, shop_id, actor_id, text, payload, *, original_transcript=None, replaces_event_id=None):
    if not isinstance(text, str) or not text.strip():
        raise Problem(422, "Enter the original transaction text.")
    draft_id = insert_draft(conn, shop_id, actor_id, text, original_transcript, replaces_event_id)
    return _save_merchandise(conn, shop_id, actor_id, draft_id, text, 1, payload)


def edit_draft(conn, shop_id, actor_id, draft_id, version, payload):
    draft_id, text, previous = lock_revision(conn, shop_id, draft_id, version, draft_type="merchandise")
    if isinstance(payload, dict) and "issues" not in payload:
        payload = {**payload, "issues": previous.get("issues", [])}
    return _save_merchandise(conn, shop_id, actor_id, draft_id, text, version + 1, payload)
