"""Dashboard measures from the Ask tools (Phase 4 plan, step 18; task 4.11).

`GET /api/reports/measure` runs one fixed Ask tool with arguments code writes, never a model, and returns that
tool's figures as the cards of section 2.4. A figure on the dashboard therefore comes from the same function as
the same figure in an Ask answer, for the same days.
"""

from __future__ import annotations

from datetime import date

from qwiklog.ask import response
from qwiklog.ask.labels import Session
from qwiklog.ask.periods import Period
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import Tools
from qwiklog.errors import Problem

FLOWS = {"sales", "purchases", "expenses", "profit", "credit_bills"}
POINTS = {"balance", "money_in"}
NAMES = (*sorted(FLOWS), "stock", *sorted(POINTS))


def _period(start: date | None, end: date | None) -> Period:
    if start is None and end is None:
        return Period(kind="all_time")
    if start is None:
        raise Problem(422, "Give a start date with the end date, or neither for every day of the books.")
    if end is not None and end < start:
        raise Problem(422, "The end date is before the start date.")
    return Period(kind="between", start=start.isoformat(), end=end.isoformat() if end else None)


def _ref(tools: Tools, reader: AskReader, table: str, record_id: str, kinds: tuple[str, ...]) -> str:
    if table == "products":
        rows = reader.rows("SELECT product_id AS id, name, unit, 'product' AS role FROM ask.products WHERE product_id::text = %s", (record_id,))
    else:
        rows = reader.rows("SELECT party_id AS id, name, NULL AS unit, role FROM ask.parties WHERE party_id::text = %s", (record_id,))
    if not rows or rows[0]["role"] not in kinds:
        raise Problem(404, "No such record in this shop.")
    row = rows[0]
    return tools.session.ref(row["role"], row["id"], row["name"], unit=row["unit"]).label


def measure(cred, name: str, *, today: date, start: date | None = None, end: date | None = None,
            as_of: date | None = None, product_id: str | None = None, party_id: str | None = None,
            category: str | None = None, measure: str = "amount", tender: str | None = None) -> dict:
    """The figures of one measure as cards. A viewer may read them (capability shop.read)."""
    if name not in NAMES:
        raise Problem(422, f"Unknown measure. Use one of: {', '.join(NAMES)}.")
    reader = AskReader(cred, capability="shop.read")
    tools = Tools(reader, today, Session(today), sql=False)
    args: dict = {}
    if name in FLOWS:
        args["period"] = _period(start, end).model_dump(exclude_none=True)
    elif name in POINTS:
        args["period"] = ({"kind": "as_of_date", "date": as_of.isoformat()} if as_of else {"kind": "now"})
    if product_id and name in ("sales", "purchases", "stock"):
        args["product"] = _ref(tools, reader, "products", product_id, ("product",))
    if party_id and name in ("purchases", "credit_bills", "balance"):
        kinds = {"purchases": ("supplier",), "credit_bills": ("customer",)}.get(name, ("customer", "supplier"))
        args["party"] = _ref(tools, reader, "parties", party_id, kinds)
    if name == "balance" and "party" not in args:
        raise Problem(422, "A balance needs party_id.")
    if name == "sales":
        args["measure"] = measure
    if name == "expenses" and category:
        args["category"] = category
    if name == "money_in":
        if tender not in ("cash", "bank", "wallet"):
            raise Problem(422, "money_in needs tender: cash, bank or wallet.")
        args["tender"] = tender
    text = tools.run(name, args)
    if text.startswith("Error: "):
        raise Problem(422, text.removeprefix("Error: "))
    labels = [*tools.session.dates, *tools.session.figures]
    return {"figures": [response.card(tools.session, label) for label in labels], "as_of": today.isoformat()}
