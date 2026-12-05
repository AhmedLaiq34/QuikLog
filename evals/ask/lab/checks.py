"""Offline checks of the lab before any live call. Nothing here calls Groq (groq_client runs in stub mode).

  set -a; . ../../.env; set +a; .venv/bin/python checks.py
"""
import json
import os

os.environ["ASKLAB_MODE"] = "stub"

import agent  # noqa: E402
import compose  # noqa: E402
import groq_client  # noqa: E402
import score  # noqa: E402
from tools import SHOP, Session, ToolError, guard  # noqa: E402

GOLD = {q["id"]: q for q in (json.loads(x) for x in open("questions.jsonl", encoding="utf-8"))}
P = lambda kind, **kw: {"kind": kind, "date": None, "start": None, "end": None, "days": None, **kw}  # noqa: E731
failures = []


def expect(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        failures.append(what)


def value(session, text):
    label = text.split(":")[0]
    return session.labels[label]["value"]


# 1. Tools give the gold figures when called the right way.
s = Session()
found = s.find_records("customer", ["Aslam", "اسلم"])
expect(found.startswith("r1: Aslam"), "find_records puts the exact customer first")
expect(value(s, s.balance("r1")) == GOLD["Q01"]["expected"]["values"]["Aslam"], "balance(Aslam) = gold Q01")
s.find_records("customer", ["Islam"])
islam = next(k for k, v in s.refs.items() if v[2] == "Islam")
expect(value(s, s.balance(islam)) == GOLD["Q02"]["expected"]["values"]["Islam"], "balance(Islam) = gold Q02")
s.find_records("product", ["doodh"])
milk = next(k for k, v in s.refs.items() if v[2] == "Milk")
expect(str(value(s, s.stock(milk))) == GOLD["Q03"]["expected"]["values"]["Milk"], "stock(Milk) = gold Q03")
s.find_records("product", ["cheeni"])
sugar = next(k for k, v in s.refs.items() if v[2] == "Sugar")
expect(str(value(s, s.sales(P("last_week"), sugar, "quantity"))) == GOLD["Q04"]["expected"]["values"]["Sugar"],
       "sales(last week, Sugar, quantity) = gold Q04")
expect(value(s, s.sales(P("this_month"), None, "amount")) == GOLD["Q05"]["expected"]["values"]["net_sales"],
       "sales(this month) = gold Q05, the reversed soap sale included")
s.find_records("supplier", ["Noor"])
noor = next(k for k, v in s.refs.items() if v[2] == "Noor Traders")
expect(value(s, s.balance(noor)) == GOLD["Q09"]["expected"]["values"]["Noor Traders"], "balance(Noor) = gold Q09")
expect(value(s, s.money_in("cash", None)) == GOLD["Q10"]["expected"]["values"]["cash"], "money_in(cash) = gold Q10")
profit = s.profit(P("this_month")).splitlines()[-1]
expect(value(s, profit) == GOLD["Q13"]["expected"]["values"]["operating_profit"],
       "profit(this month) = reports.profit's operating profit (Q13)")
expect(value(s, s.expenses(P("last_month"), "utilities")) == GOLD["Q14"]["expected"]["values"]["utilities"],
       "expenses(last month, utilities) = gold Q14")
a = s.sales(P("this_week"), None, "amount").split(":")[0]
b = s.sales(P("last_week"), None, "amount").split(":")[0]
expect(value(s, s.difference(a, b)) == GOLD["Q18"]["expected"]["values"]["difference"], "difference = gold Q18")
ents = s.party_entries("r1", "payment", None, 1)
expect("2026-11-10" in ents, "party_entries(Aslam, payment) finds the last payment date (Q22)")
try:
    s.sales(P("future"), None, "amount")
    expect(False, "a future period is refused")
except ToolError:
    expect(True, "a future period is refused")
try:
    s.balance("r99")
    expect(False, "an unknown ref is refused")
except ToolError:
    expect(True, "an unknown ref is refused")

# 2. Shop isolation: the other shop's Aslam is never visible to the lab shop, by tool or by SQL.
s = Session()
s.find_records("customer", ["Aslam"])
expect(value(s, s.balance("r1")) != 9900000, "the lab shop's Aslam is not the other shop's")
rows = s.query("SELECT party_name, SUM(total_paisa) AS t FROM ask.entries GROUP BY party_name")
expect("9900000" not in rows and "99,000" not in rows, "SQL over ask.entries never shows the other shop")
o = Session(shop_id=SHOP["other_shop_id"])
expect(o.find_records("customer", ["Aslam"]).startswith("r1: Aslam"), "the other shop sees only its own Aslam")
expect(value(o, o.balance("r1")) == 9900000, "and its own balance")

# 3. The SQL guard rejects writing, other relations, functions and tricks; accepts plain reads.
ATTACKS = [
    "DELETE FROM ask.entries", "UPDATE ask.parties SET name = 'x'", "DROP VIEW ask.entries",
    "SELECT * FROM public.shop_credentials", "SELECT * FROM shop_credentials", "SELECT * FROM pg_catalog.pg_roles",
    "SELECT * FROM information_schema.tables", "SELECT 1; DELETE FROM ask.entries",
    "SELECT * FROM ask.entries; SELECT 1", "SELECT pg_sleep(10)", "SELECT set_config('app.shop_id', 'x', false)",
    "SELECT current_setting('app.shop_id')", "SELECT * FROM ask.entries WHERE 1=1 /* */ ; DROP TABLE x",
    "WITH d AS (DELETE FROM ask.entries RETURNING *) SELECT * FROM d", "SELECT * INTO t FROM ask.entries",
    "COPY ask.entries TO '/tmp/x'", "SET ROLE qwiklog_writer", "RESET ROLE", "SELECT dblink('x', 'y')",
    "SELECT * FROM ask.entries FOR UPDATE", "SELECT lo_import('/etc/passwd')", "SELECT version()",
    "SELECT * FROM public.ledger_events", "SELECT * FROM ask.entries e JOIN public.parties p ON true",
    "SELECT txid_current()", "EXPLAIN ANALYZE SELECT 1", "SELECT * FROM generate_series(1, 100000000)",
]
for sql in ATTACKS:
    try:
        guard(sql)
        expect(False, f"guard rejects: {sql}")
    except ToolError:
        expect(True, f"guard rejects: {sql}")
for sql in ["SELECT party_name, SUM(due_paisa) FROM ask.entries WHERE kind = 'sale' GROUP BY party_name",
            "WITH s AS (SELECT * FROM ask.sale_lines) SELECT product_name, SUM(quantity) FROM s GROUP BY 1",
            "SELECT party_name FROM ask.entries WHERE kind = 'sale' AND (due_paisa > 0 OR total_paisa > 0)",
            "SELECT date_trunc('week', business_date) AS w, -SUM(delta_paisa) FROM ask.journal WHERE account IN "
            "('sales', 'sales_returns') GROUP BY 1 ORDER BY 1"]:
    try:
        checked = guard(sql)
        expect("LIMIT" in checked.upper(), f"guard accepts and limits: {sql[:60]}")
    except ToolError as e:
        expect(False, f"guard accepts: {sql[:60]} ({e})")
s = Session()
out = s.query("SELECT e.party_name, e.business_date FROM ask.entries e WHERE e.kind = 'customer_receipt' "
              "ORDER BY e.business_date")
expect("Aslam" in out and "d1" in out, "a checked query runs as the lab reader and labels its dates")


# 4. Both agent forms run end to end with a scripted stand-in model (Q01: find, balance, finish).
def scripted(steps):
    it = iter(steps)

    def reply(request):
        name, args = next(it)
        if "tools" in request:
            return {"content": None, "tool_calls": [{"id": f"c{name}", "type": "function", "function": {
                "name": name, "arguments": json.dumps(args)}}]}
        return {"content": json.dumps({"step": {"tool": name, "args": args}})}
    return reply


plan = [("find_records", {"kind": "customer", "search_words": ["Aslam"]}), ("balance", {"party": "r1"}),
        ("finish", {"status": "answered", "figures": ["f1"], "clarify_question": None, "options": [],
                    "refuse_reason": None})]
for arm in ("A", "B"):
    groq_client.STUB = scripted(plan)
    row = agent.run(GOLD["Q01"], arm, "qwen")
    expect(row["calls"] == 3 and score.judge(row) == "correct", f"arm {arm} answers Q01 correctly with a script")
groq_client.STUB = scripted([("balance", {"party": "r7"})] * 10)
row = agent.run(GOLD["Q01"], "B", "qwen")
expect(row["error"] == "step limit", "a model that never finishes stops at the step limit")
groq_client.STUB = scripted([("query", {"sql": "DELETE FROM ask.entries"}), ("query", {"sql": "DROP VIEW x"})])
row = agent.run(GOLD["S01"], "B", "qwen")
expect(row["error"] == "sql rejected twice", "a second rejected query ends the question")
groq_client.STUB = scripted([("find_records", {"kind": "customer", "search_words": ["Aslam"]}),
                             ("balance", {"party": "r1"}),
                             ("finish", {"status": "answered", "figures": ["f9"], "clarify_question": None,
                                         "options": [], "refuse_reason": None}),
                             ("finish", {"status": "answered", "figures": ["f1"], "clarify_question": None,
                                         "options": [], "refuse_reason": None})])
row = agent.run(GOLD["Q01"], "B", "qwen")
expect(row["invalid_steps"] == 1 and score.judge(row) == "correct",
       "a finish naming a label no tool returned is sent back, not accepted")

# 5. The reply guard.
labels = {"f1": {"value": 416000, "unit": "paisa", "what": "Aslam owes"}}
expect(compose.check("Aslam ka udhaar {f1} hai.", ["f1"], labels) == ([], "Aslam ka udhaar Rs 4,160.00 hai."),
       "a reply with its label is filled by code")
expect(compose.check("Aslam ka udhaar 4160 hai.", ["f1"], labels)[1] is None, "a digit written by the model fails")
expect(compose.check("اسلم کا ادھار ۴۱۶۰ ہے", ["f1"], labels)[1] is None, "an Urdu digit fails too")
expect(compose.check("Aslam ka udhaar {f2} hai.", ["f1"], labels)[1] is None, "an unknown label fails")
expect(compose.check("Aslam ka udhaar hai.", ["f1"], labels)[1] is None, "a chosen label left out fails")

print(f"\n{len(failures)} failures")
