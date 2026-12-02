"""Post every kind of ledger event directly as the authenticated writer, and check what the database refuses.

Each posting here is a raw insert, as the writer, of the rows that the API would write. Nothing in the
application's code decides whether it is allowed: only the checks in migration 009 do.
"""
from hashlib import sha256
import os
from types import SimpleNamespace
from uuid import uuid4

import psycopg
from psycopg import errors
import pytest

from qwiklog.platform.db import session
from qwiklog.platform.manage import create_shop, seed


@pytest.fixture
def new_shop(disposable_database, monkeypatch):
    """A seeded shop with PKR 1,000 cash, and a small book. Wallet 3,000, 10 packets of milk at 100 (opening),
    a purchase of 4 sugar (net 400, 100 owed to Noor) and a sale of 2 milk (300, 100 owed by Aslam)."""
    def create():
        token, shop_id, actor = uuid4().hex, uuid4(), uuid4()
        monkeypatch.setenv("QWIKLOG_DEMO_TOKEN", token)
        with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
            seed(conn, shop_id, actor, "Ledger constraint test")
        with session(token) as (conn, _, _):
            conn.execute("""INSERT INTO products (shop_id, name, unit, sale_price_paisa)
                            VALUES (%s, 'Sugar', 'packet', 16000), (%s, 'Tea', 'packet', 20000)""",
                         (shop_id, shop_id))
            conn.execute("INSERT INTO parties (shop_id, name, role) VALUES (%s, 'Bilal', 'customer')", (shop_id,))
            parties = {p["name"]: p["id"] for p in conn.execute("SELECT id, name FROM parties")}
            products = {p["name"]: p["id"] for p in conn.execute("SELECT id, name FROM products")}
        shop = SimpleNamespace(
            token=token, id=shop_id, actor=actor, customer=parties["Aslam"], supplier=parties["Noor"],
            other_customer=parties["Bilal"], milk=products["Full Cream Milk 1 L"], sugar=products["Sugar"],
            tea=products["Tea"])
        shop.opening = commit(shop, **opening_stock_spec(shop))
        shop.purchase = commit(shop, **purchase_spec(shop))
        shop.sale = commit(shop, **sale_spec(shop))
        return shop
    return create


@pytest.fixture
def shop(new_shop):
    return new_shop()


# ---- raw posting ----------------------------------------------------------------------------------

def line(product, quantity, delta, value, *, price=0, net=0, **extra):
    return {"product_id": product, "quantity": quantity, "unit_price_paisa": price, "gross_paisa": net,
            "discount_paisa": 0, "net_paisa": net, "stock_delta": delta, "stock_value_delta_paisa": value,
            **extra}


def post(conn, shop, kind, *, total=0, paid=0, due=0, credit=0, party=None, original=None, replaces=None,
         reason=None, lines=(), journal=(), allocations=(), seal=True, draft_replaces=None):
    """Write one event with its lines, journal entries and allocations. A journal entry is
    (account, delta, party, category), the last two optional."""
    draft, event = uuid4(), uuid4()
    conn.execute("INSERT INTO ledger_drafts (shop_id,id,text,actor_id,replaces_event_id) VALUES (%s,%s,'Entry',%s,%s)",
                 (shop.id, draft, shop.actor, draft_replaces))
    conn.execute("""INSERT INTO ledger_revisions (shop_id,draft_id,version,payload,actor_id)
                    VALUES (%s,%s,1,'{}',%s)""", (shop.id, draft, shop.actor))
    conn.execute("""INSERT INTO ledger_events
                    (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,kind,party_id,
                     total_paisa,paid_paisa,due_paisa,credit_paisa,original_event_id,replaces_event_id,reason)
                    VALUES (%s,%s,%s,1,%s,'test',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                 (shop.id, event, draft, str(uuid4()), shop.actor, kind, party, total, paid, due, credit,
                  original, replaces, reason))
    for n, item in enumerate(lines, start=1):
        conn.execute("""INSERT INTO ledger_lines
                        (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,gross_paisa,
                         discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa,original_line_no,
                         condition,counted_quantity,expected_quantity)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                     (shop.id, event, n, item["product_id"], item["quantity"], item["unit_price_paisa"],
                      item["gross_paisa"], item["discount_paisa"], item["net_paisa"], item["stock_delta"],
                      item["stock_value_delta_paisa"], item.get("original_line_no"), item.get("condition"),
                      item.get("counted_quantity"), item.get("expected_quantity")))
    for n, (account, delta, *rest) in enumerate(journal, start=1):
        conn.execute("""INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa,party_id,category)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                     (shop.id, event, n, account, delta, *(rest + [None, None])[:2]))
    for invoice, amount in allocations:
        conn.execute("""INSERT INTO ledger_allocations (shop_id,event_id,invoice_id,amount_paisa)
                        VALUES (%s,%s,%s,%s)""", (shop.id, event, invoice, amount))
    if seal:
        conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE (shop_id,id) = (%s,%s)", (shop.id, draft))
    return event


def commit(shop, **spec):
    with session(shop.token) as (conn, _, _):
        return post(conn, shop, **spec)


def snapshot(shop):
    with session(shop.token) as (conn, _, _):
        return [conn.execute(f"SELECT * FROM {table} ORDER BY 1,2,3").fetchall()
                for table in ("ledger_drafts", "ledger_revisions", "ledger_events", "ledger_lines",
                              "ledger_journal", "ledger_allocations")]


def refused(shop, *specs, error=errors.CheckViolation):
    """Post the specs in one transaction. The database refuses, and nothing changes."""
    before = snapshot(shop)
    with pytest.raises(error):
        with session(shop.token) as (conn, _, _):
            for spec in specs:
                post(conn, shop, **spec)
    assert snapshot(shop) == before


def figure(shop, sql):
    with session(shop.token) as (conn, _, _):
        return int(conn.execute(sql).fetchone()["n"])


def tender(shop, name):
    return figure(shop, f"SELECT coalesce(sum(delta_paisa), 0) AS n FROM ledger_journal WHERE account = '{name}'")


def on_hand(shop, product):
    return figure(shop, f"SELECT coalesce(sum(stock_delta), 0) AS n FROM ledger_lines WHERE product_id = '{product}'")


# ---- one valid posting of every kind -----------------------------------------------------------------

def opening_stock_spec(shop):
    """10 packets of milk (cost 1,000) and PKR 3,000 in the wallet."""
    return dict(kind="opening", total=4000, lines=[line(shop.milk, 10, 10, 1000, price=100, net=1000)],
                journal=[("inventory", 1000), ("wallet", 3000), ("opening_equity", -4000)])


def purchase_spec(shop, product=None, quantity=4, net=400, cash=200, wallet=100):
    due = net - cash - wallet
    return dict(kind="purchase", total=net, paid=cash + wallet, due=due, party=shop.supplier if due else None,
                lines=[line(product or shop.sugar, quantity, quantity, net, price=net // quantity, net=net)],
                journal=[("inventory", net)] + [(name, -amount) for name, amount in (("cash", cash), ("wallet", wallet)) if amount]
                + ([("payable", -due, shop.supplier)] if due else []))


def sale_spec(shop, quantity=2, cost=200, total=300, cash=100, bank=100, product=None):
    due = total - cash - bank
    return dict(kind="sale", total=total, paid=cash + bank, due=due, party=shop.customer if due else None,
                lines=[line(product or shop.milk, quantity, -quantity, -cost, price=total // quantity, net=total)],
                journal=[(name, amount) for name, amount in (("cash", cash), ("bank", bank)) if amount]
                + ([("receivable", due, shop.customer)] if due else [])
                + [("sales", -total), ("cogs", cost), ("inventory", -cost)])


def receipt_spec(shop, name="bank", amount=60):
    return dict(kind="customer_receipt", total=amount, paid=amount, party=shop.customer,
                journal=[(name, amount), ("receivable", -amount, shop.customer)],
                allocations=[(shop.sale, amount)])


def payment_spec(shop, name="wallet", amount=40):
    return dict(kind="supplier_payment", total=amount, paid=amount, party=shop.supplier,
                journal=[("payable", amount, shop.supplier), (name, -amount)],
                allocations=[(shop.purchase, amount)])


def opening_spec(shop):
    """Three packets of tea at 100 each, and PKR 5,000 in the bank."""
    return dict(kind="opening", total=5300, lines=[line(shop.tea, 3, 3, 300, price=100, net=300)],
                journal=[("inventory", 300), ("bank", 5000), ("opening_equity", -5300)])


def opening_debt_spec(shop):
    return dict(kind="opening", total=500, due=500, party=shop.other_customer,
                journal=[("receivable", 500, shop.other_customer), ("opening_equity", -500)])


def expense_spec(shop, tenders=(("cash", 150), ("wallet", 50)), category="rent"):
    total = sum(amount for _, amount in tenders)
    return dict(kind="expense", total=total, paid=total,
                journal=[("operating_expense", total, None, category)] + [(name, -amount) for name, amount in tenders])


def sales_return_spec(shop, quantity=1, net=150, cost=100, credit=None, line_no=1, product=None,
                      condition="resalable", damaged=False):
    credit = min(net, 100) if credit is None else credit
    returned = line(product or shop.milk, quantity, quantity, cost, price=150, net=net,
                    original_line_no=line_no, condition="damaged" if damaged else condition)
    items = [returned] + ([line(product or shop.milk, quantity, -quantity, -cost, original_line_no=line_no,
                                condition="damaged")] if damaged else [])
    journal = [("sales_returns", net)] + ([("receivable", -credit, shop.customer)] if credit else [])
    journal += [("cash", -(net - credit))] if net - credit else []
    journal += [("inventory", cost), ("cogs", -cost)]
    if damaged:
        journal += [("damage", cost), ("inventory", -cost)]
    return dict(kind="sales_return", total=net, paid=net - credit, credit=credit, party=shop.customer,
                original=shop.sale, lines=items, journal=journal,
                allocations=[(shop.sale, credit)] if credit else [])


def purchase_return_spec(shop, quantity=2, credit_total=150, carrying=200, credit=None, line_no=1, product=None):
    credit = min(credit_total, 100) if credit is None else credit
    journal = ([("payable", credit, shop.supplier)] if credit else [])
    journal += [("cash", credit_total - credit)] if credit_total - credit else []
    journal += [("inventory", -carrying)]
    if carrying != credit_total:
        journal += [("purchase_return_variance", carrying - credit_total)]
    return dict(kind="purchase_return", total=credit_total, paid=credit_total - credit, credit=credit,
                party=shop.supplier, original=shop.purchase,
                lines=[line(product or shop.sugar, quantity, -quantity, -carrying, price=100, net=credit_total,
                            original_line_no=line_no)],
                journal=journal, allocations=[(shop.purchase, credit)] if credit else [])


def stock_count_spec(shop, counted=7, expected=8, value=100):
    shortage = counted < expected
    return dict(kind="stock_count", total=value, reason="Counted the shelf",
                lines=[line(shop.milk, abs(counted - expected), counted - expected, -value if shortage else value,
                            counted_quantity=counted, expected_quantity=expected)],
                journal=[("shrinkage", value), ("inventory", -value)] if shortage
                else [("inventory", value), ("count_gain", -value)])


def inverse_spec(shop, event, *, replace=False):
    """The reversal of a posted event: its journal, lines and allocations with the opposite sign."""
    with session(shop.token) as (conn, _, _):
        head = conn.execute("SELECT total_paisa, due_paisa, party_id FROM ledger_events WHERE id = %s",
                            (event,)).fetchone()
        journal = [(r["account"], -r["delta_paisa"], r["party_id"], r["category"]) for r in conn.execute(
            "SELECT * FROM ledger_journal WHERE event_id = %s ORDER BY line_no", (event,))]
        lines = [line(r["product_id"], r["quantity"], -r["stock_delta"], -r["stock_value_delta_paisa"],
                      price=r["unit_price_paisa"], net=r["net_paisa"], original_line_no=r["line_no"])
                 for r in conn.execute("SELECT * FROM ledger_lines WHERE event_id = %s ORDER BY line_no", (event,))]
        allocations = [(r["invoice_id"], -r["amount_paisa"]) for r in conn.execute(
            "SELECT * FROM ledger_allocations WHERE event_id = %s ORDER BY invoice_id", (event,))]
    if head["due_paisa"]:
        allocations.append((event, head["due_paisa"]))
    return dict(kind="reversal", total=head["total_paisa"], party=head["party_id"], original=event,
                reason="Entered by mistake", lines=lines, journal=journal, allocations=allocations)


BUILDERS = {
    "sale": sale_spec, "purchase": purchase_spec, "customer_receipt": receipt_spec,
    "supplier_payment": payment_spec, "opening": opening_spec, "opening_debt": opening_debt_spec,
    "expense": expense_spec, "sales_return": sales_return_spec, "purchase_return": purchase_return_spec,
    "stock_count": stock_count_spec,
}
LABELS = [*BUILDERS, "reversal"]


def ready(shop, label):
    if label == "reversal":
        return inverse_spec(shop, commit(shop, **expense_spec(shop)))
    return BUILDERS[label](shop)


@pytest.mark.parametrize("label", LABELS)
def test_one_valid_posting_of_every_kind_commits(shop, label):
    spec = ready(shop, label)
    event = commit(shop, **spec)
    with session(shop.token, readonly=True) as (conn, _, _):
        assert conn.execute("SELECT kind FROM ledger_events WHERE id = %s", (event,)).fetchone()["kind"] == spec["kind"]
        assert conn.execute("SELECT sum(delta_paisa) AS n FROM ledger_journal WHERE event_id = %s",
                            (event,)).fetchone()["n"] == 0


def test_damaged_return_stock_only_and_tender_only_openings_and_split_credit_commit(shop):
    commit(shop, **sales_return_spec(shop, damaged=True))
    assert on_hand(shop, shop.milk) == 8
    stock_only = dict(kind="opening", total=300, lines=[line(shop.tea, 3, 3, 300, price=100, net=300)],
                      journal=[("inventory", 300), ("opening_equity", -300)])
    commit(shop, **stock_only)
    commit(shop, kind="opening", total=5000, journal=[("bank", 5000), ("opening_equity", -5000)])
    assert tender(shop, "bank") == 5100
    # A credit to the supplier smaller than the bill, with the rest refunded in cash and a gain on the return.
    commit(shop, **purchase_return_spec(shop, quantity=2, credit_total=300, carrying=200))
    assert tender(shop, "cash") == 100000 - 200 + 100 - 50 + 200


# ---- what the database refuses, for every kind ----------------------------------------------------------

def replace(spec, index, entry):
    journal = list(spec["journal"])
    journal[index] = entry
    return {**spec, "journal": journal}


WRONG_ACCOUNT = {
    "sale": lambda s: (2, ("payable", 100, s.customer)),
    "purchase": lambda s: (3, ("receivable", -100, s.supplier)),
    "customer_receipt": lambda s: (1, ("payable", -60, s.customer)),
    "supplier_payment": lambda s: (0, ("receivable", 40, s.supplier)),
    "opening": lambda s: (2, ("sales", -5300)),
    "opening_debt": lambda s: (1, ("sales", -500)),
    "expense": lambda s: (0, ("shrinkage", 200)),
    "sales_return": lambda s: (4, ("sales", -100)),
    "purchase_return": lambda s: (3, ("shrinkage", 50)),
    "stock_count": lambda s: (0, ("damage", 100)),
    "reversal": lambda s: (0, ("shrinkage", -200)),
}
WRONG_SIGN = {
    "sale": lambda s: (1, ("bank", -100)), "purchase": lambda s: (1, ("cash", 200)),
    "customer_receipt": lambda s: (0, ("bank", -60)), "supplier_payment": lambda s: (1, ("wallet", 40)),
    "opening": lambda s: (1, ("bank", -5000)), "expense": lambda s: (1, ("cash", 150)),
    "sales_return": lambda s: (2, ("cash", 50)), "purchase_return": lambda s: (1, ("cash", -50)),
}
# Header amounts that the table's own check refuses.
BROKEN_AMOUNTS = {
    "sale": {"due": 99}, "purchase": {"due": 101}, "customer_receipt": {"due": 10}, "supplier_payment": {"due": 10},
    "opening": {"paid": 1}, "opening_debt": {"due": 0}, "expense": {"paid": 199}, "sales_return": {"credit": 99},
    "purchase_return": {"credit": 99}, "stock_count": {"paid": 1}, "reversal": {"due": 1},
}
# Header amounts that the table accepts but that disagree with the lines, journal or allocations.
MISMATCHED_AMOUNTS = {
    "sale": {"total": 301, "due": 101}, "purchase": {"total": 401, "due": 101},
    "customer_receipt": {"total": 61, "paid": 61}, "supplier_payment": {"total": 41, "paid": 41},
    "opening": {"total": 5301}, "opening_debt": {"total": 501, "due": 501}, "expense": {"total": 201, "paid": 201},
    "sales_return": {"total": 151, "paid": 51}, "purchase_return": {"total": 151, "paid": 51},
    "stock_count": {"total": 101}, "reversal": {"total": 201},
}

def split_first_tender_leg(spec, shop):
    """The same tender twice in one event, adding up to the same amount."""
    journal = list(spec["journal"])
    index = next(i for i, entry in enumerate(journal) if entry[0] in ("cash", "bank", "wallet"))
    account, delta = journal[index][:2]
    journal[index:index + 1] = [(account, delta - 1 if delta > 0 else delta + 1), (account, 1 if delta > 0 else -1)]
    return {**spec, "journal": journal}


NEEDS_PARTY = ["sale", "purchase", "customer_receipt", "supplier_payment", "opening_debt", "sales_return",
               "purchase_return"]
MUTATIONS = {
    "unbalanced": (LABELS, lambda spec, s: replace(spec, 0, (spec["journal"][0][0], spec["journal"][0][1] + 1,
                                                              *spec["journal"][0][2:]))),
    "wrong_account": (WRONG_ACCOUNT, lambda spec, s: replace(spec, *WRONG_ACCOUNT[spec["label"]](s))),
    "wrong_tender_sign": (WRONG_SIGN, lambda spec, s: replace(spec, *WRONG_SIGN[spec["label"]](s))),
    "broken_amounts": (BROKEN_AMOUNTS, lambda spec, s: {**spec, **BROKEN_AMOUNTS[spec["label"]]}),
    "mismatched_amounts": (MISMATCHED_AMOUNTS, lambda spec, s: {**spec, **MISMATCHED_AMOUNTS[spec["label"]]}),
    "missing_party": (NEEDS_PARTY, lambda spec, s: {**spec, "party": None}),
    "unwanted_party": (["opening", "expense", "stock_count", "reversal"],
                       lambda spec, s: {**spec, "party": s.customer}),
    "tender_twice": (["sale", "purchase", "opening", "expense", "sales_return", "purchase_return"],
                     lambda spec, s: split_first_tender_leg(spec, s)),
    "unsealed_draft": (LABELS, lambda spec, s: {**spec, "seal": False}),
    "extra_line": (["customer_receipt", "supplier_payment", "opening_debt", "expense", "reversal"],
                   lambda spec, s: {**spec, "lines": [*spec.get("lines", ()), line(s.milk, 1, 1, 0)]}),
    "extra_allocation": (["sale", "purchase", "opening", "opening_debt", "expense", "stock_count", "reversal"],
                         lambda spec, s: {**spec, "allocations": [*spec.get("allocations", ()), (s.sale, 1)]}),
    "no_allocation": (["customer_receipt", "supplier_payment", "sales_return", "purchase_return"],
                      lambda spec, s: {**spec, "allocations": []}),
}
CASES = [(label, name) for name, (labels, _) in MUTATIONS.items() for label in labels]


@pytest.mark.parametrize(("label", "name"), CASES)
def test_invalid_posting_is_refused_and_changes_nothing(shop, label, name):
    spec = {**ready(shop, label), "label": label}
    mutated = MUTATIONS[name][1](spec, shop)
    mutated.pop("label")
    refused(shop, mutated)


@pytest.mark.parametrize("label", NEEDS_PARTY)
def test_another_shops_party_is_refused(shop, new_shop, label):
    other = new_shop()
    spec = ready(shop, label)
    journal = [(e[0], e[1], other.customer if len(e) > 2 and e[2] else None, *e[3:]) for e in spec["journal"]]
    refused(shop, {**spec, "party": other.customer, "journal": journal},
            error=(errors.ForeignKeyViolation, errors.CheckViolation))


@pytest.mark.parametrize("label", ["sales_return", "purchase_return", "reversal"])
def test_another_shops_original_event_is_refused(shop, new_shop, label):
    other = new_shop()
    spec = ready(shop, label)
    refused(shop, {**spec, "original": other.sale}, error=(errors.ForeignKeyViolation, errors.CheckViolation))


def test_a_receipt_cannot_allocate_a_negative_amount(shop):
    second = commit(shop, **sale_spec(shop))
    receipt = receipt_spec(shop, "cash", 10) | {"allocations": [(second, 10)]}
    commit(shop, **receipt)
    # The second sale is 10 short of open, so a negative 10 would stay within its due amount.
    refused(shop, receipt_spec(shop, "cash", 60) | {"allocations": [(shop.sale, 70), (second, -10)]})


def test_expense_category_must_be_in_the_list(shop):
    refused(shop, expense_spec(shop, category="gifts"))
    for category in ("rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other"):
        commit(shop, **expense_spec(shop, tenders=(("cash", 10),), category=category))


def test_opening_must_not_double_count_stock_or_a_tender(shop):
    # Milk and the wallet were opened by the shop's first event, and milk has moved since.
    refused(shop, dict(kind="opening", total=500, lines=[line(shop.milk, 5, 5, 500, price=100, net=500)],
                       journal=[("inventory", 500), ("opening_equity", -500)]))
    refused(shop, dict(kind="opening", total=10, journal=[("wallet", 10), ("opening_equity", -10)]))
    refused(shop, dict(kind="opening", total=10, journal=[("cash", 10), ("opening_equity", -10)]))
    refused(shop, dict(kind="opening", total=0, journal=[]))                       # nothing opened


def test_opening_debt_uses_the_account_of_the_party_role(shop):
    refused(shop, dict(kind="opening", total=500, due=500, party=shop.supplier,
                       journal=[("receivable", 500, shop.supplier), ("opening_equity", -500)]))
    debt = commit(shop, kind="opening", total=500, due=500, party=shop.supplier,
                  journal=[("payable", -500, shop.supplier), ("opening_equity", 500)])
    # An opening debt is a document: it is paid like a bill, and no more than it owes.
    commit(shop, kind="supplier_payment", total=200, paid=200, party=shop.supplier,
           journal=[("payable", 200, shop.supplier), ("cash", -200)], allocations=[(debt, 200)])
    refused(shop, dict(kind="supplier_payment", total=301, paid=301, party=shop.supplier,
                       journal=[("payable", 301, shop.supplier), ("cash", -301)], allocations=[(debt, 301)]))


# ---- guards: no tender and no product below zero -------------------------------------------------------

@pytest.mark.parametrize("name", ["cash", "bank", "wallet"])
def test_a_tender_cannot_go_below_zero(shop, name):
    commit(shop, **opening_spec(shop))               # the bank now holds money
    balance = tender(shop, name)
    refused(shop, expense_spec(shop, tenders=((name, balance + 1),)))
    refused(shop, purchase_spec(shop, cash=0, wallet=0, net=400) | {
        "paid": balance + 1, "due": 0, "total": balance + 1,
        "journal": [("inventory", balance + 1), (name, -(balance + 1))],
        "lines": [line(shop.sugar, 4, 4, balance + 1, price=1, net=balance + 1)]})
    commit(shop, **expense_spec(shop, tenders=((name, balance),)))
    assert tender(shop, name) == 0


@pytest.mark.parametrize("name", ["cash", "bank", "wallet"])
def test_a_later_receipt_in_the_same_transaction_cannot_fund_earlier_spending(shop, name):
    commit(shop, **opening_spec(shop))
    balance = tender(shop, name)
    refused(shop, expense_spec(shop, tenders=((name, balance + 30),)), receipt_spec(shop, name, 60))
    # The same two events in the right order are fine.
    with session(shop.token) as (conn, _, _):
        post(conn, shop, **receipt_spec(shop, name, 60))
        post(conn, shop, **expense_spec(shop, tenders=((name, balance + 30),)))
    assert tender(shop, name) == 30


def test_stock_cannot_go_below_zero_in_quantity_or_value_or_keep_value_at_zero_quantity(shop):
    assert on_hand(shop, shop.milk) == 8
    for quantity, cost in ((9, 800), (8, 801), (8, 799)):
        refused(shop, sale_spec(shop, quantity=quantity, cost=cost, total=150 * quantity,
                                cash=150 * quantity, bank=0))
    commit(shop, **sale_spec(shop, quantity=8, cost=800, total=1200, cash=1200, bank=0))
    assert on_hand(shop, shop.milk) == 0


def test_a_later_purchase_in_the_same_transaction_cannot_cover_earlier_stock_shortfall(shop):
    refused(shop, sale_spec(shop, quantity=9, cost=800, total=1350, cash=1350, bank=0),
            purchase_spec(shop, product=shop.milk, quantity=1, net=100, cash=100, wallet=0))
    with session(shop.token) as (conn, _, _):
        post(conn, shop, **purchase_spec(shop, product=shop.milk, quantity=1, net=100, cash=100, wallet=0))
        post(conn, shop, **sale_spec(shop, quantity=9, cost=900, total=1350, cash=1350, bank=0))
    assert on_hand(shop, shop.milk) == 0


# ---- returns -----------------------------------------------------------------------------------------

def test_sales_return_cannot_exceed_the_quantity_net_or_cost_of_the_sold_line(shop):
    refused(shop, sales_return_spec(shop, quantity=3, net=150, cost=100))        # three of two
    refused(shop, sales_return_spec(shop, quantity=1, net=301, cost=100))        # more than the line's 300
    refused(shop, sales_return_spec(shop, quantity=1, net=150, cost=201))        # more than the line's cost of 200
    commit(shop, **sales_return_spec(shop, net=250, cost=100))
    refused(shop, sales_return_spec(shop, net=51, cost=100, credit=0))           # 250 and 51 are more than 300
    refused(shop, sales_return_spec(shop, net=50, cost=101, credit=0))           # 100 and 101 are more than 200
    refused(shop, sales_return_spec(shop, quantity=2, net=300, cost=200))        # two more units, one remains


def test_sales_returns_recover_exactly_the_net_and_cost_once_the_whole_quantity_is_back(shop):
    refused(shop, sales_return_spec(shop, quantity=2, net=299, cost=200))
    refused(shop, sales_return_spec(shop, quantity=2, net=300, cost=199))
    commit(shop, **sales_return_spec(shop))
    refused(shop, sales_return_spec(shop, net=149, cost=100, credit=0))
    refused(shop, sales_return_spec(shop, net=150, cost=99, credit=0))
    commit(shop, **sales_return_spec(shop, credit=0))
    assert figure(shop, "SELECT coalesce(sum(net_paisa), 0) AS n FROM ledger_lines WHERE original_line_no = 1") == 300


def test_sales_return_must_name_a_line_of_the_original_with_the_same_product(shop):
    refused(shop, sales_return_spec(shop, line_no=2))
    refused(shop, sales_return_spec(shop, product=shop.tea))
    refused(shop, {**sales_return_spec(shop), "party": shop.other_customer})
    refused(shop, {**sales_return_spec(shop), "original": shop.purchase})


def test_damaged_return_needs_its_write_off_and_a_condition(shop):
    spec = sales_return_spec(shop, damaged=True)
    undamaged = sales_return_spec(shop)
    refused(shop, {**undamaged, "lines": [{**undamaged["lines"][0], "condition": "damaged"}]})   # no write-off
    refused(shop, {**spec, "lines": [{**spec["lines"][0], "condition": None}, spec["lines"][1]]})
    refused(shop, {**spec, "lines": [spec["lines"][0], {**spec["lines"][1], "quantity": 2, "stock_delta": -2}]})


def test_a_reversed_sale_cannot_be_returned(shop):
    commit(shop, **inverse_spec(shop, shop.sale))
    refused(shop, sales_return_spec(shop, credit=0))       # the reversal closed the sale: nothing is owed


def test_return_must_reduce_what_is_owed_before_anything_is_refunded(shop):
    refused(shop, sales_return_spec(shop, credit=0))                    # refund all 150 although 100 is owed
    refused(shop, sales_return_spec(shop, credit=50))
    commit(shop, **receipt_spec(shop, "cash", 100))                      # settle the sale; nothing is owed now
    refused(shop, sales_return_spec(shop, credit=100) | {"paid": 50})
    commit(shop, **sales_return_spec(shop, credit=0))
    assert tender(shop, "cash") == 100000 - 200 + 100 + 100 - 150


def test_purchase_return_cannot_exceed_the_quantity_or_the_cost_of_the_bought_line(shop):
    refused(shop, purchase_return_spec(shop, quantity=5, credit_total=150, carrying=250))
    refused(shop, purchase_return_spec(shop, quantity=4, credit_total=401, carrying=400))
    commit(shop, **purchase_return_spec(shop, quantity=2, credit_total=300, carrying=200))
    refused(shop, purchase_return_spec(shop, quantity=2, credit_total=101, carrying=200, credit=0))
    commit(shop, **purchase_return_spec(shop, quantity=2, credit_total=100, carrying=200, credit=0))
    assert on_hand(shop, shop.sugar) == 0
    refused(shop, purchase_return_spec(shop, quantity=1, credit_total=1, carrying=0))


def test_purchase_return_must_name_its_line_and_reduce_the_bill_first_and_not_follow_a_reversal(shop):
    refused(shop, purchase_return_spec(shop, line_no=2))
    refused(shop, purchase_return_spec(shop, product=shop.tea))
    refused(shop, purchase_return_spec(shop, credit=0))
    refused(shop, purchase_return_spec(shop, credit=60))
    commit(shop, **inverse_spec(shop, shop.purchase))
    refused(shop, purchase_return_spec(shop))


# ---- stock counts --------------------------------------------------------------------------------------

def test_stock_count_needs_the_expected_quantity_a_reason_and_one_line_per_product(shop):
    refused(shop, stock_count_spec(shop, counted=7, expected=9))
    refused(shop, {**stock_count_spec(shop), "reason": None})
    duplicated = stock_count_spec(shop)
    refused(shop, {**duplicated, "total": 200, "lines": duplicated["lines"] * 2,
                   "journal": [("shrinkage", 200), ("inventory", -200)]})
    surplus = stock_count_spec(shop, counted=9, expected=8, value=120)
    commit(shop, **surplus)
    assert on_hand(shop, shop.milk) == 9
    commit(shop, **stock_count_spec(shop, counted=0, expected=9, value=920))


# ---- reversals -----------------------------------------------------------------------------------------

REVERSAL_BREAKS = {
    "journal_amount": ("expense", lambda s: replace(s, 1, (s["journal"][1][0], s["journal"][1][1] + 1))),
    "journal_account": ("expense", lambda s: replace(s, 1, ("wallet", s["journal"][1][1]))),
    "journal_category": ("expense", lambda s: replace(s, 0, (*s["journal"][0][:3], "fees"))),
    "line_price": ("sale", lambda s: {**s, "lines": [{**s["lines"][0], "unit_price_paisa": 151}]}),
    "line_quantity": ("sale", lambda s: {**s, "lines": [{**s["lines"][0], "quantity": 3, "stock_delta": 3}]}),
    "line_missing": ("sale", lambda s: {**s, "lines": []}),
    "line_wrong_number": ("sale", lambda s: {**s, "lines": [{**s["lines"][0], "original_line_no": 2}]}),
    "allocation_missing": ("sale", lambda s: {**s, "allocations": []}),
    "allocation_changed": ("sale", lambda s: {**s, "allocations": [(s["allocations"][0][0], 99)]}),
    "allocation_same_sign": ("receipt", lambda s: {**s, "allocations": [(i, -a) for i, a in s["allocations"]]}),
    "no_reason": ("expense", lambda s: {**s, "reason": None}),
    "other_total": ("expense", lambda s: {**s, "total": s["total"] + 1}),
}


@pytest.mark.parametrize("name", REVERSAL_BREAKS)
def test_reversal_that_is_not_the_exact_inverse_is_refused(shop, name):
    target, change = REVERSAL_BREAKS[name]
    event = {"expense": lambda: commit(shop, **expense_spec(shop)),
             "sale": lambda: shop.sale,
             "receipt": lambda: commit(shop, **receipt_spec(shop))}[target]()
    refused(shop, change(inverse_spec(shop, event)))


def test_a_sale_and_a_receipt_can_each_be_reversed_with_their_allocations(shop):
    receipt = commit(shop, **receipt_spec(shop))
    commit(shop, **inverse_spec(shop, receipt))               # reopens the 60
    commit(shop, **inverse_spec(shop, shop.sale))             # closes the sale with its whole due amount
    assert figure(shop, "SELECT coalesce(sum(amount_paisa), 0) AS n FROM ledger_allocations "
                        f"WHERE invoice_id = '{shop.sale}'") == 100
    assert figure(shop, "SELECT coalesce(sum(delta_paisa), 0) AS n FROM ledger_journal "
                        "WHERE account IN ('receivable', 'sales')") == 0


def test_an_entry_is_reversed_once_and_a_reversal_is_not_reversed(shop):
    expense = commit(shop, **expense_spec(shop))
    reversal = commit(shop, **inverse_spec(shop, expense))
    before = snapshot(shop)
    with pytest.raises(errors.UniqueViolation):
        with session(shop.token) as (conn, _, _):
            post(conn, shop, **inverse_spec(shop, expense))
    assert snapshot(shop) == before
    refused(shop, inverse_spec(shop, reversal))


def test_an_entry_with_later_dependents_is_not_reversed_unless_they_were_reversed_first(shop):
    first = commit(shop, **purchase_spec(shop, product=shop.milk, quantity=1, net=100, cash=100, wallet=0))
    second = commit(shop, **purchase_spec(shop, product=shop.milk, quantity=1, net=100, cash=100, wallet=0))
    refused(shop, inverse_spec(shop, first))
    commit(shop, **inverse_spec(shop, second))
    commit(shop, **inverse_spec(shop, first))


def test_a_receipt_against_a_sale_stands_in_the_way_of_reversing_it_until_it_is_reversed(shop):
    receipt = commit(shop, **receipt_spec(shop, "cash", 40))
    refused(shop, inverse_spec(shop, shop.sale))
    commit(shop, **inverse_spec(shop, receipt))
    commit(shop, **inverse_spec(shop, shop.sale))


def test_a_return_against_a_sale_stands_in_the_way_of_reversing_it_until_it_is_reversed(shop):
    returned = commit(shop, **sales_return_spec(shop))
    refused(shop, inverse_spec(shop, shop.sale))
    commit(shop, **inverse_spec(shop, returned))
    commit(shop, **inverse_spec(shop, shop.sale))


# ---- replacements -------------------------------------------------------------------------------------

def test_replacement_follows_a_reversal_of_an_entry_of_its_own_kind(shop):
    expense = commit(shop, **expense_spec(shop))
    refused(shop, expense_spec(shop) | {"replaces": expense})                          # nothing reversed yet
    commit(shop, **inverse_spec(shop, expense))
    refused(shop, sale_spec(shop, quantity=1, cost=100, total=150, cash=150, bank=0) | {"replaces": expense})
    replacement = commit(shop, **expense_spec(shop, tenders=(("cash", 30),)) | {
        "replaces": expense, "draft_replaces": expense})
    refused(shop, expense_spec(shop) | {"replaces": expense}, error=errors.UniqueViolation)   # replaced once only
    assert replacement


def test_reversal_and_replacement_in_one_transaction(shop):
    expense = commit(shop, **expense_spec(shop))
    with session(shop.token) as (conn, _, _):
        post(conn, shop, **inverse_spec(shop, expense))
        post(conn, shop, **expense_spec(shop, tenders=(("cash", 30),)) | {"replaces": expense})
    assert tender(shop, "cash") == 100000 - 200 + 100 - 150 + 150 - 30


# ---- who may write, which shop, and the isolation level --------------------------------------------------

def writer_connection(shop, token):
    conn = psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"])
    conn.execute("SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true)",
                 (str(shop.id), sha256(token.encode()).hexdigest()))
    return conn


def test_a_viewers_credential_cannot_post(shop):
    viewer, token = uuid4(), uuid4().hex
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        conn.execute("INSERT INTO shop_actors VALUES (%s, %s, 'viewer')", (shop.id, viewer))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(token.encode()).hexdigest(), shop.id, viewer))
    before = snapshot(shop)
    with pytest.raises(errors.InsufficientPrivilege):
        with writer_connection(shop, token) as conn:
            post(conn, shop, **expense_spec(shop))
    assert snapshot(shop) == before


@pytest.mark.parametrize("kind", ["sale", "purchase", "customer_receipt", "supplier_payment", "opening", "expense",
                                  "sales_return", "purchase_return", "stock_count", "reversal"])
def test_posting_under_repeatable_read_is_refused_for_every_kind(shop, kind):
    before = snapshot(shop)
    draft = uuid4()
    with pytest.raises(errors.ActiveSqlTransaction):
        with psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"]) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            conn.execute("SELECT set_config('app.shop_id', %s, true), set_config('app.token_hash', %s, true)",
                         (str(shop.id), sha256(shop.token.encode()).hexdigest()))
            conn.execute("INSERT INTO ledger_drafts (shop_id,id,text,actor_id) VALUES (%s,%s,'Entry',%s)",
                         (shop.id, draft, shop.actor))
            conn.execute("""INSERT INTO ledger_revisions (shop_id,draft_id,version,payload,actor_id)
                            VALUES (%s,%s,1,'{}',%s)""", (shop.id, draft, shop.actor))
            conn.execute("""INSERT INTO ledger_events
                            (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,kind,
                             total_paisa,paid_paisa,due_paisa)
                            VALUES (%s,%s,%s,1,'k','test',%s,%s,0,0,0)""", (shop.id, uuid4(), draft, shop.actor, kind))
    assert snapshot(shop) == before


def test_the_reader_and_other_shops_cannot_call_the_new_functions(shop, new_shop):
    other = new_shop()
    with session(shop.token, readonly=True) as (conn, _, _):
        for call in ("qwiklog_dependents(%s, %s, NULL)", "qwiklog_is_standing(%s, %s)"):
            with pytest.raises(errors.InsufficientPrivilege):
                with conn.transaction():
                    conn.execute(f"SELECT * FROM {call}", (shop.id, shop.sale))
    # The writer may ask about its own events; another shop's events are invisible to it.
    with session(shop.token) as (conn, _, _):
        assert conn.execute("SELECT count(*) AS n FROM qwiklog_dependents(%s, %s, NULL)",
                            (shop.id, shop.opening)).fetchone()["n"] == 1
    with session(other.token) as (conn, _, _):
        assert conn.execute("SELECT count(*) AS n FROM qwiklog_dependents(%s, %s, NULL)",
                            (shop.id, shop.opening)).fetchone()["n"] == 0


# ---- seeding ----------------------------------------------------------------------------------------------

def test_seeding_opens_the_shop_once_and_creating_a_shop_posts_nothing(disposable_database, monkeypatch):
    token, shop_id, actor = uuid4().hex, uuid4(), uuid4()
    monkeypatch.setenv("QWIKLOG_DEMO_TOKEN", token)
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        seed(conn, shop_id, actor, "Seeded")
        seed(conn, shop_id, actor, "Seeded")
        created, _ = create_shop(conn, "Empty")
    with session(token) as (conn, _, _):
        events = conn.execute("SELECT kind, total_paisa, actor_id, payload_hash FROM ledger_events").fetchall()
        assert events == [{"kind": "opening", "total_paisa": 100000, "actor_id": actor,
                           "payload_hash": "migration-009"}]
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        assert conn.execute("SELECT count(*) FROM ledger_events WHERE shop_id = %s", (created,)).fetchone()[0] == 0
