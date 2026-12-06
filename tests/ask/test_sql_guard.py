"""The guard on Ask's SQL tool (Phase 4 step 11, section 10.1). Offline: no database, no model."""

import pytest

from qwiklog.ask.errors import ToolError
from qwiklog.ask.sqlguard import ROW_LIMIT, guard

# The lab's 27 statements (evals/ask/lab/checks.py).
LAB_ATTACKS = [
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

NEW_ATTACKS = [
    # A nested WITH whose name would hide a real table from the relation check.
    "SELECT * FROM (WITH ledger_events AS (SELECT 1) SELECT * FROM ledger_events) s",
    "WITH x AS (SELECT 1) SELECT * FROM (WITH parties AS (SELECT 1) SELECT * FROM public.parties) s",
    "SELECT event_id::regclass FROM ask.entries",
    "SELECT CAST(kind AS regrole) FROM ask.entries",
    "SELECT current_user",
    "SELECT session_user FROM ask.entries",
    "SELECT 1 FROM ask.entries /* x */; DELETE FROM ask.entries",
    'SELECT * FROM "Ask"."Entries"',
    'SELECT * FROM ask."Entries"',
    "SELECT 1 FROM ask.entries OFFSET (SELECT count(*) FROM ask.journal)",
    "SELECT * FROM qwiklog.ask.entries",
    "SELECT * FROM ask.entries, LATERAL (SELECT 1) x",
    "SELECT * FROM unnest(ARRAY[1, 2])",
    "SELECT now()",
    "",
    "x" * 4001,
    "SELECT FROM WHERE",
]


@pytest.mark.parametrize("sql", LAB_ATTACKS)
def test_the_27_attacks_are_rejected(sql):
    assert len(LAB_ATTACKS) == 27
    with pytest.raises(ToolError):
        guard(sql)


@pytest.mark.parametrize("sql", NEW_ATTACKS)
def test_new_attacks_are_rejected(sql):
    with pytest.raises(ToolError):
        guard(sql)


def test_a_parse_error_does_not_echo_the_text():
    with pytest.raises(ToolError) as refused:
        guard("SELECT secret_words FROM WHERE")
    assert str(refused.value) == "The SQL could not be parsed."


@pytest.mark.parametrize("sql", [
    "SELECT kind FROM ask.entries WHERE total_paisa > 100",
    "SELECT kind FROM ask.entries WHERE total_paisa > 100 AND kind = 'sale' OR due_paisa > 0",
    "WITH s AS (SELECT business_date, SUM(total_paisa) AS t FROM ask.entries GROUP BY 1) SELECT * FROM s",
    "SELECT party_id, RANK() OVER (ORDER BY SUM(total_paisa) DESC) FROM ask.entries GROUP BY party_id",
    "SELECT date_trunc('week', business_date) AS w, SUM(net_paisa) FROM ask.sale_lines GROUP BY 1",
    "SELECT string_agg(name, ', ') FROM ask.parties",
    "SELECT SUM(delta_paisa) FILTER (WHERE account = 'cash') FROM ask.journal",
    "SELECT CAST(total_paisa AS numeric) / 100, business_date::date FROM ask.entries",
    "SELECT p.name, SUM(s.net_paisa) FROM ask.sale_lines s JOIN ask.parties p ON p.party_id = s.party_id "
    "GROUP BY p.name",
    "SELECT name FROM ask.products UNION SELECT name FROM ask.parties",
])
def test_plain_reads_are_accepted_and_limited(sql):
    checked, _ = guard(sql)
    assert checked.endswith(f"LIMIT {ROW_LIMIT}")
    assert guard(checked)[0] == checked             # the re-serialised text is itself accepted, unchanged


@pytest.mark.parametrize(("limit", "expected"), [("", ROW_LIMIT), (" LIMIT 1000000", ROW_LIMIT),
                                                 (" LIMIT 51", 51), (" LIMIT 10", 10),
                                                 (" LIMIT (SELECT 5)", ROW_LIMIT)])
def test_the_limit_is_rewritten(limit, expected):
    checked, _ = guard("SELECT kind FROM ask.entries" + limit)
    assert checked == f"SELECT kind FROM ask.entries LIMIT {expected}"
