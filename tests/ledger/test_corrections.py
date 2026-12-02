"""Corrections: a reversal that undoes an entry exactly, and a replacement that is posted with it.

The shop starts with PKR 1,000 (100,000 paisa) in cash and one product, milk. Every kind is built, reversed
and replaced; the books after a reversal must be what they were before the entry."""

import os
from dataclasses import dataclass
from datetime import date
from uuid import uuid4

import psycopg
import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import (
    confirm, create_correction, create_settlement, edit_draft, edit_entry, edit_settlement, party_statement,
    receipt_detail, reports,
)
from qwiklog.platform.catalog import add_party, add_product
from qwiklog.platform.db import session
from qwiklog.platform.manage import create_shop
from test_posting import balances, concurrent_confirmations, draft, invoice, line, post
from test_returns import header, product, sales_return, supplier_return, take

ZERO_ACTOR = "00000000-0000-0000-0000-000000000000"
REASON = "Entered wrongly"


def approve(shop, review, key=None, replacement=None):
    """Approve a card. A reversal may carry the replacement card that is posted with it."""
    named = replacement and {"draft_id": replacement.get("id", replacement.get("draft_id")),
                             "version": replacement["version"]}
    with shop.session() as (conn, shop_id, actor_id):
        return confirm(conn, shop_id, actor_id, review["id"], review["version"], key or str(uuid4()), named)


def correct(shop, event_id, reason=REASON, replace=False):
    with shop.session() as (conn, shop_id, actor):
        return create_correction(conn, shop_id, actor, event_id, reason, replace)


def reverse(shop, event_id):
    """Reverse an entry alone, with no replacement. Returns the receipt of the reversal."""
    return approve(shop, correct(shop, event_id)["reversal"])


def settle(shop, party, amount, tender="cash"):
    with shop.session() as (conn, shop_id, actor):
        shown = create_settlement(conn, shop_id, actor, {"party_id": party, "amount_paisa": amount, "tender": tender})
    assert shown["issues"] == [], shown["issues"]
    return approve(shop, shown)["event_id"]


def snap(shop):
    """What the books say: tenders, balances, stock, and what each party owes or is owed."""
    stats = balances(shop)
    with shop.session() as (conn, shop_id, _):
        parties = [party_statement(conn, shop_id, party)["balance_paisa"] for party in (shop.customer_id, shop.supplier_id)]
        total = reports.trial_balance(conn, shop_id)["total_paisa"]
    assert total == 0
    keys = ("cash_paisa", "bank_paisa", "wallet_paisa", "inventory_paisa", "receivable_paisa", "payable_paisa",
            "net_sales_paisa", "cogs_paisa")
    return {**{key: stats[key] for key in keys}, "parties": parties,
            "stock": sorted((row["name"], row["quantity"]) for row in stats["stock"])}


def events_of(shop, kind=None):
    with shop.session() as (conn, _, _):
        return [str(row["id"]) for row in conn.execute(
            "SELECT id FROM ledger_events WHERE %s::text IS NULL OR kind = %s ORDER BY posting_seq", (kind, kind))]


def today(shop):
    with shop.session() as (conn, _, _):
        return conn.execute("SELECT (statement_timestamp() AT TIME ZONE 'Asia/Karachi')::date::text AS day").fetchone()["day"]


# ---- one builder per kind: it posts what the kind needs and returns (the entry to correct, the books before it)

def build_sale(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    before = snap(shop)
    return post(shop, invoice("sale", [line(shop.product_id, 4, 15000)], 20000, party=shop.customer_id))["event_id"], before


def build_purchase(shop):
    before = snap(shop)
    return post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 50000, party=shop.supplier_id))["event_id"], before


def build_customer_receipt(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    post(shop, invoice("sale", [line(shop.product_id, 4, 15000)], 20000, party=shop.customer_id))
    before = snap(shop)
    return settle(shop, shop.customer_id, 30000), before


def build_supplier_payment(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 0, party=shop.supplier_id))
    before = snap(shop)
    return settle(shop, shop.supplier_id, 60000), before


def build_opening_stock(shop):
    rice = product(shop, "Rice")
    before = snap(shop)
    entry = {"kind": "opening", "stock": [{"product_id": rice, "quantity": "5", "cost_paisa": 20000}],
             "tenders": [{"tender": "bank", "amount_paisa": 30000}]}
    return take(shop, entry)["event_id"], before


def build_opening_debt(shop):
    before = snap(shop)
    return take(shop, {"kind": "opening", "party_id": shop.customer_id, "amount_paisa": 25000})["event_id"], before


def build_expense(shop):
    before = snap(shop)
    entry = {"kind": "expense", "category": "cleaning", "amount_paisa": 4000,
             "payments": [{"tender": "cash", "amount_paisa": 4000}]}
    return take(shop, entry)["event_id"], before


def build_sales_return(shop):
    sale, _ = build_sale(shop)
    before = snap(shop)
    return take(shop, sales_return(sale, (1, 2, "resalable")))["event_id"], before


def build_purchase_return(shop):
    bill = post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 0, party=shop.supplier_id))["event_id"]
    before = snap(shop)
    return take(shop, supplier_return(bill, (1, 2, 20000)))["event_id"], before


def build_stock_count(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    before = snap(shop)
    entry = {"kind": "stock_count", "reason": "Shelf count", "lines": [{"product_id": shop.product_id,
                                                                        "counted_quantity": "8"}]}
    return take(shop, entry)["event_id"], before


# builder, what the owner changes on the replacement card, and the total the replacement then has
KINDS = {
    "sale": (build_sale, lambda p: {**p, "lines": [{**p["lines"][0], "quantity": "3"}], "paid_paisa": 45000}, 45000),
    "purchase": (build_purchase, lambda p: {**p, "paid_paisa": 100000}, 100000),
    "customer_receipt": (build_customer_receipt, lambda p: {**p, "amount_paisa": 10000}, 10000),
    "supplier_payment": (build_supplier_payment, lambda p: {**p, "amount_paisa": 20000}, 20000),
    "opening_stock": (build_opening_stock, lambda p: {**p, "tenders": [{"tender": "bank", "amount_paisa": 10000}]},
                      30000),
    "opening_debt": (build_opening_debt, lambda p: {**p, "amount_paisa": 5000}, 5000),
    "expense": (build_expense, lambda p: {**p, "amount_paisa": 3000, "payments": [{"tender": "cash",
                                                                                   "amount_paisa": 3000}]}, 3000),
    "sales_return": (build_sales_return, lambda p: {**p, "lines": [{**p["lines"][0], "quantity": "1"}]}, 15000),
    "purchase_return": (build_purchase_return,
                        lambda p: {**p, "lines": [{**p["lines"][0], "quantity": "1", "credit_paisa": 10000}]}, 10000),
    "stock_count": (build_stock_count, lambda p: {**p, "lines": [{**p["lines"][0], "counted_quantity": "9"}]}, 10000),
}


def edit_card(shop, replacement, change):
    """Edit a replacement in its usual card, whatever its kind."""
    with shop.session() as (conn, shop_id, actor):
        if "payload" in replacement:
            return edit_draft(conn, shop_id, actor, replacement["id"], replacement["version"],
                              change(replacement["payload"]))
        if replacement["kind"] in ("customer_receipt", "supplier_payment"):
            body = {key: replacement[key] for key in ("party_id", "amount_paisa", "invoice_id", "tender")}
            return edit_settlement(conn, shop_id, actor, replacement["id"], replacement["version"], change(body))
        return edit_entry(conn, shop_id, actor, replacement["id"], replacement["version"], change(replacement["input"]))


# ---- reverse each kind ------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", KINDS)
def test_reversing_an_entry_gives_back_the_books_as_they_were(shop, kind):
    target, before = KINDS[kind][0](shop)
    changed = snap(shop)
    assert changed != before
    shown = correct(shop, target)
    assert shown["replacement"] is None and shown["reversal"]["issues"] == [], shown["reversal"]["issues"]
    assert shown["reversal"]["kind"] == "reversal" and shown["reversal"]["effects"]["dependents"] == []
    assert snap(shop) == changed                                   # a preview moves nothing
    receipt = approve(shop, shown["reversal"])
    assert snap(shop) == before
    with shop.session() as (conn, shop_id, _):
        original, reversal = receipt_detail(conn, shop_id, target), receipt_detail(conn, shop_id, receipt["event_id"])
    assert original["reversed_by"] == receipt["event_id"] and original["returnable"] == []
    assert reversal["kind"] == "reversal" and reversal["original_event_id"] == target and reversal["reason"] == REASON
    assert reversal["total_paisa"] == original["total_paisa"]
    assert sorted((row["account"], -row["delta_paisa"], row["category"]) for row in reversal["journal"]) == sorted(
        (row["account"], row["delta_paisa"], row["category"]) for row in original["journal"])


def test_a_reversal_is_the_exact_inverse_of_a_sale_with_its_credit(shop):
    sale, _ = build_sale(shop)
    receipt = reverse(shop, sale)
    with shop.session() as (conn, _, _):
        rows = conn.execute(
            """SELECT l.line_no, l.original_line_no, l.quantity, l.stock_delta, l.stock_value_delta_paisa,
                      o.quantity AS was, o.stock_delta AS was_delta, o.stock_value_delta_paisa AS was_value
               FROM ledger_lines l JOIN ledger_lines o ON o.event_id = %s AND o.line_no = l.original_line_no
               WHERE l.event_id = %s""", (sale, receipt["event_id"])).fetchall()
        allocations = conn.execute("SELECT invoice_id::text AS invoice, amount_paisa FROM ledger_allocations "
                                   "WHERE event_id = %s", (receipt["event_id"],)).fetchall()
        head = conn.execute("SELECT total_paisa, paid_paisa, due_paisa, credit_paisa, party_id::text AS party "
                            "FROM ledger_events WHERE id = %s", (receipt["event_id"],)).fetchone()
    assert [(r["quantity"], r["stock_delta"], r["stock_value_delta_paisa"]) for r in rows] == [
        (r["was"], -r["was_delta"], -r["was_value"]) for r in rows] and len(rows) == 1
    assert allocations == [{"invoice": sale, "amount_paisa": 40000}]         # the open 40,000 is closed
    assert head == {"total_paisa": 60000, "paid_paisa": 0, "due_paisa": 0, "credit_paisa": 0, "party": shop.customer_id}


# ---- reverse and replace each kind ----------------------------------------------------------------------

@pytest.mark.parametrize("kind", KINDS)
def test_reverse_and_replace_without_a_change_posts_the_same_books_again(shop, kind):
    target, _ = KINDS[kind][0](shop)
    after = snap(shop)
    shown = correct(shop, target, replace=True)
    assert shown["reversal"]["issues"] == [] and shown["replacement"]["issues"] == []
    assert snap(shop) == after
    receipt = approve(shop, shown["reversal"], replacement=shown["replacement"])
    assert snap(shop) == after
    replacement = receipt["replacement"]
    assert events_of(shop)[-3:] == [target, receipt["event_id"], replacement["event_id"]]
    with shop.session() as (conn, shop_id, _):
        was, now = receipt_detail(conn, shop_id, target), receipt_detail(conn, shop_id, replacement["event_id"])
        marked = conn.execute("SELECT replaces_event_id::text AS replaces FROM ledger_drafts WHERE id = %s",
                              (shown["replacement"]["id"],)).fetchone()
    assert (was["reversed_by"], was["replaced_by"]) == (receipt["event_id"], replacement["event_id"])
    assert now["replaces_event_id"] == target and marked["replaces"] == target
    assert now["kind"] == was["kind"] and now["total_paisa"] == was["total_paisa"]


@pytest.mark.parametrize("kind", KINDS)
def test_reverse_and_replace_with_the_card_edited(shop, kind):
    build, change, total = KINDS[kind]
    target, before = build(shop)
    after = snap(shop)
    shown = correct(shop, target, replace=True)
    edited = edit_card(shop, shown["replacement"], change)
    assert edited["issues"] == [], edited["issues"]
    receipt = approve(shop, shown["reversal"], replacement=edited)
    assert header(shop, receipt["replacement"])["total_paisa"] == total
    assert snap(shop) not in (before, after)
    assert events_of(shop)[-3:] == [target, receipt["event_id"], receipt["replacement"]["event_id"]]


def test_a_replacement_card_is_previewed_as_if_the_reversal_had_posted(shop):
    """Two bottles bought, two sold: the stock is nil. The replacement sale of two is fine only because the
    reversal gives them back, and its card shows two bottles before and none after."""
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 2, 10000)], 20000))
    sale = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    before = snap(shop)
    with shop.session() as (conn, shop_id, actor):
        shown = create_correction(conn, shop_id, actor, sale, REASON, True)
        # The outer transaction is usable and holds no reversal: only the two drafts were kept.
        assert conn.execute("SELECT count(*) AS n FROM ledger_events WHERE kind = 'reversal'").fetchone()["n"] == 0
        assert conn.execute("SELECT count(*) AS n FROM ledger_drafts WHERE status = 'draft'").fetchone()["n"] == 2
    card = shown["replacement"]
    assert card["issues"] == [] and [(s["before"], s["change"], s["after"]) for s in card["effects"]["stock"]] == [
        ("2", "-2", "0")]
    assert snap(shop) == before and events_of(shop, "reversal") == []
    edited = edit_card(shop, card, lambda p: {**p, "lines": [{**p["lines"][0], "quantity": "3"}]})
    assert any("exceeds the quantity currently in stock" in issue for issue in edited["issues"])
    with pytest.raises(Problem) as refused:
        approve(shop, shown["reversal"], replacement=edited)
    assert refused.value.status == 422 and snap(shop) == before


def test_a_replacement_card_for_an_expense_shows_the_cash_the_reversal_returns(shop):
    """The books have 1,000 and the expense took 400 of it. A replacement of 900 needs the 400 back."""
    expense = take(shop, {"kind": "expense", "category": "rent", "amount_paisa": 40000,
                          "payments": [{"tender": "cash", "amount_paisa": 40000}]})["event_id"]
    shown = correct(shop, expense, replace=True)
    nine = edit_card(shop, shown["replacement"], lambda p: {**p, "amount_paisa": 90000, "payments": [
        {"tender": "cash", "amount_paisa": 90000}]})
    assert nine["issues"] == [] and nine["effects"]["tenders"] == [
        {"tender": "cash", "before": 100000, "change": -90000, "after": 10000}]
    approve(shop, shown["reversal"], replacement=nine)
    assert snap(shop)["cash_paisa"] == 10000


# ---- dependents ---------------------------------------------------------------------------------------------

def test_dependents_are_listed_refused_then_allowed_once_corrected_newest_first(shop):
    milk = shop.product_id
    purchase = post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))["event_id"]
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 20000, party=shop.customer_id))["event_id"]
    receipt = settle(shop, shop.customer_id, 40000)
    start = snap(shop)

    shown = correct(shop, purchase)["reversal"]
    assert [(d["event_id"], d["kind"]) for d in shown["effects"]["dependents"]] == [(sale, "sale")]
    assert shown["effects"]["dependents"][0]["business_date"] == today(shop)
    assert any("sale" in issue and "depend" in issue for issue in shown["issues"])
    with pytest.raises(Problem) as refused:
        approve(shop, shown)
    assert refused.value.status == 422 and "depend" in refused.value.message and "sale" in refused.value.message
    shown = correct(shop, sale)["reversal"]
    assert [(d["event_id"], d["kind"]) for d in shown["effects"]["dependents"]] == [(receipt, "customer_receipt")]
    assert shown["issues"] and snap(shop) == start

    reverse(shop, receipt)                                          # newest first
    assert correct(shop, sale)["reversal"]["effects"]["dependents"] == []
    shown = correct(shop, purchase)["reversal"]                     # a reversed entry no longer stands in the way
    assert [d["event_id"] for d in shown["effects"]["dependents"]] == [sale]
    reverse(shop, sale)
    assert correct(shop, purchase)["reversal"]["effects"]["dependents"] == []
    reverse(shop, purchase)
    now = snap(shop)
    assert (now["cash_paisa"], now["inventory_paisa"], now["receivable_paisa"], now["net_sales_paisa"]) == (100000, 0, 0, 0)


def test_the_effects_name_every_dependent_with_its_date(shop):
    milk = shop.product_id
    purchase = post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))["event_id"]
    first = post(shop, invoice("sale", [line(milk, 1, 15000)], 15000))["event_id"]
    second = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    dependents = correct(shop, purchase)["reversal"]["effects"]["dependents"]
    assert [(d["event_id"], d["kind"]) for d in dependents] == [(second, "sale"), (first, "sale")]   # newest first
    assert all(d["business_date"] == today(shop) for d in dependents)


def test_a_later_return_against_a_sale_depends_on_it_and_on_its_purchase_product(shop):
    sale, _ = build_sale(shop)
    returned = take(shop, sales_return(sale, (1, 2, "resalable")))["event_id"]
    assert [d["event_id"] for d in correct(shop, sale)["reversal"]["effects"]["dependents"]] == [returned]
    reverse(shop, returned)
    reverse(shop, sale)


def test_a_fully_settled_sale_is_reversed_after_its_receipt(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 0, party=shop.customer_id))["event_id"]
    receipt = settle(shop, shop.customer_id, 60000)
    with shop.session() as (conn, shop_id, _):
        assert party_statement(conn, shop_id, shop.customer_id)["entries"][0]["outstanding_paisa"] == 0
    shown = correct(shop, sale)["reversal"]
    assert [d["event_id"] for d in shown["effects"]["dependents"]] == [receipt] and shown["issues"]
    reverse(shop, receipt)                                          # the 60,000 is owed again
    with shop.session() as (conn, shop_id, _):
        statement = party_statement(conn, shop_id, shop.customer_id)
    assert statement["balance_paisa"] == 60000 and statement["entries"][0]["outstanding_paisa"] == 60000
    reverse(shop, sale)
    with shop.session() as (conn, shop_id, _):
        statement = party_statement(conn, shop_id, shop.customer_id)
        sale_row = next(entry for entry in statement["entries"] if entry["event_id"] == sale)
    assert statement["balance_paisa"] == 0 and sale_row["outstanding_paisa"] == 0
    assert snap(shop)["cash_paisa"] == 0


def test_a_sale_paid_in_full_has_nothing_to_close_and_reverses_alone(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 60000))["event_id"]
    receipt = reverse(shop, sale)
    with shop.session() as (conn, _, _):
        assert conn.execute("SELECT count(*) AS n FROM ledger_allocations WHERE event_id = %s",
                            (receipt["event_id"],)).fetchone()["n"] == 0
    assert snap(shop)["cash_paisa"] == 0 and snap(shop)["net_sales_paisa"] == 0


# ---- what a correction refuses -----------------------------------------------------------------------------

def test_a_reversal_cannot_be_reversed_and_an_entry_is_reversed_once(shop):
    target, _ = build_expense(shop)
    first = correct(shop, target)
    again = correct(shop, target)                                    # both previewed before either posts
    receipt = approve(shop, first["reversal"])
    with pytest.raises(Problem) as twice:
        approve(shop, again["reversal"])
    assert twice.value.status == 422 and "already reversed" in twice.value.message
    for event in (target, receipt["event_id"]):
        shown = correct(shop, event)["reversal"]
        assert shown["issues"] and shown["total_paisa"] is None
        with pytest.raises(Problem) as refused:
            approve(shop, shown)
        assert refused.value.status == 422
    assert "reversal cannot be reversed" in correct(shop, receipt["event_id"])["reversal"]["issues"][0]
    assert len(events_of(shop, "reversal")) == 1


def test_a_reversal_needs_a_reason(shop):
    target, _ = build_expense(shop)
    for reason in ("", "   "):
        shown = correct(shop, target, reason)["reversal"]
        assert shown["issues"] == ["Give the reason for the correction."]
        with pytest.raises(Problem) as refused:
            approve(shop, shown)
        assert refused.value.status == 422
    with pytest.raises(Problem) as long:
        correct(shop, target, "x" * 501)
    assert long.value.status == 422


def test_an_unknown_or_foreign_event_is_not_found(shop, new_shop):
    other = new_shop()
    foreign, _ = build_expense(other)
    for event in (str(uuid4()), "not-an-id", foreign):
        with pytest.raises(Problem) as missing:
            correct(shop, event)
        assert missing.value.status == 404


def test_a_reversal_that_would_take_a_tender_below_zero_is_refused(shop):
    """The customer paid 300 into cash and the shop paid 300 to its supplier. Taking the receipt back would
    leave the cash 300 short, though nothing later touches the same documents."""
    milk, tea = shop.product_id, product(shop, "Tea")
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    post(shop, invoice("sale", [line(milk, 2, 15000)], 0, party=shop.customer_id))
    receipt = settle(shop, shop.customer_id, 30000)
    post(shop, invoice("purchase", [line(tea, 3, 10000)], 0, party=shop.supplier_id))
    settle(shop, shop.supplier_id, 30000)
    assert snap(shop)["cash_paisa"] == 0
    shown = correct(shop, receipt)["reversal"]
    assert shown["effects"]["dependents"] == []
    assert shown["issues"] == ["Reversing this entry would take the cash below zero: 0 paisa is available."] \
        and shown["effects"]["tenders"] == [{"tender": "cash", "before": 0, "change": -30000, "after": -30000}]
    before = snap(shop)
    with pytest.raises(Problem) as refused:
        approve(shop, shown)
    assert refused.value.status == 422 and snap(shop) == before


def test_stock_that_the_reversal_would_remove_but_a_later_sale_used_is_refused_with_the_sale(shop):
    milk = shop.product_id
    purchase = post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))["event_id"]
    post(shop, invoice("sale", [line(milk, 8, 15000)], 120000))
    shown = correct(shop, purchase)["reversal"]
    assert any("below zero" in issue and "Full Cream Milk" in issue for issue in shown["issues"])
    assert any("depend" in issue for issue in shown["issues"])


# ---- a migrated opening entry ----------------------------------------------------------------------------

@dataclass
class Migrated:
    token: str
    product_id: str
    customer_id: str
    supplier_id: str

    def session(self, *, readonly=False):
        return session(self.token, readonly=readonly)


@pytest.fixture
def migrated(disposable_database):
    """A shop opened the way migration 009 opens an existing one: all-zero actor, sequence 0, hash marker."""
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop_id, token = create_shop(conn, "Migrated shop")
        opening = conn.execute(
            "SELECT public.qwiklog_post_opening_cash(%s::uuid, %s::uuid, 50000::bigint, %s::date, 0::bigint)",
            (shop_id, ZERO_ACTOR, date(2026, 11, 1))).fetchone()[0]
    with session(token) as (conn, shop_id, _):
        milk = add_product(conn, shop_id, {"name": "Milk", "unit": "bottle", "sale_price_paisa": 15000, "aliases": []})
        aslam = add_party(conn, shop_id, {"name": "Aslam", "role": "customer", "aliases": []})
        noor = add_party(conn, shop_id, {"name": "Noor", "role": "supplier", "aliases": []})
    return Migrated(token, str(milk["id"]), str(aslam["id"]), str(noor["id"])), str(opening)


def test_a_migrated_opening_entry_can_be_reversed_and_replaced(migrated):
    shop, opening = migrated
    with shop.session() as (conn, _, _):
        head = conn.execute("SELECT actor_id::text AS actor, posting_seq, payload_hash FROM ledger_events "
                            "WHERE id = %s", (opening,)).fetchone()
    assert head == {"actor": ZERO_ACTOR, "posting_seq": 0, "payload_hash": "migration-009"}
    assert snap(shop)["cash_paisa"] == 50000
    shown = correct(shop, opening, replace=True)
    assert shown["reversal"]["issues"] == [] and shown["replacement"]["issues"] == []
    assert shown["replacement"]["input"]["tenders"] == [{"tender": "cash", "amount_paisa": 50000}]
    edited = edit_card(shop, shown["replacement"], lambda p: {**p, "tenders": [{"tender": "cash",
                                                                             "amount_paisa": 40000}]})
    assert edited["issues"] == [] and edited["effects"]["tenders"] == [
        {"tender": "cash", "before": 0, "change": 40000, "after": 40000}]
    receipt = approve(shop, shown["reversal"], replacement=edited)
    assert snap(shop)["cash_paisa"] == 40000
    with shop.session() as (conn, shop_id, _):
        assert receipt_detail(conn, shop_id, opening)["replaced_by"] == receipt["replacement"]["event_id"]


def test_a_migrated_opening_entry_whose_cash_was_spent_is_refused(migrated):
    shop, opening = migrated
    post(shop, invoice("purchase", [line(shop.product_id, 5, 10000)], 50000))
    shown = correct(shop, opening)["reversal"]
    assert shown["issues"] == ["Reversing this entry would take the cash below zero: 0 paisa is available."]
    with pytest.raises(Problem) as refused:
        approve(shop, shown)
    assert refused.value.status == 422


# ---- the two-part confirmation ----------------------------------------------------------------------------

def test_a_replacement_cannot_be_confirmed_alone(shop):
    target, _ = build_expense(shop)
    shown = correct(shop, target, replace=True)
    before = snap(shop)
    with pytest.raises(Problem) as alone:
        approve(shop, shown["replacement"])
    assert alone.value.status == 409
    assert snap(shop) == before and events_of(shop, "reversal") == []
    approve(shop, shown["reversal"], replacement=shown["replacement"])       # together, it posts


def test_a_replacement_of_another_entry_is_refused(shop):
    first, _ = build_expense(shop)
    second = take(shop, {"kind": "expense", "category": "rent", "amount_paisa": 1000,
                         "payments": [{"tender": "cash", "amount_paisa": 1000}]})["event_id"]
    mine, theirs = correct(shop, first), correct(shop, second, replace=True)
    before = snap(shop)
    with pytest.raises(Problem) as wrong:
        approve(shop, mine["reversal"], replacement=theirs["replacement"])
    assert wrong.value.status == 409 and snap(shop) == before
    plain = draft(shop, invoice("purchase", [line(shop.product_id, 1, 1000)], 1000))
    with pytest.raises(Problem) as ordinary:                                 # not a replacement at all
        approve(shop, mine["reversal"], replacement=plain)
    assert ordinary.value.status == 409
    with pytest.raises(Problem) as bare:                                     # a replacement goes with a reversal
        approve(shop, plain, replacement=theirs["replacement"])
    assert bare.value.status == 409 and snap(shop) == before


def test_a_replacement_must_be_the_same_kind_of_entry(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    purchase = post(shop, invoice("purchase", [line(milk, 5, 10000)], 0, party=shop.supplier_id))["event_id"]
    shown = correct(shop, purchase, replace=True)
    flipped = edit_card(shop, shown["replacement"], lambda p: {
        **p, "kind": "sale", "party_id": None, "lines": [{**p["lines"][0], "quantity": "1", "unit_price_paisa": 15000}],
        "paid_paisa": 15000})
    assert flipped["issues"] == []
    before = snap(shop)
    with pytest.raises(Problem) as refused:
        approve(shop, shown["reversal"], replacement=flipped)
    assert refused.value.status == 422 and "same kind" in refused.value.message
    assert snap(shop) == before and events_of(shop, "reversal") == []


def test_a_stale_reversal_or_replacement_version_is_refused_and_posts_nothing(shop):
    target, _ = build_expense(shop)
    shown = correct(shop, target, replace=True)
    before = snap(shop)
    edited = edit_card(shop, shown["replacement"], lambda p: {**p, "amount_paisa": 3000, "payments": [
        {"tender": "cash", "amount_paisa": 3000}]})
    assert edited["version"] == 2
    with pytest.raises(Problem) as stale:                                    # the card was edited since
        approve(shop, shown["reversal"], replacement=shown["replacement"])
    assert stale.value.status == 409
    with pytest.raises(Problem) as ahead:                                    # a version that does not exist yet
        approve(shop, {**shown["reversal"], "version": 2}, replacement=edited)
    assert ahead.value.status == 409
    with pytest.raises(Problem) as zero:
        approve(shop, shown["reversal"], replacement={"id": edited["id"], "version": 0})
    assert zero.value.status == 422
    assert snap(shop) == before and events_of(shop, "reversal") == []
    approve(shop, shown["reversal"], replacement=edited)
    assert snap(shop)["cash_paisa"] == 100000 - 3000


def test_replay_lost_response_and_another_replacement(shop):
    target, _ = build_expense(shop)
    shown = correct(shop, target, replace=True)
    other = correct(shop, target, replace=True)
    key = str(uuid4())
    receipt = approve(shop, shown["reversal"], key, replacement=shown["replacement"])
    assert set(receipt) == {"event_id", "draft_id", "total_paisa", "due_paisa", "replacement"}
    assert set(receipt["replacement"]) == {"event_id", "draft_id", "total_paisa", "due_paisa"}
    settled = snap(shop)
    events = events_of(shop)
    assert approve(shop, shown["reversal"], key, replacement=shown["replacement"]) == receipt   # the lost response
    assert snap(shop) == settled and events_of(shop) == events
    for different in (other["replacement"], None):                           # another replacement, or none
        with pytest.raises(Problem) as conflict:
            approve(shop, shown["reversal"], key, replacement=different)
        assert conflict.value.status == 409
    with pytest.raises(Problem) as other_draft:                              # another draft or version
        approve(shop, other["reversal"], key, replacement=other["replacement"])
    assert other_draft.value.status == 409
    with pytest.raises(Problem) as other_version:
        approve(shop, {**shown["reversal"], "version": 2}, key, replacement=shown["replacement"])
    assert other_version.value.status == 409
    assert snap(shop) == settled and events_of(shop) == events


def test_replay_of_a_reversal_without_a_replacement_and_a_replacement_added_later(shop):
    target, _ = build_expense(shop)
    shown = correct(shop, target, replace=True)
    key = str(uuid4())
    receipt = approve(shop, shown["reversal"], key)
    assert "replacement" not in receipt and approve(shop, shown["reversal"], key) == receipt
    with pytest.raises(Problem) as added:
        approve(shop, shown["reversal"], key, replacement=shown["replacement"])
    assert added.value.status == 409
    assert len(events_of(shop, "reversal")) == 1 and snap(shop)["cash_paisa"] == 100000


def test_a_replacement_that_fails_leaves_no_reversal_either(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 60000))["event_id"]
    shown = correct(shop, sale, replace=True)
    too_many = edit_card(shop, shown["replacement"], lambda p: {**p, "lines": [{**p["lines"][0], "quantity": "11"}],
                                                                "paid_paisa": 165000})
    assert any("exceeds the quantity currently in stock" in issue for issue in too_many["issues"])
    before = snap(shop)
    with pytest.raises(Problem) as refused:
        approve(shop, shown["reversal"], replacement=too_many)
    assert refused.value.status == 422
    assert snap(shop) == before and events_of(shop, "reversal") == []
    with shop.session() as (conn, _, _):                                     # both drafts are still open
        assert [row["status"] for row in conn.execute(
            "SELECT status FROM ledger_drafts WHERE id = ANY(%s::uuid[])",
            ([shown["reversal"]["id"], shown["replacement"]["id"]],))] == ["draft", "draft"]


def test_a_replacement_that_fails_only_at_confirmation_leaves_no_reversal_either(shop):
    """The card was right when it was made. Cash then went out on something that does not depend on the
    expense, so the replacement no longer fits and the reversal that came before it is undone."""
    target, _ = build_expense(shop)                                          # 40 of the 1,000
    shown = correct(shop, target, replace=True)
    big = edit_card(shop, shown["replacement"], lambda p: {**p, "amount_paisa": 100000, "payments": [
        {"tender": "cash", "amount_paisa": 100000}]})
    assert big["issues"] == []
    tea = product(shop, "Tea")
    post(shop, invoice("purchase", [line(tea, 1, 10000)], 10000))
    before = snap(shop)
    with pytest.raises(Problem) as refused:
        approve(shop, shown["reversal"], replacement=big)
    assert refused.value.status == 409 and snap(shop) == before and events_of(shop, "reversal") == []


def test_two_corrections_of_one_event_at_once_one_wins(shop):
    target, before = build_expense(shop)
    first, second = correct(shop, target)["reversal"], correct(shop, target)["reversal"]
    results = concurrent_confirmations(shop, [first, second], [str(uuid4()), str(uuid4())])
    problems = [result for result in results if isinstance(result, Problem)]
    assert len(problems) == 1 and problems[0].status in (409, 422)
    assert len([result for result in results if isinstance(result, dict)]) == 1
    assert snap(shop) == before and len(events_of(shop, "reversal")) == 1


@pytest.mark.parametrize("replacement, status", [
    ("not an object", 422), ({"draft_id": str(uuid4())}, 422), ({"draft_id": str(uuid4()), "version": 0}, 422),
    ({"draft_id": str(uuid4()), "version": "1"}, 422), ({"draft_id": "nope", "version": 1}, 404),
    ({"draft_id": str(uuid4()), "version": 1}, 404), ({"draft_id": str(uuid4()), "version": 1, "x": 1}, 422)])
def test_the_replacement_must_name_a_draft_and_a_version(shop, replacement, status):
    target, _ = build_expense(shop)
    shown = correct(shop, target)["reversal"]
    with shop.session() as (conn, shop_id, actor):
        with pytest.raises(Problem) as refused:
            confirm(conn, shop_id, actor, shown["id"], shown["version"], str(uuid4()), replacement)
    assert refused.value.status == status and events_of(shop, "reversal") == []


def test_a_key_too_long_to_carry_the_replacement_suffix_is_refused(shop):
    target, _ = build_expense(shop)
    shown = correct(shop, target, replace=True)
    with pytest.raises(Problem) as refused:
        approve(shop, shown["reversal"], "k" * 195, replacement=shown["replacement"])
    assert refused.value.status == 422 and events_of(shop, "reversal") == []


def test_a_key_that_ends_like_a_replacement_key_is_refused(shop):
    # P8 finding F1: such a key could collide with the key a replacement is posted under (a 500, not a refusal).
    target, _ = build_expense(shop)
    shown = correct(shop, target)
    with pytest.raises(Problem) as refused:
        approve(shop, shown["reversal"], "K1:replacement")
    assert refused.value.status == 422 and events_of(shop, "reversal") == []
