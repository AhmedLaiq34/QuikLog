"""Expenses: a fixed list of categories, paid from one or more tenders the shop really holds."""

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_entry, receipt_detail
from test_entries import new_entry
from test_posting import approve, balances, invoice, line, post

CATEGORIES = ("rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other")


def expense(amount, *payments, category="rent", **fields):
    paid = payments or (("cash", amount),)
    return {"kind": "expense", "category": category, "amount_paisa": amount,
            "payments": [{"tender": tender, "amount_paisa": paid_amount} for tender, paid_amount in paid], **fields}


def detail(shop, receipt):
    with shop.session() as (conn, shop_id, _):
        return receipt_detail(conn, shop_id, receipt["event_id"])


def opened(shop, *tenders):
    approve(shop, new_entry(shop, {"kind": "opening", "tenders": [
        {"tender": tender, "amount_paisa": amount} for tender, amount in tenders]}))


def refused(shop, review, status):
    before = balances(shop)
    with pytest.raises(Problem) as problem:
        approve(shop, review)
    assert problem.value.status == status
    assert balances(shop) == before


def test_a_cash_expense_posts_to_its_category_and_the_card_shows_the_cash(shop):
    review = new_entry(shop, expense(30000, category="cleaning"))
    assert review["issues"] == [] and review["total_paisa"] == 30000
    assert review["effects"] == {
        "stock": [], "tenders": [{"tender": "cash", "before": 100000, "change": -30000, "after": 70000}],
        "party": None, "credit_paisa": 0, "refund_paisa": 0, "dependents": []}
    receipt = approve(shop, review)
    assert (receipt["total_paisa"], receipt["due_paisa"]) == (30000, 0)
    assert balances(shop)["cash_paisa"] == 70000
    record = detail(shop, receipt)
    assert (record["kind"], record["category"], record["paid_paisa"], record["lines"]) == ("expense", "cleaning", 30000, [])
    assert [(row["account"], row["delta_paisa"], row["category"]) for row in record["journal"]] == [
        ("operating_expense", 30000, "cleaning"), ("cash", -30000, None)]


@pytest.mark.parametrize("category", CATEGORIES)
def test_every_category_on_the_list_posts(shop, category):
    entry = expense(500, category=category, **({"note": "Paid the electrician's helper"} if category == "other" else {}))
    assert detail(shop, approve(shop, new_entry(shop, entry)))["category"] == category


def test_an_expense_split_across_tenders(shop):
    opened(shop, ("bank", 40000), ("wallet", 10000))
    review = new_entry(shop, expense(45000, ("cash", 5000), ("bank", 30000), ("wallet", 10000)))
    assert review["issues"] == []
    assert review["effects"]["tenders"] == [
        {"tender": "cash", "before": 100000, "change": -5000, "after": 95000},
        {"tender": "bank", "before": 40000, "change": -30000, "after": 10000},
        {"tender": "wallet", "before": 10000, "change": -10000, "after": 0}]
    receipt = approve(shop, review)
    stats = balances(shop)
    assert (stats["cash_paisa"], stats["bank_paisa"], stats["wallet_paisa"]) == (95000, 10000, 0)
    assert detail(shop, receipt)["payments"] == [{"tender": "cash", "amount_paisa": 5000},
                                                 {"tender": "bank", "amount_paisa": 30000},
                                                 {"tender": "wallet", "amount_paisa": 10000}]


def test_not_enough_in_one_tender_blocks_approval_even_when_another_has_enough(shop):
    review = new_entry(shop, expense(5000, ("bank", 5000)))
    assert review["issues"] == ["The expense exceeds the bank available."]
    assert review["effects"]["tenders"] == []
    refused(shop, review, 422)
    opened(shop, ("bank", 4999))
    review = new_entry(shop, expense(105000, ("cash", 100000), ("bank", 5000)))
    assert review["issues"] == ["The expense exceeds the bank available."]
    refused(shop, review, 422)
    assert approve(shop, new_entry(shop, expense(104999, ("cash", 100000), ("bank", 4999))))["total_paisa"] == 104999
    assert balances(shop)["cash_paisa"] == 0


def test_the_whole_of_a_tender_can_be_spent(shop):
    approve(shop, new_entry(shop, expense(100000)))
    assert balances(shop)["cash_paisa"] == 0


def test_other_needs_a_note_and_the_note_names_the_draft(shop):
    for note in (None, "   "):
        review = new_entry(shop, expense(500, category="other", **({"note": note} if note else {})))
        assert review["issues"] == ["Add a note saying what this expense was for."]
        refused(shop, review, 422)
    review = new_entry(shop, expense(500, category="other", note="Gift for the landlord"))
    assert review["issues"] == []
    with shop.session() as (conn, shop_id, _):
        text = conn.execute("SELECT text FROM ledger_drafts WHERE id = %s", (review["id"],)).fetchone()["text"]
    assert text == "Gift for the landlord"
    assert approve(shop, review)["total_paisa"] == 500
    # Any other category needs no note, and with none the draft carries a fixed label.
    plain = new_entry(shop, expense(500))
    with shop.session() as (conn, shop_id, _):
        assert conn.execute("SELECT text FROM ledger_drafts WHERE id = %s", (plain["id"],)).fetchone()["text"] == "Expense"


@pytest.mark.parametrize("entry, message", [
    ({"kind": "expense", "category": "rent", "amount_paisa": 500}, "Choose how it was paid."),
    (expense(500, ("cash", 400)), "The payments must add up to the amount paid."),
    (expense(500, ("cash", 600)), "The payments must add up to the amount paid."),
    (expense(500, ("cash", 250), ("cash", 250)), "Each way of paying can appear only once."),
    (expense(500, ("cash", 500), ("bank", 0)), "Enter a positive whole-paisa amount for each payment."),
    (expense(500, ("cheque", 500)), "Choose cash, bank or wallet for each payment."),
    (expense(0), "Enter the amount spent."),
    ({**expense(500), "payments": []}, "The payments must add up to the amount paid."),
])
def test_an_expense_that_is_not_paid_properly_blocks_approval(shop, entry, message):
    review = new_entry(shop, entry)
    assert message in review["issues"]
    assert review["total_paisa"] is None and review["effects"]["tenders"] == []
    refused(shop, review, 422)


def test_a_category_off_the_list_is_refused(shop):
    for entry in (expense(500, category="tea"), {**expense(500), "category": None}, {**expense(500), "extra": 1},
                  {**expense(500), "amount_paisa": 5.5}, {**expense(500), "payments": [{"tender": "cash"}]}):
        with pytest.raises(Problem) as problem, shop.session() as (conn, shop_id, actor):
            create_entry(conn, shop_id, actor, entry)
        assert problem.value.status == 422, entry


def test_cash_that_goes_before_approval_makes_the_expense_stale(shop):
    review = new_entry(shop, expense(30000))
    post(shop, invoice("purchase", [line(shop.product_id, 8, 10000)], 80000))   # 20,000 of the 100,000 is left
    refused(shop, review, 409)


def test_the_reason_and_the_earlier_date_are_kept_on_the_event(shop):
    review = new_entry(shop, expense(900, reason="Found the bill late", reference_date="2026-01-05"))
    record = detail(shop, approve(shop, review))
    assert (record["reason"], record["reference_date"]) == ("Found the bill late", "2026-01-05")
    assert new_entry(shop, expense(900, reference_date="2026-01-05"))["issues"] == ["Give the reason for the earlier date."]
