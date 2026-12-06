"""Ask's SQL search, `query`: it runs as the Ask reader, and its figures are unchecked u labels (Phase 4 step 11).

The book is the three-day book of `test_tools_sales.py`: net sales T-2 45,000; T-1 135,000; T 120,000.
"""

from datetime import timedelta
from decimal import Decimal

import psycopg
import pytest

import test_tools_sales
from helpers import ask_rows
from qwiklog.ask.errors import SearchUnusable
from qwiklog.ask.reader import AskReader
from qwiklog.ask.response import MARKER
from qwiklog.ask.schemas import tool_specs
from qwiklog.ask.status import answer_status
from qwiklog.ask.tools import Tools
from test_returns import product
from test_tools_sales import T

sales_book = test_tools_sales.book      # the sales book fixture, under a name of its own here
BEST_DAY = ("SELECT business_date, SUM(net_paisa) AS amount FROM ask.sale_lines GROUP BY business_date "
            "ORDER BY amount DESC")


def search(tools, sql, purpose="what the search finds"):
    before = len(tools.session.figures)
    text = tools.run("query", {"sql": sql, "purpose": purpose})
    assert not text.startswith("Error"), text
    return text, list(tools.session.figures.values())[before:]


def test_a_checked_query_runs_as_the_ask_reader_and_labels_its_rows(sales_book):
    tools, _, _ = sales_book
    text, figures = search(tools, BEST_DAY + " LIMIT 1", "the day with the best sales")
    best = figures[0]
    day = next(d for d in tools.session.dates.values() if d.from_search)
    assert day.value == T - timedelta(days=1)
    assert (best.value, best.unit, best.unchecked, best.from_search) == (135000, "paisa", True, True)
    assert best.label.startswith("u") and best.description == f"amount, first row of the search (business_date {{{day.label}}})"
    assert text.splitlines() == ["row 1:", f"{day.label} = {day.value.isoformat()} | business_date, first row of the search",
                                 f"{best.label} = Rs 1,350.00 | {best.description} | unchecked, from a search"]
    assert best.search == {"purpose": "the day with the best sales", "sql": BEST_DAY + " LIMIT 1", "event_ids": []}


def test_the_limit_is_rewritten_and_rows_are_capped(sales_book):
    tools, _, _ = sales_book
    for limit in ("", " LIMIT 1000", " LIMIT 51"):
        _, figures = search(tools, "SELECT delta_paisa FROM ask.journal" + limit)
        assert figures[0].search["sql"] == "SELECT delta_paisa FROM ask.journal LIMIT 51"
        assert len(figures) == 20                                         # at most twenty rows reach the agent
    text = tools.run("query", {"sql": "SELECT account FROM ask.journal", "purpose": "every account line"})
    assert sum(line.startswith("row ") for line in text.splitlines()) == 20
    assert text.endswith("(more rows exist: only the first 20 are shown)")
    assert tools.run("query", {"sql": "SELECT kind FROM ask.entries WHERE total_paisa < 0",
                               "purpose": "nothing"}) == "The search found no rows."


def test_a_second_rejection_ends_the_question(sales_book):
    tools, _, _ = sales_book
    first = tools.run("query", {"sql": "SELECT * FROM public.ledger_events", "purpose": "base rows"})
    assert first.startswith("Error: only the views") and tools.session.sql_rejections == 1
    broken = tools.run("query", {"sql": "SELECT 1 / (total_paisa - total_paisa) FROM ask.entries",
                                 "purpose": "a division by zero"})
    assert broken == "Error: the database refused this." and tools.session.sql_rejections == 1
    assert tools.run("query", {"sql": "SELECT 1", "purpose": "a figure with digit 1"}).startswith(
        "Error: purpose may not hold a digit") and tools.session.sql_rejections == 1
    with pytest.raises(SearchUnusable) as ended:
        tools.run("query", {"sql": "DELETE FROM ask.entries", "purpose": "a write"})
    assert str(ended.value) == "The search could not be used."
    assert tools.session.calls[-1] == {"tool": "query", "args": {"sql": "DELETE FROM ask.entries",
                                                                 "purpose": "a write"},
                                       "ok": False, "invalid": False, "result": "Error: The search could not be used."}


def test_sql_figure_units(sales_book):
    tools, _, _ = sales_book
    cases = [("SUM(total_paisa)", "paisa"), ("COUNT(*)", "count"), ("AVG(due_paisa)", "paisa"),
             ("SUM(total_paisa) / NULLIF(SUM(paid_paisa), 0)", "unknown"), ("MAX(total_paisa - paid_paisa)", "unknown"),
             ("SUM(total_paisa) + SUM(due_paisa)", "unknown"), ("SUM(CASE WHEN kind = 'sale' THEN 1 ELSE 0 END)",
                                                                "unknown")]
    for expression, unit in cases:
        _, (figure,) = search(tools, f"SELECT {expression} AS t FROM ask.entries")
        assert figure.unit == unit, expression
        assert ("unit unknown" in figure.description) == (unit == "unknown")
    _, (quantity,) = search(tools, "SELECT SUM(quantity) FROM ask.sale_lines")
    assert (quantity.unit, quantity.value) == ("number", Decimal(20))
    text, cells = search(tools, "SELECT total_paisa FROM ask.entries WHERE kind = 'sale' LIMIT 1")
    assert cells[0].unit == "unknown" and "Rs" not in text                 # a bare cell is never shown as money
    text, (both,) = search(tools, "SELECT SUM(total_paisa) AS t FROM ask.entries WHERE kind = 'sale'")
    assert "Rs " in text and both.unit == "paisa"                          # the alias does not hide the unit


def test_hand_written_sql_still_cannot_see_another_shop(shop, new_shop):
    other = new_shop()
    with other.session() as (conn, shop_id, _):
        conn.execute("INSERT INTO parties (shop_id, name, role, aliases) VALUES (%s, 'Hidden Party', 'customer', "
                     "'{}')", (shop_id,))
    tools = Tools(AskReader(shop.token), T)
    text = tools.run("query", {"sql": "SELECT name FROM ask.parties", "purpose": "every party"})
    assert "Hidden Party" not in text
    # With the guard bypassed, the reader itself still sees one shop, and no base table.
    assert all(row["name"] != "Hidden Party" for row in ask_rows(shop.token, "SELECT name FROM ask.parties"))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        AskReader(shop.token).table("SELECT name FROM public.parties")


def finish(tools, status="answered", **args):
    tools.session.finish = None
    assert tools.run("finish", {"status": status, **args}) == "Finished.", tools.session.calls[-1]
    return answer_status(tools.session)


def test_status_is_unverified_for_u_and_from_search_labels(shop, sales_book):
    tools, _, islam = sales_book
    tools.run("sales", {"period": {"kind": "today"}})
    fixed = list(tools.session.figures)[-1]
    assert finish(tools, figures=[fixed]) == "answered"
    # A u label.
    _, (u,) = search(tools, "SELECT SUM(total_paisa) FROM ask.entries WHERE kind = 'sale'")
    assert finish(tools, figures=[fixed, u.label]) == "answered_unverified"
    # A search ref that no fixed tool gave, then the same record confirmed by find_records.
    fresh = Tools(AskReader(shop.token), T)
    search(fresh, "SELECT party_id, SUM(net_paisa) AS amount FROM ask.sale_lines WHERE party_id IS NOT NULL "
                  "GROUP BY party_id ORDER BY amount DESC LIMIT 1")
    found = next(ref for ref in fresh.session.refs.values() if ref.from_search)
    assert finish(fresh, figures=[found.label]) == "answered_unverified"
    fresh.run("find_records", {"kind": "party", "search_words": [found.name]})
    assert not fresh.session.refs[found.label].from_search
    assert finish(fresh, figures=[found.label]) == "answered"
    # S02: the best day from a search, then sales on that day (computed from the search date).
    s02 = Tools(AskReader(shop.token), T)
    search(s02, BEST_DAY + " LIMIT 1")
    day = next(d for d in s02.session.dates.values() if d.from_search)
    s02.run("sales", {"period": {"kind": "on_date", "date": day.label}})
    on_day = list(s02.session.figures.values())[-1]
    assert on_day.value == 135000 and on_day.from_search and on_day.sources == (day.label,)
    assert finish(s02, figures=[day.label, on_day.label]) == "answered_unverified"
    s02.run("sales_by_day", {"period": {"kind": "all_time"}})              # a fixed tool gives the same day
    assert finish(s02, figures=[day.label, on_day.label]) == "answered"
    # Clarify and refuse are not answers.
    assert finish(s02, "clarify", clarify_question="Which day?", options=[on_day.label]) == "clarify"
    assert finish(s02, "refuse", refuse_reason="future") == "refused"
    assert MARKER == "Worked out by a search the app could not check. Open the entries to confirm."


def test_a_difference_of_a_u_label_is_u(sales_book):
    tools, _, _ = sales_book
    tools.run("sales", {"period": {"kind": "all_time"}})
    fixed = list(tools.session.figures.values())[-1]
    _, (u,) = search(tools, "SELECT SUM(net_paisa) FROM ask.sale_lines WHERE business_date = CURRENT_DATE")
    text = tools.run("difference", {"a": fixed.label, "b": u.label})
    made = list(tools.session.figures.values())[-1]
    assert made.label.startswith("u") and made.unchecked and text.endswith("unchecked, from a search")


def test_search_text_with_digits_never_reaches_a_description(shop):
    product(shop, "Red Tea 95g", "packet")
    tools = Tools(AskReader(shop.token), T)
    text = tools.run("query", {"sql": "SELECT name, sale_price_paisa FROM ask.products WHERE name LIKE 'Red%'",
                               "purpose": "the red tea"})
    assert "name = Red Tea 95g" in text
    (figure,) = tools.session.figures.values()
    assert "Red Tea ##g" in figure.description and not any(ch.isdigit() for ch in figure.description)


def test_the_tool_is_absent_when_switched_off(shop, monkeypatch):
    monkeypatch.setenv("QWIKLOG_ASK_SQL", "0")
    tools = Tools(AskReader(shop.token), T)
    assert "query" not in tools.names
    assert tools.run("query", {"sql": "SELECT 1", "purpose": "x"}).startswith('Error: unknown tool "query"')
    assert "query" not in [spec["function"]["name"] for spec in tool_specs(sql=False)]
    monkeypatch.setenv("QWIKLOG_ASK_SQL", "1")
    assert "query" in Tools(AskReader(shop.token), T).names
