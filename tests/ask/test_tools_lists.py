"""The lists and the rest: ranking, party_entries, entry_detail, difference and finish (Phase 4 step 10).

They read the three-day book of `test_tools_sales.py` (its docstring gives every entry). What it gives here:
    receivable   Islam 45,000 (3 milk on credit; the other credit sale was reversed)
                 Aslam 35,000 (50,000 left unpaid, less the 15,000 damaged return)
    payable      Noor 500,000 (40 milk at 10,000 and 20 tea at 5,000, on credit)
    sales        milk 300,000 net, 20 bottles; tea nothing (its sale was reversed)
The step 3 fixture shop adds the dev-set questions (Q17 to Q20, Q22 to Q24).
"""

from decimal import Decimal

from fastapi.testclient import TestClient

from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import Tools
from qwiklog.main import app
from test_posting import invoice, line, post
import test_tools_sales
from test_tools_sales import COST, PRICE, T

ALL = {"kind": "all_time"}
sales_book = test_tools_sales.book      # the sales book fixture, under a name of its own here


def made(tools, name, args):
    """Run a tool; return its text and the figures it made."""
    before = len(tools.session.figures)
    text = tools.run(name, args)
    assert not text.startswith("Error"), text
    return text, list(tools.session.figures.values())[before:]


def names(tools, text):
    """The record names of the r labels in a result, in order."""
    return [tools.session.refs[part.split(":")[0]].name for part in text.splitlines()
            if part[:1] == "r" and ":" in part]


# ---- ranking ------------------------------------------------------------------------------------------------

def test_ranking_gold(shop, sales_book):
    tools, _, islam = sales_book
    text, figures = made(tools, "ranking", {"measure": "receivable"})
    assert [f.value for f in figures] == [45000, 35000]
    ids = [tools.session.refs[line.split(":")[0]].id for line in text.splitlines() if line.startswith("r")]
    assert ids == [islam, str(shop.customer_id)]
    _, figures = made(tools, "ranking", {"measure": "payable"})
    assert [f.value for f in figures] == [40 * COST + 20 * 5000]
    _, figures = made(tools, "ranking", {"measure": "sales_amount", "period": ALL})
    assert [f.value for f in figures] == [300000]
    _, figures = made(tools, "ranking", {"measure": "sales_quantity", "period": ALL})
    assert [f.value for f in figures] == [Decimal(20)]
    _, figures = made(tools, "ranking", {"measure": "sales_amount", "period": {"kind": "yesterday"}})
    assert [f.value for f in figures] == [9 * PRICE]
    _, figures = made(tools, "ranking", {"measure": "purchases_amount", "period": ALL})
    assert [f.value for f in figures] == [500000]
    _, figures = made(tools, "ranking", {"measure": "receivable", "top": 1})
    assert [f.value for f in figures] == [45000]


def test_ranking_periods_fit_the_measure(sales_book):
    tools, _, _ = sales_book
    assert tools.run("ranking", {"measure": "receivable", "period": ALL}).startswith("Error: a ranking by balance")
    assert tools.run("ranking", {"measure": "sales_amount", "period": {"kind": "now"}}).startswith(
        "Error: this needs a period of days")
    assert tools.run("ranking", {"measure": "sales_amount", "top": 11}).startswith("Error: invalid arguments")


# ---- party_entries and entry_detail -------------------------------------------------------------------------

def test_party_entries_newest_first_without_reversals(shop, sales_book):
    tools, refs, islam = sales_book
    aslam = next(label for label, ref in tools.session.refs.items() if ref.id == str(shop.customer_id))
    text = tools.run("party_entries", {"party": aslam})
    entries = [line for line in text.splitlines() if line.startswith("r")]
    assert [line.split(": ")[1].split(" on ")[0] for line in entries] == ["sales_return", "sale"]
    assert "left unpaid" in entries[1] and "Rs 500.00" in entries[1]
    assert text.splitlines()[-1] == "Kinds for this party: sale, sales_return"
    islam_label = next(label for label, ref in tools.session.refs.items() if ref.id == islam)
    text = tools.run("party_entries", {"party": islam_label, "kind": "sale"})
    assert sum(line.startswith("r") for line in text.splitlines()) == 1      # the reversed sale is left out
    assert "Rs 450.00" in text and text.endswith("Kinds for this party: sale")
    assert tools.run("party_entries", {"party": islam_label, "kind": "payment"}).startswith(
        "No payment entries for {")
    dates = [d for d in tools.session.dates.values() if d.description.startswith("date of {")]
    assert dates and all(d.value == T for d in dates)


def test_entry_detail_lines(shop, sales_book):
    tools, _, _ = sales_book
    aslam = next(label for label, ref in tools.session.refs.items() if ref.id == str(shop.customer_id))
    text = tools.run("party_entries", {"party": aslam})
    returned, sold = [line.split(":")[0] for line in text.splitlines() if line.startswith("r")]
    text, figures = made(tools, "entry_detail", {"entry": sold})
    assert [f.value for f in figures] == [Decimal(6), 6 * PRICE]
    assert "quantity" in text and "Rs 900.00" in text
    text, figures = made(tools, "entry_detail", {"entry": returned})
    assert figures[0].value == Decimal(1) and text.endswith("; damaged")
    assert tools.run("entry_detail", {"entry": aslam}).startswith("Error: r")


# ---- difference ---------------------------------------------------------------------------------------------

def test_difference_is_computed_by_postgres_and_marks_unchecked(shop, sales_book):
    tools, _, islam = sales_book
    _, (first, second) = made(tools, "ranking", {"measure": "receivable"})
    text, (diff,) = made(tools, "difference", {"a": first.label, "b": second.label})
    assert diff.value == 10000 and diff.unit == "paisa" and not diff.unchecked
    assert text == f"{diff.label} = Rs 100.00 | {{{first.label}}} minus {{{second.label}}} | "
    text, (back,) = made(tools, "difference", {"a": second.label, "b": first.label})
    assert back.value == -10000 and "Rs -100.00" in text
    search = tools.session.figure(20000, "paisa", "net sales from a search", start=None, end=T, tool="query",
                                  args={}, from_search=True, unchecked=True)
    text, (mixed,) = made(tools, "difference", {"a": first.label, "b": search.label})
    assert mixed.label.startswith("u") and mixed.unchecked and mixed.from_search and mixed.value == 25000
    assert text.endswith("| unchecked, from a search")
    _, quantities = made(tools, "ranking", {"measure": "sales_quantity", "period": ALL})
    assert tools.run("difference", {"a": first.label, "b": quantities[0].label}).startswith(
        "Error: f") and "different units" in tools.session.calls[-1]["result"]
    tools.run("sales_by_day", {"period": ALL})
    assert tools.run("difference", {"a": "d1", "b": first.label}) == "Error: d1 is a date, not a figure."
    assert tools.run("difference", {"a": "f99", "b": first.label}).startswith('Error: unknown figure "f99"')


# ---- finish -------------------------------------------------------------------------------------------------

def test_finish_checks_its_labels(sales_book):
    tools, _, _ = sales_book
    tools.run("balance", {"party": "r3"})
    label = list(tools.session.figures)[-1]
    assert tools.run("finish", {"status": "answered", "figures": ["f99"]}).startswith('Error: unknown label "f99"')
    assert tools.run("finish", {"status": "answered"}).startswith("Error: an answer names")
    assert tools.run("finish", {"status": "clarify", "clarify_question": "Which of the 2?", "options": ["r3"]}
                     ).startswith("Error: clarify_question may not hold a digit")
    assert tools.run("finish", {"status": "clarify", "clarify_question": "Which one?", "options": ["d1"]}
                     ).startswith("Error:")
    assert tools.run("finish", {"status": "refuse"}).startswith("Error: a refusal needs")
    assert tools.run("finish", {"status": "answered", "figures": [label], "extra": 1}).startswith(
        "Error: invalid arguments")
    assert tools.session.finish is None
    assert tools.run("finish", {"status": "answered", "figures": [label]}) == "Finished."
    assert tools.session.finish["figures"] == [label]
    assert Tools(tools.reader, T).run("finish", {"status": "refuse", "refuse_reason": "future"}) == "Finished."


# ---- a figure's entries page through GET /api/events ----------------------------------------------------------

def test_a_figure_card_pages_its_entries(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 20, COST)], 0, party=shop.supplier_id))
    for _ in range(11):
        post(shop, invoice("sale", [line(shop.product_id, 1, PRICE)], 0, party=shop.customer_id))
    tools = Tools(AskReader(shop.token), T)
    tools.run("find_records", {"kind": "party", "search_words": ["Aslam"]})
    aslam = next(label for label, ref in tools.session.refs.items() if ref.id == str(shop.customer_id))
    _, (figure,) = made(tools, "balance", {"party": aslam})
    client = TestClient(app, headers={"Authorization": f"Bearer {shop.token}"})
    query = {key: value for key, value in figure.entries.items() if value is not None}
    seen, before = [], None
    while True:
        page = client.get("/api/events", params={**query, "limit": 4, **({"before": before} if before else {})})
        assert page.status_code == 200, page.text
        body = page.json()
        seen += body["events"]
        before = body["next"]
        if before is None:
            break
    assert len(seen) == len({e["event_id"] for e in seen}) >= 11
    assert sum(e["delta_paisa"] for e in seen) == figure.value
