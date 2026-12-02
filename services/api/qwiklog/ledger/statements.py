"""Party credit documents and their dated settlements, read from the journal."""

from qwiklog.errors import Problem
from .review import valid_id


def statement_entries(conn, shop_id, party_id, through=None):
    """(name, role, entries oldest first), every entry with its running balance.

    An entry is an event that moved the party's receivable or payable account. A document's
    outstanding amount is what it left due, less the allocations of events up to the cutoff."""
    party_id = valid_id(party_id)
    if party_id is None:
        raise Problem(404, "Party not found.")
    party = conn.execute("SELECT name, role FROM parties WHERE shop_id = %s AND id = %s",
                         (shop_id, party_id)).fetchone()
    if party is None:
        raise Problem(404, "Party not found.")
    rows = conn.execute(
        """
        SELECT e.id::text AS event_id, e.kind, e.business_date, e.posting_seq, e.due_paisa,
               sum(j.delta_paisa * %(sign)s) AS delta_paisa
        FROM ledger_journal j
        JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
        WHERE j.shop_id = %(shop)s AND j.party_id = %(party)s AND j.account IN ('receivable', 'payable')
          AND (%(through)s::date IS NULL OR e.business_date <= %(through)s)
        GROUP BY e.id, e.kind, e.business_date, e.posting_seq, e.due_paisa
        ORDER BY e.posting_seq
        """,
        {"shop": shop_id, "party": party_id, "sign": 1 if party["role"] == "customer" else -1, "through": through},
    ).fetchall()
    settled = {row["invoice_id"]: row["settled"] for row in conn.execute(
        """
        SELECT a.invoice_id::text, sum(a.amount_paisa) AS settled FROM ledger_allocations a
        JOIN ledger_events e ON (e.shop_id, e.id) = (a.shop_id, a.event_id)
        WHERE a.shop_id = %(shop)s AND (%(through)s::date IS NULL OR e.business_date <= %(through)s)
          AND a.invoice_id = ANY(%(documents)s::uuid[])
        GROUP BY a.invoice_id
        """,
        {"shop": shop_id, "through": through,
         "documents": [row["event_id"] for row in rows if row["due_paisa"] > 0]},
    ).fetchall()}
    entries, balance = [], 0
    for row in rows:
        balance += row["delta_paisa"]
        outstanding = row["due_paisa"] - settled.get(row["event_id"], 0) if row["due_paisa"] > 0 else None
        entries.append({
            "event_id": row["event_id"], "kind": row["kind"], "business_date": str(row["business_date"]),
            "delta_paisa": int(row["delta_paisa"]), "balance_paisa": int(balance),
            "outstanding_paisa": int(outstanding) if outstanding is not None else None,
            "posting_seq": row["posting_seq"],
        })
    return party["name"], party["role"], entries


def party_statement(conn, shop_id, party_id, *, through=None, before=None, limit=50):
    """The newest `limit` entries before posting sequence `before`, oldest first. `next` is the
    sequence number to pass as `before` for the entries before these, or None."""
    name, role, entries = statement_entries(conn, shop_id, party_id, through)
    older = [entry for entry in entries if before is None or entry["posting_seq"] < before]
    page = older[-limit:]
    more = len(older) > len(page)
    return {"party_id": valid_id(party_id), "name": name, "role": role,
            "balance_paisa": entries[-1]["balance_paisa"] if entries else 0,
            "entries": [{key: value for key, value in entry.items() if key != "posting_seq"} for entry in page],
            "next": page[0]["posting_seq"] if more else None}
