"""The tool layer's rules: labels, descriptions, errors, formatting (Phase 4 step 7)."""

import re
from datetime import date
from decimal import Decimal

import psycopg
import pytest

from qwiklog.ask import format as fmt
from qwiklog.ask.labels import Session, without_labels
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import MAX_TEXT, Tools, ToolError, _cut
from qwiklog.platform.catalog import add_product
from qwiklog.platform.db import Credential
from qwiklog.text import normalize
from helpers import shop_today
from test_posting import invoice, line, post

DIGIT = re.compile(r"\d")


def tools_for(shop, today=None):
    return Tools(AskReader(shop.token), today or shop_today())


def assert_plain_descriptions(session):
    for label in session.figures.values():
        assert not DIGIT.search(without_labels(label.description)), label
    for label in session.dates.values():
        assert not DIGIT.search(without_labels(label.description)), label


def test_format():
    assert fmt.money(416000) == "Rs 4,160.00"
    assert fmt.money(-324000) == "Rs -3,240.00"
    assert fmt.money(5) == "Rs 0.05"
    assert fmt.quantity(Decimal("12.000000"), "kg") == "12 kg"
    assert fmt.quantity(Decimal("0.500"), "kg") == "0.5 kg"
    assert fmt.quantity(Decimal("100"), "bottle") == "100 bottle"
    assert fmt.quantity(Decimal("0"), "kg") == "0 kg"
    assert fmt.day(date(2026, 11, 6)) == "Fri 6 Nov 2026"
    assert fmt.span(None, date(2026, 12, 3)) == "through Thu 3 Dec 2026"
    assert fmt.span(date(2026, 11, 23), date(2026, 11, 29)) == "Mon 23 Nov to Sun 29 Nov 2026"
    assert fmt.span(date(2026, 12, 3), date(2026, 12, 3)) == "Thu 3 Dec 2026"
    assert fmt.span(date(2025, 12, 29), date(2026, 1, 4)) == "Mon 29 Dec 2025 to Sun 4 Jan 2026"


def test_normalize_is_case_unicode_and_whitespace_only():
    assert normalize("  Aslam   BHAI ") == "aslam bhai"
    assert normalize("ＡＳＬＡＭ") == "aslam"                 # full-width letters (NFKC)
    assert normalize("اسلم بھائی") == "اسلم بھائی"
    assert normalize("Aslum") != normalize("Aslam")             # no spelling rules


def test_labels_are_numbered_and_reused(shop):
    tools = tools_for(shop)
    first = tools.run("find_records", {"kind": "party", "search_words": ["Aslam"]})
    again = tools.run("find_records", {"kind": "party", "search_words": ["Aslam bhai"]})
    assert first.splitlines()[0].startswith("r1: Aslam (customer, exact match)")
    assert again.splitlines()[0].startswith("r1: Aslam")
    tools.run("find_records", {"kind": "product", "search_words": ["doodh"]})
    assert list(tools.session.refs) == ["r1", "r2"]
    tools.run("balance", {"party": "r1"})
    tools.run("stock", {"product": "r2"})
    assert list(tools.session.figures) == ["f1", "f2", "f3"]


def test_description_has_no_digit(shop):
    with shop.session() as (conn, shop_id, _):
        tea = str(add_product(conn, shop_id, {"name": "Red Tea 95 g", "unit": "pack", "sale_price_paisa": 30000,
                                              "aliases": ["laal patti 95"]})["id"])
    post(shop, invoice("purchase", [line(tea, 12, 25000)], 0, party=shop.supplier_id))
    tools = tools_for(shop)
    tools.run("find_records", {"kind": "product", "search_words": ["red tea 95 g"]})
    tools.run("find_records", {"kind": "party", "search_words": ["Aslam", "Noor"]})
    for label, ref in tools.session.refs.items():
        if ref.kind in ("customer", "supplier"):
            tools.run("balance", {"party": label})
    tools.run("stock", {})
    tools.run("stock", {"product": "r1"})
    assert tools.session.figures
    assert_plain_descriptions(tools.session)


def test_names_in_descriptions_are_braced_refs(shop):
    with shop.session() as (conn, shop_id, _):
        add_product(conn, shop_id, {"name": "Red Tea 95 g", "unit": "pack", "sale_price_paisa": 30000, "aliases": []})
    tools = tools_for(shop)
    found = tools.run("find_records", {"kind": "product", "search_words": ["Red Tea 95 g"]})
    assert found.startswith("r1: Red Tea 95 g (product, pack, exact match)")
    text = tools.run("stock", {"product": "r1"})
    assert "{r1} in stock now" in text
    assert all("Red Tea" not in f.description for f in tools.session.figures.values())


def test_unknown_ref_is_an_error_text(shop):
    tools = tools_for(shop)
    assert tools.run("balance", {"party": "r9"}) == 'Error: unknown reference "r9". Pass the r label a tool returned (such as r1), never a name.'
    tools.run("find_records", {"kind": "product", "search_words": ["milk"]})
    assert tools.run("balance", {"party": "r1"}) == "Error: r1 is a product, not a customer or supplier."
    assert tools.run("nope", {}).startswith('Error: unknown tool "nope"')
    assert tools.run("balance", {"party": "r1", "extra": 1}).startswith("Error: invalid arguments")
    assert tools.run("find_records", {"kind": "party", "search_words": []}).startswith("Error: invalid arguments")
    assert tools.run("find_records", {"kind": "party", "search_words": ["x" * 61]}).startswith(
        "Error: invalid arguments")
    assert [call["ok"] for call in tools.session.calls] == [False, True, False, False, False, False, False]
    # A kind mix-up is a refusal the model can act on; an unknown ref, tool or argument is an invalid step.
    assert [call["invalid"] for call in tools.session.calls] == [True, False, False, True, True, True, True]
    assert tools.session.calls[0] == {"tool": "balance", "args": {"party": "r9"}, "ok": False, "invalid": True,
                                      "result": 'Error: unknown reference "r9". Pass the r label a tool returned (such as r1), never a name.'}


def test_a_period_is_checked_by_the_balance(shop):
    tools = tools_for(shop)
    tools.run("find_records", {"kind": "party", "search_words": ["Aslam"]})
    assert tools.run("balance", {"party": "r1", "period": {"kind": "future"}}) == (
        "Error: the books cannot answer a question about the future")
    assert tools.run("balance", {"party": "r1", "period": {"kind": "last_week"}}).startswith(
        "Error: a balance is at a day")
    assert tools.run("balance", {"party": "r1", "period": {"kind": "as_of_date", "date": "d4"}}).startswith(
        'Error: unknown date label "d4"')


def test_database_error_is_not_echoed(shop):
    class Failing(AskReader):
        def rows(self, sql, params=()):
            raise psycopg.errors.InsufficientPrivilege(f"permission denied for table ledger_events: {sql}")

    tools = Tools(Failing(shop.token), shop_today())
    assert tools.run("find_records", {"kind": "party", "search_words": ["Aslam"]}) == (
        "Error: the database refused this.")
    assert "ledger_events" not in tools.session.calls[0]["result"]


def test_a_long_result_is_cut_on_whole_lines():
    text = "\n".join(f"r{n}: Product number {n} (product, kg)" for n in range(1, 400))
    cut = _cut(text)
    assert len(cut) <= MAX_TEXT
    assert cut.endswith("more not shown)") and cut.split("\n")[-2].startswith("r")


def test_the_reader_runs_as_the_ask_role_and_only_on_one_shop(shop, new_shop):
    other = new_shop()
    reader = AskReader(Credential("bearer", shop.token))
    assert reader.rows("SELECT current_user AS u") == [{"u": "qwiklog_ask_reader"}]
    ids = {row["product_id"] for row in reader.rows("SELECT product_id::text FROM ask.products")}
    assert shop.product_id in ids and other.product_id not in ids
    with pytest.raises(psycopg.Error):
        reader.rows("SELECT * FROM public.ledger_events")


def test_a_description_with_a_digit_outside_a_label_is_refused():
    session = Session(date(2026, 12, 3))
    with pytest.raises(ValueError):
        session.figure(1, "paisa", "Red Tea 95 g in stock", start=None, end=None, tool="stock", args={})
    with pytest.raises(ValueError):
        session.date(date(2026, 12, 3), "day ٣")                 # an Arabic-Indic digit
    assert session.figure(1, "paisa", "{r12} in stock", start=None, end=None, tool="stock", args={}).label == "f1"


def test_tool_errors_are_tool_errors():
    from qwiklog.ask.periods import PeriodError
    assert issubclass(PeriodError, ToolError)
    assert Session(date(2026, 12, 3)).labels() == []
