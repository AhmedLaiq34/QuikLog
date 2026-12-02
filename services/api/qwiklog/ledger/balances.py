"""Shared transaction order and tender position for stock and payment operations."""

TENDERS = ("cash", "bank", "wallet")


def lock_shop(conn, shop_id):
    # Subsequent READ COMMITTED statements see the previous holder's commit.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))", (str(shop_id),))


def available(conn, shop_id):
    """What each tender holds now. A shop's opening balance is an opening event in the journal."""
    rows = conn.execute(
        """SELECT account, COALESCE(SUM(delta_paisa), 0) AS available
           FROM ledger_journal WHERE shop_id = %s AND account = ANY(%s) GROUP BY account""",
        (shop_id, list(TENDERS)),
    ).fetchall()
    held = {row["account"]: int(row["available"]) for row in rows}
    return {tender: held.get(tender, 0) for tender in TENDERS}
