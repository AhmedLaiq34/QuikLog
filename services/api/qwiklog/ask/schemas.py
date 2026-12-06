"""The tool list sent to Groq as `tools` (Phase 4 plan, section 9.3, step 10).

Each tool's parameters are its pydantic argument model's JSON schema, made plain for Groq: nested models
inlined, titles dropped, `additionalProperties: false` on every object, and only the fields with no default
required. An optional field is sent as its plain type (the model leaves it out; null is accepted too). A period
is sent as `{"type": "object"}`: its kinds and fields are explained once, in the system prompt (PERIOD_HELP),
instead of in each of the eleven tools that take one. Arguments are still checked by the pydantic models.

Measured live on 6 December 2026: with every period inlined the list was 12,600 characters and a step cost about
3,800 tokens, so the 8,000-token minute fitted about one step. Descriptions stay short; a test pins the size.
"""

from __future__ import annotations

import json

from pydantic import BaseModel

from qwiklog.ask import tools as t

# Sent once, in the system prompt (step 12), not with every period argument: the list stays shorter.
PERIOD_HELP = ('A period is an object such as {"kind": "this_week"} or {"kind": "on_date", "date": "2026-11-06"}. '
               "Its kind is now (balances), today, yesterday, day_before_yesterday, this_week, last_week, "
               "this_month, last_month, this_year, on_date (date), as_of_date (date: a balance at the end of that "
               "day), between (start, end; end null = today), last_n_days (days, counting today), all_time, future "
               "(about the future: refuse), unclear (ask). A date is YYYY-MM-DD or a d label. Weeks start on Monday.")

DESCRIPTIONS: dict[str, tuple[type[BaseModel], str]] = {
    "find_records": (t.FindRecordsArgs, "Find products or parties (customers and suppliers) by name or alias, in "
                     "any script. Returns r labels; an exact match is said so."),
    "balance": (t.BalanceArgs, "What a customer owes the shop, or what the shop owes a supplier, now or as of a "
                "day (period now or as_of_date)."),
    "stock": (t.StockArgs, "Quantity in stock and its value at average cost, for one product or every product."),
    "sales": (t.SalesArgs, "Sales over a period, whole shop or one product. Net of returns by default; returned "
              "goods count whether resalable or damaged. A quantity needs a product."),
    "sales_by_day": (t.SalesByDayArgs, "Net sales per day over a period, best first. Returns d labels."),
    "sales_by_customer": (t.SalesByCustomerArgs, "Net sales per named customer over a period, best first."),
    "credit_bills": (t.CreditBillsArgs, "Credit sales bills (udhaar) over a period: their count, total and "
                     "unpaid part, whole shop or one customer."),
    "purchases": (t.PurchasesArgs, "Purchase bill totals before returns, and goods returned to suppliers, over "
                  "a period; whole shop, one product or one supplier."),
    "expenses": (t.ExpensesArgs, "Paid expenses over a period, all with each category, or one category (rent, "
                 "utilities, wages, transport, cleaning, packaging, repairs, fees, other)."),
    "profit": (t.ProfitArgs, "The profit report over a period: sales, returns, cost of goods, expenses, stock "
               "losses and gains, operating profit."),
    "money_in": (t.MoneyInArgs, "The balance of cash, bank or wallet, now or as of a day."),
    "ranking": (t.RankingArgs, "Top customers by what they owe, suppliers by what the shop owes, products by "
                "sales, or suppliers by purchases. A period only for sales and purchases."),
    "party_entries": (t.PartyEntriesArgs, "A party's latest entries, newest first, with dates and amounts. "
                      "Returns r labels for entries and names the kinds the party has."),
    "entry_detail": (t.EntryDetailArgs, "The item lines of one entry (an r label from party_entries)."),
    "difference": (t.DifferenceArgs, "a minus b for two figure labels in the same unit, worked out exactly."),
    "finish": (t.Finish, "End the question. answered: the f, u, d or r labels the reply uses (and passages: h "
               "labels, for a help answer). clarify: one "
               "question with no digit, and r or f labels as options. refuse: a reason."),
}


# Limits and defaults are checked by the argument models on our side, and the models' docstrings are for code;
# leaving them out keeps the list short.
DROPPED = ("title", "description", "$defs", "default", "minLength", "maxLength", "minItems", "maxItems", "minimum",
           "maximum")


PERIOD = {"type": "object"}      # described once, in PERIOD_HELP


def _plain(schema: dict, defs: dict) -> dict:
    """Inline $ref (a period becomes PERIOD), drop titles, close every object, send a nullable field as its type."""
    if "$ref" in schema:
        name = schema["$ref"].split("/")[-1]
        return dict(PERIOD) if name == "Period" else _plain(defs[name], defs)
    options = schema.get("anyOf")
    if options and len(options) == 2 and {"type": "null"} in options:
        kept = next(item for item in options if item != {"type": "null"})
        return _plain({**{k: v for k, v in schema.items() if k != "anyOf"}, **kept}, defs)
    out = {}
    for key, value in schema.items():
        if key in DROPPED:
            continue
        if key == "properties":
            out[key] = {name: _plain(field, defs) for name, field in value.items()}
        elif key in ("anyOf", "allOf", "oneOf"):
            out[key] = [_plain(item, defs) for item in value]
        elif key == "items" and isinstance(value, dict):
            out[key] = _plain(value, defs)
        else:
            out[key] = value
    if out.get("type") == "object" and out != PERIOD:
        out["additionalProperties"] = False
    return out


def parameters(model: type[BaseModel]) -> dict:
    schema = model.model_json_schema()
    plain = _plain(schema, schema.get("$defs", {}))
    plain["required"] = [name for name, field in model.model_fields.items() if field.is_required()]
    return plain


QUERY = (t.QueryArgs, "Last resort when no tool fits: one PostgreSQL SELECT over ask.products(product_id, name, "
         "unit, aliases), ask.parties(party_id, name, role, aliases), ask.entries(event_id, business_date, kind, "
         "party_id, total_paisa, paid_paisa, due_paisa, reversed, bill_kind, bill_sign), ask.entry_lines(event_id, "
         "business_date, kind, product_id, quantity, net_paisa, stock_delta, condition), ask.journal(event_id, "
         "business_date, account, delta_paisa debit-positive, party_id, category), ask.sale_lines(business_date, "
         "party_id, product_id, quantity, net_paisa). Money is paisa. Its figures are unchecked u labels. "
         "purpose: what it finds, no digit.")


SEARCH_HELP = (t.SearchHelpArgs, "How the app works (not the shop's figures): English search words. Returns up to "
               "three help passages as h labels with their text.")


def tool_specs(*, sql: bool = True, help: bool = False) -> list[dict]:
    """The tools for one question. `query` is left out when `sql` is false (QWIKLOG_ASK_SQL=0); `search_help`
    (step 17) is added only when a help index is set (QWIKLOG_ASK_HELP_INDEX)."""
    tools = dict(DESCRIPTIONS)
    finish = tools.pop("finish")
    if sql:
        tools["query"] = QUERY
    if help:
        tools["search_help"] = SEARCH_HELP
    tools["finish"] = finish
    return [{"type": "function", "function": {"name": name, "description": text, "parameters": parameters(model)}}
            for name, (model, text) in tools.items()]


def size(specs: list[dict]) -> int:
    """Characters of the list as sent (compact JSON)."""
    return len(json.dumps(specs, ensure_ascii=False, separators=(",", ":")))
