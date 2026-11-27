"""Post one reviewed revision in the caller's transaction."""

import hashlib
import json
from fractions import Fraction
from uuid import uuid4

from qwiklog.errors import Problem
from .review import MAX_PAISA, inspect_payload, round_paisa, valid_id


def _receipt(row):
    return {"event_id": str(row["id"]), "draft_id": str(row["draft_id"]),
            "total_paisa": row["total_paisa"], "due_paisa": row["due_paisa"]}


def _stock_values(conn, shop_id, lines):
    ids = sorted({line["product_id"] for line in lines})
    rows = conn.execute(
        """SELECT product_id, SUM(stock_delta) AS quantity, SUM(stock_value_delta_paisa) AS value
           FROM ledger_lines WHERE shop_id = %s AND product_id = ANY(%s::uuid[])
           GROUP BY product_id""", (shop_id, ids),
    ).fetchall()
    balances = {str(row["product_id"]): (Fraction(row["quantity"]), int(row["value"])) for row in rows}
    values = []
    for n, line in enumerate(lines, 1):
        pid = line["product_id"]
        on_hand, value = balances.get(pid, (0, 0))
        quantity = Fraction(line["quantity"])
        if on_hand < quantity:
            raise Problem(409, f"Line {n} exceeds the quantity currently in stock.")
        cost = round_paisa(value * quantity / on_hand)
        if cost > MAX_PAISA:
            raise Problem(422, f"The stock value issued on line {n} exceeds the supported amount.")
        values.append(-cost)
        balances[pid] = (on_hand - quantity, value - cost)
    return values


def _check_cash(conn, shop_id, paid):
    cash = conn.execute(
        """SELECT opening_cash_paisa + COALESCE(
              (SELECT SUM(delta_paisa) FROM ledger_journal WHERE shop_id = %s AND account = 'cash'), 0
           ) AS available FROM shops WHERE id = %s""", (shop_id, shop_id),
    ).fetchone()["available"]
    if paid > cash:
        raise Problem(409, "The purchase payment exceeds the cash available.")


def _journal(kind, total, paid, due, party, values):
    sale = kind == "sale"
    entries = [("cash", paid if sale else -paid, None)]
    if sale:
        entries.append(("sales", -total, None))
    if due:
        entries.append(("receivable" if sale else "payable", due if sale else -due, party))
    for value in values:
        entries.append(("inventory", value, None))
        if sale:
            entries.append(("cogs", -value, None))
    return [entry for entry in entries if entry[1]]


def confirm(conn, shop_id, actor_id, draft_id, version, key):
    draft_id = valid_id(draft_id)
    if draft_id is None:
        raise Problem(404, "Draft not found.")
    if type(version) is not int or version < 1:
        raise Problem(422, "Supply a positive draft version.")
    if not isinstance(key, str) or not key.strip() or len(key) > 200 or chr(0) in key:
        raise Problem(422, "Supply an idempotency key between 1 and 200 characters.")
    # At READ COMMITTED, reads after this lock see the previous holder's commit.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))", (str(shop_id),))
    previous = conn.execute(
        """SELECT id, draft_id, draft_version, total_paisa, due_paisa FROM ledger_events
           WHERE shop_id = %s AND idempotency_key = %s""", (shop_id, key),
    ).fetchone()
    if previous:
        if str(previous["draft_id"]) != draft_id or previous["draft_version"] != version:
            raise Problem(409, "This confirmation key belongs to a different draft or revision.")
        return _receipt(previous)

    draft = conn.execute(
        """SELECT version, status FROM ledger_drafts
           WHERE shop_id = %s AND id = %s FOR UPDATE""", (shop_id, draft_id),
    ).fetchone()
    if not draft:
        raise Problem(404, "Draft not found.")
    if draft["version"] != version or draft["status"] != "draft":
        raise Problem(409, "This draft was already posted or a newer version exists.")
    payload = conn.execute(
        "SELECT payload FROM ledger_revisions WHERE shop_id = %s AND draft_id = %s AND version = %s",
        (shop_id, draft_id, version),
    ).fetchone()["payload"]
    issues, lines, total, due = inspect_payload(conn, shop_id, payload)
    if issues:
        raise Problem(422, " ".join(issues))
    kind = payload["kind"]
    paid = payload["paid_paisa"]
    party = valid_id(payload.get("party_id"))
    if kind == "purchase":
        _check_cash(conn, shop_id, paid)
        values = [line["net_paisa"] for line in lines]
    else:
        values = _stock_values(conn, shop_id, lines)
    event_id = str(uuid4())
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    event = conn.execute(
        """INSERT INTO ledger_events
           (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,kind,
            total_paisa,due_paisa,paid_paisa,party_id)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
           RETURNING id, draft_id, total_paisa, due_paisa""",
        (shop_id, event_id, draft_id, version, key, digest, actor_id, kind, total, due, paid, party),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO ledger_lines
               (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,gross_paisa,
                discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            [(shop_id, event_id, n, line["product_id"], line["quantity"], line["unit_price_paisa"],
              line["gross_paisa"], line["discount_paisa"], line["net_paisa"],
              line["quantity"] if kind == "purchase" else -line["quantity"], value)
             for n, (line, value) in enumerate(zip(lines, values), 1)],
        )
        entries = _journal(kind, total, paid, due, party, values)
        cursor.executemany(
            """INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa,party_id)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [(shop_id, event_id, n, *entry) for n, entry in enumerate(entries, 1)],
        )
    conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE shop_id = %s AND id = %s",
                 (shop_id, draft_id))
    return _receipt(event)
