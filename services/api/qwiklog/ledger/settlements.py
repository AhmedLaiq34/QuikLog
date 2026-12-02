"""Review exact applications of one payment to a party's credit documents."""

from .balances import lock_shop
from .drafts import insert_draft, lock_revision, save_revision
from .posting import preview_after_reversal, replaced_by
from .posting.settlement import payment_preview as _preview


def _save_preview(conn, shop_id, actor_id, draft_id, version, preview):
    save_revision(conn, shop_id, actor_id, draft_id, version, {"draft_type": "settlement", **preview})
    return {"id": draft_id, "version": version, **preview, "status": "draft"}


def create_settlement(conn, shop_id, actor_id, body, replaces_event_id=None):
    lock_shop(conn, shop_id)
    with preview_after_reversal(conn, shop_id, actor_id, replaces_event_id):
        preview = _preview(conn, shop_id, body)
    draft_id = insert_draft(conn, shop_id, actor_id, "Settlement", replaces_event_id=replaces_event_id)
    return _save_preview(conn, shop_id, actor_id, draft_id, 1, preview)


def edit_settlement(conn, shop_id, actor_id, draft_id, version, body):
    lock_shop(conn, shop_id)
    draft_id, _, _ = lock_revision(conn, shop_id, draft_id, version, draft_type="settlement")
    with preview_after_reversal(conn, shop_id, actor_id, replaced_by(conn, shop_id, draft_id)):
        preview = _preview(conn, shop_id, body)
    return _save_preview(conn, shop_id, actor_id, draft_id, version + 1, preview)
