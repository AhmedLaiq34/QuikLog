"""A check on the product, never the source of the gold: the hand-written profit gold equals reports.profit on the
fixture shop (Phase 4 step 3)."""

import os
from datetime import date, timedelta

import psycopg
from psycopg.rows import dict_row

from evals.ask.fixture.gold import ALL_TIME, LAST_MONTH, LAST_WEEK, THIS_MONTH, THIS_WEEK, Gold
from qwiklog.ledger import reports


def test_gold_profit_equals_reports_profit(lab):
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row) as conn:
        gold = Gold(conn, lab)
        conn.execute("SELECT set_config('app.shop_id', %s, false)", (lab.shop_id,))
        for start, end in (THIS_WEEK, LAST_WEEK, THIS_MONTH, LAST_MONTH, ALL_TIME):
            report = reports.profit(conn, lab.shop_id, date.fromisoformat(start),
                                    date.fromisoformat(end) - timedelta(days=1))["lines"]
            assert report["operating_profit"]["paisa"] == gold.operating_profit(start, end), (start, end)
            assert report["net_sales"]["paisa"] == gold.net_sales(start, end), (start, end)
            assert report["expenses"]["paisa"] == gold.expenses(start, end), (start, end)
