"""Invariants of the books under random operations, valid and invalid, across every kind of entry.

Each run has a fixed seed and 60 operations drawn from a seeded random.Random: sales, purchases, receipts,
supplier payments, openings, expenses, sales returns, supplier returns, stock counts, reversals, reversals with a
replacement, and two ways of reaching a draft late (confirming a draft that was left pending, replaying an
approval). Many of them are meant to be refused (more stock than there is, more cash than there is, more than was
sold, a reversal with dependents, an entry already reversed). After EACH operation (items 1 to 5), and, for every
operation that posted, item 6:

  1. the journal sums to zero, in total and event by event;
  2. no tender (cash, bank, wallet) is below zero, and no product has stock or stock value below zero, or value
     left with no quantity;
  3. the inventory account equals the sum of the stock values of the products;
  4. receivable and payable of each party equal the outstanding amount of that party's open documents (due less
     allocations, document by document, each between zero and what was due);
  5. a refused operation changed no row of five ledger tables: ledger_events, ledger_lines, ledger_journal,
     ledger_allocations and the posted rows of ledger_drafts (count and a digest of every row of each);
  6. the reports agree with the journal: GET trial-balance (total zero, every account), GET stock (total equals
     the inventory account, product by product), GET profit (operating profit is minus the profit and loss
     accounts) and GET summary.
At the end of a run every tender and product is also checked at every sequence number, not just now, and every
party statement is checked against the journal.

A refusal is a Problem or an issue on the card. A database error that escapes means the handler let through what
the database then refused: the books are safe, but the handler is wrong, so that fails the test too."""
import os
import random
from collections import Counter
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from qwiklog.errors import Problem
from qwiklog.ledger import (
    confirm, create_correction, create_draft, create_entry, create_settlement, edit_draft, edit_entry,
    edit_settlement,
)
from qwiklog.main import app
from qwiklog.platform.catalog import add_party, add_product
from qwiklog.platform.db import session
from qwiklog.platform.manage import create_shop

SEEDS = (11, 22, 33, 44, 55, 66)
OPERATIONS = 60
TENDERS = ("cash", "bank", "wallet")
CATEGORIES = ("rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other")
PROFIT_AND_LOSS = ("sales", "sales_returns", "cogs", "operating_expense", "shrinkage", "count_gain", "damage",
                   "purchase_return_variance")
ACCOUNTS = ("cash", "bank", "wallet", "inventory", "receivable", "payable", "opening_equity", *PROFIT_AND_LOSS)
# The five tables a refused operation must leave exactly as they were.
FIVE = {"ledger_events": "ledger_events", "ledger_lines": "ledger_lines", "ledger_journal": "ledger_journal",
        "ledger_allocations": "ledger_allocations",
        "ledger_drafts (posted rows)": "(SELECT * FROM ledger_drafts WHERE status = 'posted')"}
KIND_OPERATIONS = ("sale", "purchase", "receipt", "payment", "opening", "expense", "sales_return",
                   "purchase_return", "stock_count", "reversal", "correction")
LATE_OPERATIONS = ("confirm_pending", "replay")


class Refused(Exception):
    """The operation was refused, by an issue on its card or by a Problem."""


class Run:
    def __init__(self, seed):
        self.seed = seed
        self.rng = random.Random(seed)
        with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
            _, self.token = create_shop(conn, f"Invariants {seed}")
        self.log = []
        self.pending = []           # drafts left unconfirmed: (kind, id, version)
        self.confirmed = []         # (id, version, key, replacement, receipt), for replays
        self.counts = Counter()     # (operation, "accepted" | "refused" | "replayed")
        self.keys = 0
        with session(self.token) as (conn, shop, _):
            self.products = [add_product(conn, shop, {"name": name, "unit": "kg", "sale_price_paisa": price})["id"]
                             for name, price in (("Rice", 20000), ("Sugar", 15000), ("Tea", 90000), ("Salt", 3000))]
            self.customers = [add_party(conn, shop, {"name": name, "role": "customer"})["id"]
                              for name in ("Aslam", "Bilal")]
            self.suppliers = [add_party(conn, shop, {"name": name, "role": "supplier"})["id"]
                              for name in ("Noor", "Omar")]
        self.client = TestClient(app, headers={"Authorization": f"Bearer {self.token}"})

    # ---- plumbing -------------------------------------------------------------------------------------------

    def query(self, sql, *params):
        with session(self.token) as (conn, _, _):
            return conn.execute(sql, params).fetchall()

    def key(self):
        self.keys += 1
        return f"run{self.seed}-{self.keys}"

    def state(self):
        """Row count and a digest of every row, for each of the five tables."""
        with session(self.token) as (conn, _, _):
            return {name: tuple(conn.execute(
                f"SELECT count(*) AS n, coalesce(md5(string_agg(t::text, '|' ORDER BY t::text)), '') AS digest "
                f"FROM {table} t").fetchone().values()) for name, table in FIVE.items()}

    def approve(self, conn, shop, actor, review, replacement=None):
        """Approve a card. A Problem is a refusal; the receipt is kept so that the approval can be replayed."""
        named = replacement and {"draft_id": replacement["id"], "version": replacement["version"]}
        key = self.key()
        try:
            receipt = confirm(conn, shop, actor, review["id"], review["version"], key, named)
        except Problem as problem:
            raise Refused(f"{problem.status} {problem.message}") from problem
        self.confirmed.append((review["id"], review["version"], key, named, receipt))
        return receipt

    def finish(self, conn, shop, actor, kind, review):
        """A card is approved, or, if it has issues, shown to be refused. Some valid cards are left pending."""
        if review["issues"]:
            if self.rng.random() < 0.5:
                with pytest.raises(Problem) as blocked:
                    confirm(conn, shop, actor, review["id"], review["version"], self.key())
                assert blocked.value.status in (409, 422), f"{kind}: {blocked.value.status} {blocked.value.message}"
            raise Refused("; ".join(review["issues"]))
        if self.rng.random() < 0.08:
            self.pending.append((kind, review["id"], review["version"]))
            raise Refused("left pending")
        return self.approve(conn, shop, actor, review)

    # ---- random inputs --------------------------------------------------------------------------------------

    def pick_products(self, how_many):
        chosen = self.rng.sample(self.products, how_many)
        if self.rng.random() < 0.04:
            chosen[0] = str(uuid4())            # a product of no shop
        return chosen

    def legs(self, amount, allow_break=True):
        """Tender legs for an amount: one to three tenders, adding up to it. Sometimes broken on purpose."""
        if amount <= 0:
            return []
        tenders = []
        for tender in self.rng.sample(("cash", "cash", "cash", "bank", "bank", "wallet"), 6):    # cash is likelier
            if tender not in tenders and len(tenders) < self.rng.choice((1, 1, 1, 2, 2, 3)):
                tenders.append(tender)
        cuts = sorted(self.rng.sample(range(1, amount), len(tenders) - 1)) if amount > len(tenders) else []
        parts = [b - a for a, b in zip([0, *cuts], [*cuts, amount])] if cuts or len(tenders) == 1 else [amount]
        legs = [{"tender": t, "amount_paisa": a} for t, a in zip(tenders, parts)]
        if allow_break and self.rng.random() < 0.08:
            legs[0] = {**legs[0], "amount_paisa": legs[0]["amount_paisa"] + self.rng.choice((-1, 1, 500))}
        return legs

    def money(self, low, high):
        return self.rng.randint(low, high)

    def owed(self, party):
        row = self.query(
            """SELECT coalesce(sum(delta_paisa) FILTER (WHERE account = 'receivable'), 0)
                      - coalesce(sum(delta_paisa) FILTER (WHERE account = 'payable'), 0) AS owed
               FROM ledger_journal WHERE party_id = %s""", party)[0]
        return abs(int(row["owed"]))

    def events(self, *kinds):
        return [str(r["id"]) for r in self.query(
            "SELECT id FROM ledger_events WHERE cardinality(%s::text[]) = 0 OR kind = ANY(%s) ORDER BY posting_seq",
            list(kinds), list(kinds))]

    def shelf(self):
        return {str(r["product_id"]): (r["quantity"], int(r["value"])) for r in self.query(
            """SELECT product_id, sum(stock_delta) AS quantity, sum(stock_value_delta_paisa) AS value
               FROM ledger_lines GROUP BY product_id""")}

    def lines_of(self, event):
        return [r["line_no"] for r in self.query(
            "SELECT line_no FROM ledger_lines WHERE event_id = %s ORDER BY line_no", event)]

    # ---- the operations -------------------------------------------------------------------------------------

    def merchandise(self, conn, shop, actor, kind):
        sale = kind == "sale"
        lines = [{"product_id": p, "quantity": self.rng.choice(("1", "2", "3", "0.5", "4", "12", "40")),
                  "unit_price_paisa": self.money(2000, 25000) if sale else self.money(2000, 15000)}
                 for p in self.pick_products(self.rng.choice((1, 1, 2)))]
        gross = sum(int(Decimal(line["quantity"]) * line["unit_price_paisa"]) for line in lines)    # a guess, never posted
        discount = self.rng.choice((0, 0, 0, self.money(0, max(gross // 10, 1)), gross + 1))
        total = max(gross - discount, 0)
        paid = self.rng.choice((0, total, total, self.money(0, total), total + self.money(1, 500)))
        party = self.rng.choice(self.customers if sale else self.suppliers) if self.rng.random() < 0.75 else None
        if self.rng.random() < 0.05:
            party = self.rng.choice(self.suppliers if sale else self.customers)      # the wrong role
        payload = {"kind": kind, "lines": lines, "paid_paisa": paid, "party_id": party, "discount_paisa": discount,
                   "issues": []}
        if self.rng.random() < 0.5:
            payload["payments"] = self.legs(paid)
        return self.finish(conn, shop, actor, kind, create_draft(conn, shop, actor, "Random entry", payload))

    def settlement(self, conn, shop, actor, receipt):
        party = self.rng.choice(self.customers if receipt else self.suppliers)
        owed = self.owed(party)
        amount = self.rng.choice((owed, self.money(1, max(owed, 1)), self.money(1, max(owed, 1)), owed + 1,
                                  self.money(1, 30000)))
        body = {"party_id": party, "amount_paisa": max(amount, 1)}
        if self.rng.random() < 0.7:
            body["tender"] = self.rng.choice(TENDERS)
        if self.rng.random() < 0.2:
            documents = self.events("sale" if receipt else "purchase", "opening")
            body["invoice_id"] = self.rng.choice(documents) if documents and self.rng.random() < 0.8 else str(uuid4())
        review = create_settlement(conn, shop, actor, body)
        return self.finish(conn, shop, actor, "receipt" if receipt else "payment", review)

    def entry(self, conn, shop, actor, kind, body):
        review = create_entry(conn, shop, actor, body)
        money = self.refund_asked(review)
        if money and self.rng.random() < 0.85:      # the card asks how the refund is paid: say how
            body = {**body, "payments": self.legs(money)}
            review = edit_entry(conn, shop, actor, review["id"], review["version"], body)
        return self.finish(conn, shop, actor, kind, review)

    @staticmethod
    def refund_asked(review):
        """The paisa a return card asks to have paid or received through a tender, read from its first issue."""
        words = review["issues"][0].split() if review["issues"] and review["issues"][0].startswith("Choose how the ") else []
        return int(words[3]) if len(words) > 4 and words[3].isdigit() else 0

    def opening(self, conn, shop, actor):
        way = self.rng.choice(("tender", "stock", "debt", "mixed"))
        body = {"kind": "opening"}
        if way in ("tender", "mixed"):
            body["tenders"] = self.legs(self.money(10000, 400000), allow_break=False)
        if way in ("stock", "mixed"):
            body["stock"] = [{"product_id": p, "quantity": self.rng.choice(("5", "2.5", "10")),
                              **({"cost_paisa": self.money(5000, 90000)} if self.rng.random() > 0.1 else {})}
                             for p in self.pick_products(self.rng.choice((1, 2)))]
        if way == "debt":
            body |= {"party_id": self.rng.choice(self.customers + self.suppliers), "amount_paisa": self.money(1000, 90000)}
        return self.entry(conn, shop, actor, "opening", body)

    def expense(self, conn, shop, actor):
        amount = self.money(500, 300000)
        body = {"kind": "expense", "category": self.rng.choice(CATEGORIES), "amount_paisa": amount}
        if self.rng.random() > 0.05:
            body["payments"] = self.legs(amount)
        if self.rng.random() < 0.5:
            body["note"] = "Random note"
        return self.entry(conn, shop, actor, "expense", body)

    def a_return(self, conn, shop, actor, sale):
        kind = "sale" if sale else "purchase"
        standing = [r["id"] for r in self.query(
            """SELECT e.id::text AS id FROM ledger_events e WHERE e.kind = %s AND NOT EXISTS (
                   SELECT 1 FROM ledger_events r WHERE r.original_event_id = e.id AND r.kind = 'reversal')
               ORDER BY e.posting_seq""", kind)]
        original = self.rng.choice(standing if standing and self.rng.random() < 0.9
                                   else self.events(kind, "opening", "reversal") or [str(uuid4())])
        lines = []
        for _ in range(self.rng.choice((1, 1, 2))):
            number = self.rng.choice(self.lines_of(original) or [1]) if self.rng.random() < 0.94 else 9
            quantity = self.rng.choice(("1", "1", "2", "0.5", "3", "10"))
            lines.append({"original_line_no": number, "quantity": quantity,
                          **({"condition": self.rng.choice(("resalable", "damaged"))} if sale
                             else {"credit_paisa": self.money(0, 60000)})})
        return self.entry(conn, shop, actor, "sales_return" if sale else "purchase_return",
                          {"kind": "sales_return" if sale else "purchase_return", "original_event_id": original,
                           "lines": lines})

    def stock_count(self, conn, shop, actor):
        shelf = self.shelf()
        lines = []
        for product in self.pick_products(self.rng.choice((1, 2, 3))):
            held = Decimal(shelf.get(product, (0, 0))[0])
            counted = self.rng.choice((Decimal(0), held, held, max(held - 1, Decimal(0)), held + 2, Decimal(self.money(0, 12))))
            line = {"product_id": product, "counted_quantity": format(counted.normalize(), "f")}
            if (counted > held) == (self.rng.random() < 0.9):      # a value for a surplus; wrong now and then
                line["value_paisa"] = self.money(1000, 40000)
            lines.append(line)
        body = {"kind": "stock_count", "lines": lines,
                "reason": "Shelf count" if self.rng.random() > 0.05 else "x"}
        return self.entry(conn, shop, actor, "stock_count", body)

    def reversal(self, conn, shop, actor):
        events = self.events() or [str(uuid4())]
        target = self.rng.choice(events[-8:] if self.rng.random() < 0.7 else events)
        shown = create_correction(conn, shop, actor, target, "Entered wrongly", False)
        return self.finish(conn, shop, actor, "reversal", shown["reversal"])

    def correction(self, conn, shop, actor):
        events = self.events() or [str(uuid4())]
        target = self.rng.choice(events[-8:] if self.rng.random() < 0.7 else events)
        shown = create_correction(conn, shop, actor, target, "Corrected", True)
        reversal, replacement = shown["reversal"], shown["replacement"]
        if replacement is None:
            if not reversal["issues"]:
                raise AssertionError("A reversal with no issue was given no replacement")
            return self.finish(conn, shop, actor, "reversal", reversal)
        if self.rng.random() < 0.6:
            replacement = self.change(conn, shop, actor, replacement)
        if self.rng.random() < 0.1:         # a replacement cannot be confirmed alone
            with pytest.raises(Problem) as alone:
                confirm(conn, shop, actor, replacement["id"], replacement["version"], self.key())
            assert alone.value.status == 409
        if reversal["issues"] or replacement["issues"]:
            with pytest.raises(Problem) as blocked:
                confirm(conn, shop, actor, reversal["id"], reversal["version"], self.key(),
                        {"draft_id": replacement["id"], "version": replacement["version"]})
            assert blocked.value.status in (409, 422)
            raise Refused("; ".join(reversal["issues"] + replacement["issues"]))
        return self.approve(conn, shop, actor, reversal, replacement)

    def change(self, conn, shop, actor, card):
        """The owner edits the replacement in its usual card, whatever its kind."""
        if "payload" in card:                                   # a sale or a purchase
            payload = card["payload"]
            lines = [{**line, "quantity": self.rng.choice(("1", "2", "5", "30"))} for line in payload["lines"]]
            paid = self.rng.choice((0, payload["paid_paisa"], self.money(0, 40000)))
            payload = {key: value for key, value in payload.items() if key != "payments"}
            return edit_draft(conn, shop, actor, card["id"], card["version"],
                              {**payload, "lines": lines, "paid_paisa": paid})
        if card["kind"] in ("customer_receipt", "supplier_payment"):
            body = {key: card[key] for key in ("party_id", "amount_paisa", "invoice_id", "tender")}
            return edit_settlement(conn, shop, actor, card["id"], card["version"],
                                   {**body, "amount_paisa": self.money(1, 60000)})
        entry = dict(card["input"])
        if card["kind"] == "expense":
            amount = self.money(100, 200000)
            entry |= {"amount_paisa": amount, "payments": self.legs(amount)}
        elif card["kind"] == "stock_count":
            entry["lines"] = [{**line, "counted_quantity": self.rng.choice(("0", "3", "20"))}
                              for line in entry["lines"]]
        elif card["kind"] == "opening" and "amount_paisa" in entry:
            entry["amount_paisa"] = self.money(1, 90000)
        elif card["kind"] in ("sales_return", "purchase_return"):
            entry["lines"] = [{**line, "quantity": self.rng.choice(("1", "2"))} for line in entry["lines"]]
            entry.pop("payments", None)
        return edit_entry(conn, shop, actor, card["id"], card["version"], entry)

    def confirm_pending(self, conn, shop, actor):
        """A draft left pending is confirmed late, after other entries changed the books under it."""
        if not self.pending:
            raise Refused("nothing pending")
        kind, draft, version = self.pending.pop(self.rng.randrange(len(self.pending)))
        return self.approve(conn, shop, actor, {"id": draft, "version": version})

    def replay(self, conn, shop, actor):
        """An approval is sent again with its key: the same receipt comes back and nothing is posted twice."""
        if not self.confirmed:
            raise Refused("nothing to replay")
        draft, version, key, named, receipt = self.rng.choice(self.confirmed)
        assert confirm(conn, shop, actor, draft, version, key, named) == receipt
        return None

    def perform(self, name):
        """One operation in one transaction. A refusal is caught inside it, so what was drafted is kept, as in the
        product; only a database error rolls everything back."""
        with session(self.token) as (conn, shop, actor):
            try:
                if name in ("sale", "purchase"):
                    return self.merchandise(conn, shop, actor, name)
                if name in ("receipt", "payment"):
                    return self.settlement(conn, shop, actor, name == "receipt")
                if name in ("sales_return", "purchase_return"):
                    return self.a_return(conn, shop, actor, name == "sales_return")
                return getattr(self, name)(conn, shop, actor)
            except Refused as refused:
                error = refused
        raise error

    # ---- the invariants -------------------------------------------------------------------------------------

    def check(self, reports=True):
        with session(self.token) as (conn, _, _):
            one = lambda sql, *p: conn.execute(sql, p).fetchone()      # noqa: E731
            many = lambda sql, *p: conn.execute(sql, p).fetchall()     # noqa: E731
            assert one("SELECT coalesce(sum(delta_paisa), 0) AS n FROM ledger_journal")["n"] == 0, "trial balance"
            assert not many("SELECT event_id FROM ledger_journal GROUP BY event_id HAVING sum(delta_paisa) <> 0"), \
                "an event whose journal does not sum to zero"
            held = {r["account"]: int(r["n"]) for r in many(
                "SELECT account, sum(delta_paisa) AS n FROM ledger_journal GROUP BY account")}
            for tender in TENDERS:
                assert held.get(tender, 0) >= 0, f"{tender} is negative: {held.get(tender)}"
            products = many("""SELECT product_id, sum(stock_delta) AS quantity, sum(stock_value_delta_paisa) AS value
                               FROM ledger_lines GROUP BY product_id""")
            for p in products:
                assert p["quantity"] >= 0 and p["value"] >= 0, f"stock below zero: {p}"
                assert p["quantity"] > 0 or p["value"] == 0, f"value with no stock: {p}"
            stock_value = sum(int(p["value"]) for p in products)
            assert held.get("inventory", 0) == stock_value, f"inventory {held.get('inventory', 0)} != stock {stock_value}"
            parties = many(
                """SELECT p.id::text AS party, p.role,
                          coalesce((SELECT sum(j.delta_paisa) FROM ledger_journal j WHERE j.party_id = p.id
                                    AND j.account = CASE p.role WHEN 'customer' THEN 'receivable' ELSE 'payable' END), 0)
                              * CASE p.role WHEN 'customer' THEN 1 ELSE -1 END AS control,
                          coalesce((SELECT sum(e.due_paisa - coalesce((SELECT sum(a.amount_paisa) FROM ledger_allocations a
                                                                       WHERE a.invoice_id = e.id), 0))
                                    FROM ledger_events e WHERE e.party_id = p.id AND e.due_paisa > 0), 0) AS open_documents
                   FROM parties p""")
            for p in parties:
                assert p["control"] == p["open_documents"], f"{p['role']} {p['party']}: control {p['control']} != open documents {p['open_documents']}"
            assert not many(
                """SELECT e.id FROM ledger_events e WHERE e.due_paisa > 0 AND
                   e.due_paisa - coalesce((SELECT sum(a.amount_paisa) FROM ledger_allocations a WHERE a.invoice_id = e.id), 0)
                       NOT BETWEEN 0 AND e.due_paisa"""), "a document is over- or under-settled"
            assert not many(
                """SELECT 1 FROM ledger_journal j JOIN parties p ON p.id = j.party_id
                   WHERE (j.account = 'receivable' AND p.role <> 'customer') OR (j.account = 'payable' AND p.role <> 'supplier')"""), \
                "a control account entry on a party of the wrong role"
            profit_and_loss = -sum(held.get(account, 0) for account in PROFIT_AND_LOSS)
        if not reports:
            return
        # The reports, over HTTP, agree with the journal.
        trial = self.client.get("/api/reports/trial-balance").json()
        assert trial["total_paisa"] == 0 and {a["account"]: a["balance_paisa"] for a in trial["accounts"]} == {
            account: held.get(account, 0) for account in ACCOUNTS}
        stock = self.client.get("/api/reports/stock").json()
        assert stock["total_paisa"] == held.get("inventory", 0)
        assert {p["product_id"]: p["value_paisa"] for p in stock["products"]} == {
            str(p["product_id"]): int(p["value"]) for p in products if p["quantity"] != 0 or p["value"] != 0}
        profit = self.client.get("/api/reports/profit").json()["lines"]
        assert profit["operating_profit"]["paisa"] == profit_and_loss, "profit report != journal"
        assert profit["net_sales"]["paisa"] == -held.get("sales", 0) - held.get("sales_returns", 0)
        summary = self.client.get("/api/summary").json()
        assert [summary[f"{name}_paisa"] for name in ("cash", "bank", "wallet", "inventory", "receivable", "payable")] == [
            held.get("cash", 0), held.get("bank", 0), held.get("wallet", 0), held.get("inventory", 0),
            held.get("receivable", 0), -held.get("payable", 0)]
        assert (summary["net_sales_paisa"], summary["cogs_paisa"]) == (profit["net_sales"]["paisa"], profit["cogs"]["paisa"])

    def check_history(self):
        """At every sequence number, no tender and no product was below zero; every statement matches the journal."""
        low = self.query(
            """SELECT min(balance) AS low FROM (
                   SELECT sum(sum(j.delta_paisa)) OVER (PARTITION BY j.account ORDER BY e.posting_seq) AS balance
                   FROM ledger_journal j JOIN ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
                   WHERE j.account IN ('cash', 'bank', 'wallet') GROUP BY j.account, e.posting_seq) x""")[0]["low"]
        assert low is None or low >= 0, f"a tender was below zero at some point: {low}"
        bad = self.query(
            """SELECT * FROM (
                   SELECT l.product_id, sum(sum(l.stock_delta)) OVER (PARTITION BY l.product_id ORDER BY e.posting_seq) AS quantity,
                          sum(sum(l.stock_value_delta_paisa)) OVER (PARTITION BY l.product_id ORDER BY e.posting_seq) AS value
                   FROM ledger_lines l JOIN ledger_events e ON (e.shop_id, e.id) = (l.shop_id, l.event_id)
                   GROUP BY l.product_id, e.posting_seq) x
               WHERE quantity < 0 OR value < 0 OR (quantity = 0 AND value <> 0)""")
        assert not bad, f"stock was below zero at some point: {bad}"
        for party in self.customers + self.suppliers:
            statement = self.client.get(f"/api/parties/{party}/statement").json()
            assert statement["balance_paisa"] == self.owed(party), f"statement of {party}"

    # ---- the run --------------------------------------------------------------------------------------------

    def setup(self):
        """The shop starts as a shop does, through the ledger like any other entry: PKR 30,000 in cash and 4,000
        in the bank, 20 kg of rice, then stock bought (some on credit) and a sale (part on credit). Not counted
        among the 60 random operations."""
        rice, sugar, tea, salt = self.products
        with session(self.token) as (conn, shop, actor):
            review = create_entry(conn, shop, actor, {"kind": "opening", "tenders": [
                {"tender": "cash", "amount_paisa": 3000000}, {"tender": "bank", "amount_paisa": 400000}],
                "stock": [{"product_id": rice, "quantity": "20", "cost_paisa": 200000}]})
            assert review["issues"] == [], review["issues"]
            confirm(conn, shop, actor, review["id"], review["version"], self.key())
            for kind, lines, paid, party in (
                    ("purchase", [(sugar, "30", 9000), (tea, "10", 70000)], 500000, self.suppliers[0]),
                    ("purchase", [(salt, "50", 2000)], 0, self.suppliers[1]),
                    ("sale", [(rice, "4", 22000), (sugar, "5", 12000)], 100000, self.customers[0])):
                review = create_draft(conn, shop, actor, "Setup", {
                    "kind": kind, "lines": [{"product_id": p, "quantity": q, "unit_price_paisa": price}
                                            for p, q, price in lines],
                    "paid_paisa": paid, "party_id": party, "discount_paisa": 0, "issues": []})
                assert review["issues"] == [], review["issues"]
                confirm(conn, shop, actor, review["id"], review["version"], self.key())

    def go(self):
        with self.client:       # one portal for all the requests of the run
            return self.run_operations()

    def run_operations(self):
        self.setup()
        self.check()
        names = list(KIND_OPERATIONS)
        self.rng.shuffle(names)      # every kind comes up in the first eleven operations, in a random order
        for n in range(OPERATIONS):
            name = names[n] if n < len(names) else self.rng.choice((*KIND_OPERATIONS, *KIND_OPERATIONS, *LATE_OPERATIONS))
            before = self.state()
            try:
                outcome = self.perform(name)
                result = "replayed" if name == "replay" else "accepted"
                assert outcome is None or isinstance(outcome, dict), outcome
            except (Refused, Problem) as refused:     # a Problem rolls the whole request back, as over HTTP
                result = "refused"
                self.log.append((n, name, result, str(refused)[:90]))
            except psycopg.Error as error:
                raise AssertionError(
                    f"seed {self.seed} operation {n} ({name}): the handler let through what the database refused: "
                    f"{type(error).__name__}: {error}") from error
            after = self.state()
            self.counts[(name, result)] += 1
            if result in ("refused", "replayed"):
                changed = [table for table in FIVE if before[table] != after[table]]
                assert not changed, f"seed {self.seed} operation {n} ({name}) was {result} but changed {changed}"
            else:
                assert after["ledger_events"][0] > before["ledger_events"][0], f"seed {self.seed} operation {n}: nothing posted"
            try:
                # A refused operation changed no row (checked above), so the reports cannot have moved: the
                # database invariants are checked after every operation, the reports after every one that posted.
                self.check(reports=result == "accepted")
            except AssertionError as broken:
                raise AssertionError(f"seed {self.seed} operation {n} ({name}, {result}): {broken}\n"
                                     + "\n".join(map(str, self.log[-5:]))) from broken
        self.check()
        self.check_history()
        return self


@pytest.mark.parametrize("seed", SEEDS)
def test_the_books_hold_after_every_random_operation(disposable_database, seed):
    run = Run(seed).go()
    accepted = {name for (name, result), n in run.counts.items() if result == "accepted"}
    refused = sum(n for (_, result), n in run.counts.items() if result == "refused")
    assert sum(run.counts.values()) == OPERATIONS
    # The run must have tried both ways: much was posted, much was refused, and several kinds were posted.
    assert sum(n for (_, result), n in run.counts.items() if result == "accepted") >= 12, run.counts
    assert refused >= 8, run.counts
    assert len(accepted) >= 6, (sorted(accepted), run.counts)


def test_the_random_choices_come_from_the_seed(disposable_database):
    """The same seed makes the same choices, so a failure can be run again."""
    first, second = Run(7), Run(7)
    assert [first.rng.random() for _ in range(5)] == [second.rng.random() for _ in range(5)]
    assert first.token != second.token and first.products != second.products      # the shops differ, the choices do not
