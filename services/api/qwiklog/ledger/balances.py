"""Shared transaction order and cash position for stock and payment operations."""


def lock_shop(conn, shop_id):
    # Subsequent READ COMMITTED statements see the previous holder's commit.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))", (str(shop_id),))


def available_cash(conn, shop_id):
    row = conn.execute(
        """SELECT opening_cash_paisa + COALESCE(
              (SELECT SUM(delta_paisa) FROM ledger_journal WHERE shop_id = %s AND account = 'cash'), 0
           ) AS available FROM shops WHERE id = %s""", (shop_id, shop_id),
    ).fetchone()
    return int(row["available"])
