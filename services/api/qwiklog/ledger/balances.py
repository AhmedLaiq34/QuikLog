"""Shared transaction order and cash position for stock and payment operations."""


def lock_shop(conn, shop_id):
    # Subsequent READ COMMITTED statements see the previous holder's commit.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))", (str(shop_id),))


def available_cash(conn, shop_id):
    row = conn.execute(
        # The shop's opening cash is an opening event in the journal.
        """SELECT COALESCE(SUM(delta_paisa), 0) AS available
           FROM ledger_journal WHERE shop_id = %s AND account = 'cash'""", (shop_id,),
    ).fetchone()
    return int(row["available"])
