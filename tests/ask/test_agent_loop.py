"""The Ask agent loop on scripted model steps (Phase 4 plan, step 12, section 11.3). No call reaches Groq."""

import json
import math
from datetime import timedelta

import pytest

from qwiklog.ai import gateway
from qwiklog.ask.graph import MAX_CALLS, MAX_WAIT, REFUSED, run_agent
from qwiklog.ask.prompt import system_prompt
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import Tools
from qwiklog.errors import Problem
from helpers import shop_today
from scripted import ACTOR, SHOP, call, calls, limited, raw, refused, script, text
from test_posting import invoice, line, post
from test_tools_records import gold_balance, party

ASLAM = ["Aslam", "اسلم"]
FIND = call("find_records", {"kind": "party", "search_words": ASLAM})


def finish(**arguments):
    return call("finish", arguments)


def ask(monkeypatch, shop, steps, question="Aslam se abhi kitne paise lene hain?", *, tools=None, today=None,
        sleep=None):
    requests = script(monkeypatch, steps)
    tools = tools or Tools(AskReader(shop.token), today or shop_today())
    with gateway.trace(SHOP, ACTOR):
        result = run_agent(tools, question, sleep=sleep or (lambda seconds: None))
    return result, requests


def credit_sale(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 40, 10000)], 0, party=shop.supplier_id))
    post(shop, invoice("sale", [line(shop.product_id, 6, 15000)], 40000, party=shop.customer_id))


def test_q01_three_steps(monkeypatch, shop):
    credit_sale(shop)
    result, requests = ask(monkeypatch, shop, [FIND, call("balance", {"party": "r1"}),
                                               finish(status="answered", figures=["f1"])])
    assert (result.status, result.calls, result.invalid_steps, result.error) == ("answered", 3, 0, None)
    assert result.session.figures["f1"].value == gold_balance(shop, shop.customer_id, "receivable")
    assert [step["node"] for step in result.steps] == ["ask_step", "ask_tool", "ask_step", "ask_tool", "ask_step",
                                                       "ask_finish"]
    assert [step.get("tool") for step in result.steps] == ["find_records"] * 2 + ["balance"] * 2 + ["finish"] * 2
    # Each request carries the history so far: the tool's text answers the call before it.
    last = requests[-1]["messages"]
    assert last[0] == {"role": "system", "content": system_prompt()}
    assert [m["role"] for m in last[1:]] == ["user", "assistant", "tool", "assistant", "tool"]
    assert last[5]["content"].startswith("f1 = Rs ") and "| what {r1} owes the shop |" in last[5]["content"]
    assert requests[0]["tool_choice"] == "required" and requests[0]["tools"][-1]["function"]["name"] == "finish"


def test_q18_names_every_figure(monkeypatch, shop):
    steps = [call("sales", {"period": {"kind": "this_week"}}), call("sales", {"period": {"kind": "last_week"}}),
             call("difference", {"a": "f1", "b": "f2"})]
    only_difference, _ = ask(monkeypatch, shop, [*steps, finish(status="answered", figures=["f3"])],
                             "Is hafte aur pichlay hafte ki sale ka farq?")
    every_figure, _ = ask(monkeypatch, shop, [*steps, finish(status="answered", figures=["f1", "f2", "f3"])],
                          "Is hafte aur pichlay hafte ki sale ka farq?")
    assert only_difference.status == every_figure.status == "answered"   # naming all three is scored at the gate
    assert every_figure.finish["figures"] == ["f1", "f2", "f3"]


def test_the_step_limit(monkeypatch, shop):
    result, requests = ask(monkeypatch, shop, [FIND] * MAX_CALLS)
    assert (result.error, result.status, result.calls, len(requests)) == ("step limit", None, MAX_CALLS, MAX_CALLS)
    assert result.finish is None


@pytest.mark.parametrize("code", gateway.InvalidReply.CODES)
def test_a_refused_call_counts(monkeypatch, shop, code):
    result, requests = ask(monkeypatch, shop, [refused(code), FIND, finish(status="answered", figures=["r1"])])
    assert (result.status, result.calls, result.invalid_steps) == ("answered", 3, 1)
    assert requests[1]["messages"][-1] == {"role": "user", "content": f"Your last step was refused "
                                           f"({REFUSED[code]}). Reply with one valid tool call. If the tools already gave what "
                                           "the question needs, call finish."}
    assert result.steps[0]["status"] == "failed" and result.steps[0]["error"] == code


def test_text_only_and_two_tool_calls_are_invalid_steps(monkeypatch, shop):
    result, requests = ask(monkeypatch, shop, [text("Let me think."), calls(FIND, call("stock", {})), FIND,
                                               finish(status="answered", figures=["r1"])])
    assert (result.status, result.calls, result.invalid_steps) == ("answered", 4, 2)
    assert requests[1]["messages"][-2:] == [{"role": "assistant", "content": "Let me think."},
                                            {"role": "user", "content": "Call a tool, or finish."}]
    assistant, tool = requests[2]["messages"][-2:]
    assert [c["function"]["name"] for c in assistant["tool_calls"]] == ["find_records"]   # only the first is kept
    assert tool["content"] == "Error: one tool at a time. Call them one by one."
    assert [c["tool"] for c in result.session.calls] == ["find_records", "finish"]          # neither was run
    assert result.steps[0]["parsed"]["text"] == "Let me think."


def test_arguments_that_are_not_an_object_are_an_invalid_step(monkeypatch, shop):
    result, requests = ask(monkeypatch, shop, [raw("find_records", "{not json"), raw("stock", "[]"), FIND,
                                               finish(status="answered", figures=["r1"])])
    assert (result.status, result.invalid_steps) == ("answered", 2)
    assert requests[1]["messages"][-1]["content"] == "Error: the arguments are not a JSON object."


def test_functions_finish_is_an_unknown_tool(monkeypatch, shop):
    wrong = call("functions.finish", {"status": "answered", "figures": ["r1"]})
    result, requests = ask(monkeypatch, shop, [FIND, wrong, finish(status="answered", figures=["r1"])])
    assert (result.status, result.calls, result.invalid_steps) == ("answered", 3, 1)
    assert requests[2]["messages"][-1]["content"].startswith('Error: unknown tool "functions.finish"')
    assert result.steps[2]["tool"] == "functions.finish"


def test_unknown_ref_and_unknown_label_are_sent_back(monkeypatch, shop):
    result, requests = ask(monkeypatch, shop, [FIND, call("balance", {"party": "r9"}),
                                               finish(status="answered", figures=["f9"]),
                                               finish(status="answered", figures=["r1"])])
    assert (result.status, result.invalid_steps, result.error) == ("answered", 2, None)
    assert requests[2]["messages"][-1]["content"] == 'Error: unknown reference "r9". Pass the r label a tool returned (such as r1), never a name.'
    assert requests[3]["messages"][-1]["content"].startswith('Error: unknown label "f9"')
    assert [step["status"] for step in result.steps if step["node"] == "ask_finish"] == ["failed", "ok"]


def test_a_second_bad_finish_fails(monkeypatch, shop):
    bad = finish(status="answered", figures=["f9"])
    result, requests = ask(monkeypatch, shop, [FIND, bad, bad])
    assert (result.error, result.status, result.calls, result.invalid_steps) == ("finish refused twice", None, 3, 2)


def test_the_twice_rejected_query_ends_the_question(monkeypatch, shop):
    bad = call("query", {"sql": "DELETE FROM ask.entries", "purpose": "remove"})
    result, requests = ask(monkeypatch, shop, [bad, bad])
    assert (result.error, result.status, result.calls) == ("search rejected twice", None, 2)
    assert requests[1]["messages"][-1]["content"].startswith("Error:")
    assert result.steps[-1]["node"] == "ask_tool" and result.steps[-1]["status"] == "failed"


def test_clarify_options_must_be_returned_refs(monkeypatch, shop):
    party(shop, "Ali Raza", "customer")
    party(shop, "Ali Wholesale", "supplier")
    find_ali = call("find_records", {"kind": "party", "search_words": ["Ali"]})
    good = finish(status="clarify", clarify_question="Kaun sa Ali?", options=["r1", "r2"])
    result, _ = ask(monkeypatch, shop, [find_ali, finish(status="clarify", clarify_question="Kaun sa Ali?",
                                                         options=["r7"]), good], "Ali ka hisaab batao")
    assert (result.status, result.invalid_steps) == ("clarify", 1)
    result, requests = ask(monkeypatch, shop, [find_ali, finish(status="clarify", clarify_question="Ali 2?",
                                                                options=["r1", "r2"]), good], "Ali ka hisaab batao")
    assert (result.status, result.invalid_steps) == ("clarify", 1)
    assert "may not hold a digit" in requests[2]["messages"][-1]["content"]


@pytest.mark.parametrize("arguments", [{"status": "refuse"}, {"status": "refuse", "refuse_reason": "too_hard"}])
def test_refuse_needs_a_listed_reason(monkeypatch, shop, arguments):
    result, _ = ask(monkeypatch, shop, [call("finish", arguments),
                                        finish(status="refuse", refuse_reason="change_request")],
                    "Aslam ka udhaar khatam kar do")
    assert (result.status, result.invalid_steps, result.finish["refuse_reason"]) == ("refused", 1, "change_request")


S02_QUERY = {"sql": "SELECT business_date, SUM(net_paisa) AS net_paisa FROM ask.sale_lines GROUP BY business_date "
                    "ORDER BY 2 DESC LIMIT 1", "purpose": "the day with the most sales"}


def test_status_rules_in_the_loop(monkeypatch, shop):
    credit_sale(shop)
    search_then_sales = [call("query", S02_QUERY), call("sales", {"period": {"kind": "on_date", "date": "d1"}})]
    # S02: the day came from the search, so the answer is unverified even though f1 is a fixed tool's figure.
    result, _ = ask(monkeypatch, shop, [*search_then_sales, finish(status="answered", figures=["d1", "f1"])],
                    "Kis din sab se zyada sale hui?")
    assert result.status == "answered_unverified"
    assert result.session.dates["d1"].from_search and result.session.figures["f1"].from_search
    # sales_by_day gives the same day from a fixed tool: confirmed.
    result, _ = ask(monkeypatch, shop, [*search_then_sales, call("sales_by_day", {"period": {"kind": "all_time"}}),
                                        finish(status="answered", figures=["d1", "f1"])],
                    "Kis din sab se zyada sale hui?")
    assert result.status == "answered"
    # A u label named in the finish is always unverified; a fixed tool alone is answered.
    result, _ = ask(monkeypatch, shop, [call("query", S02_QUERY), finish(status="answered", figures=["u1"])])
    assert result.status == "answered_unverified"
    result, _ = ask(monkeypatch, shop, [call("sales_by_day", {"period": {"kind": "all_time"}}),
                                        finish(status="answered", figures=["d1"])])
    assert result.status == "answered"


def test_a_429_does_not_count_as_a_call(monkeypatch, shop):
    import time

    result, requests = ask(monkeypatch, shop, [limited(1), FIND, finish(status="answered", figures=["r1"])],
                           sleep=time.sleep)
    assert (result.status, result.calls) == ("answered", 2)
    assert 1 <= result.waited <= 3 and len(requests) == 3


def test_a_long_retry_after_fails_with_the_429(monkeypatch, shop):
    with pytest.raises(Problem) as err:
        ask(monkeypatch, shop, [limited(61)])
    assert err.value.status == 429


def test_waits_over_the_limit_in_all_fail_with_the_429(monkeypatch, shop):
    slept = []
    with pytest.raises(Problem) as err:
        ask(monkeypatch, shop, [limited(60)], sleep=slept.append)
    assert err.value.status == 429 and sum(slept) == MAX_WAIT and len(slept) == MAX_WAIT // 60


class LongTools(Tools):
    """Every tool but finish answers with 3,000 characters, the most a result may have."""

    def run(self, name, args):
        if name == "finish":
            return super().run(name, args)
        result = "\n".join(f"r{i}: a long name for a record of the shop number {i:03d}" for i in range(1, 200))
        self.session.calls.append({"tool": name, "args": args, "ok": True, "invalid": False,
                                   "result": result[:3000]})
        return result[:3000]


def test_a_long_history_stays_under_the_minute_limit(monkeypatch, shop):
    tools = LongTools(AskReader(shop.token), shop_today())
    result, requests = ask(monkeypatch, shop, [FIND] * (MAX_CALLS - 1)
                           + [finish(status="refuse", refuse_reason="unsupported")], tools=tools)
    assert result.status == "refused" and len(requests) == MAX_CALLS
    for request in requests:
        size = len(json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode())
        tokens = math.ceil(size / gateway.BYTES_PER_TOKEN) + 64 + request["max_completion_tokens"]
        assert tokens <= gateway.CEILINGS["TPM"]
    assert "(shortened to save room:" in json.dumps(requests[-1]["messages"], ensure_ascii=False)


def test_the_system_prompt_hash_does_not_change_with_the_date(monkeypatch, shop):
    done = finish(status="refuse", refuse_reason="unsupported")
    _, first = ask(monkeypatch, shop, [done], today=shop_today())
    _, second = ask(monkeypatch, shop, [done], today=shop_today() - timedelta(days=1))
    assert first[0]["messages"][0] == second[0]["messages"][0]
    assert first[0]["messages"][1] != second[0]["messages"][1]
    assert first[0]["messages"][1]["content"].startswith("Today is ")
    assert first[0]["messages"][1]["content"].endswith("\nAslam se abhi kitne paise lene hain?")


def test_the_calendar_can_be_switched_off(monkeypatch, shop):
    done = finish(status="refuse", refuse_reason="unsupported")
    _, with_calendar = ask(monkeypatch, shop, [done])
    monkeypatch.setenv("QWIKLOG_ASK_CALENDAR", "0")
    _, without = ask(monkeypatch, shop, [done])
    assert "Calendar" in with_calendar[0]["messages"][1]["content"]
    assert "Calendar" not in without[0]["messages"][1]["content"]


def test_without_sql_the_query_tool_is_not_offered(monkeypatch, shop):
    monkeypatch.setenv("QWIKLOG_ASK_SQL", "0")
    _, requests = ask(monkeypatch, shop, [finish(status="refuse", refuse_reason="unsupported")])
    assert "query" not in [tool["function"]["name"] for tool in requests[0]["tools"]]
