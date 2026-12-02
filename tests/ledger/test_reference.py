"""A reason and an earlier date on sale and purchase drafts."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import receipt_detail
from test_posting import approve, balances, draft, invoice, line


def day(offset):
    return str(datetime.now(ZoneInfo("Asia/Karachi")).date() + timedelta(days=offset))


def entry(shop, **extra):
    return {**invoice("purchase", [line(shop.product_id, 1, 1000)], 1000), **extra}


def test_reason_and_an_earlier_date_are_kept_on_the_event(shop):
    review = draft(shop, entry(shop, reason="Found an old bill", reference_date=day(-5)))
    assert review["issues"] == []
    record_id = approve(shop, review)["event_id"]
    with shop.session() as (conn, shop_id, _):
        record = receipt_detail(conn, shop_id, record_id)
        stored = conn.execute("SELECT reference_date::text FROM ledger_events WHERE id = %s", (record_id,)).fetchone()
    assert record["reason"] == "Found an old bill" and record["reference_date"] == day(-5)
    assert stored["reference_date"] == day(-5)


def test_a_reason_alone_is_fine(shop):
    review = draft(shop, entry(shop, reason="Restocking for Eid"))
    assert review["issues"] == []
    assert approve(shop, review)["total_paisa"] == 1000


@pytest.mark.parametrize("extra, fragment", [
    ({"reference_date": day(-1)}, "reason"),
    ({"reason": "Late", "reference_date": day(1)}, "after today"),
])
def test_an_earlier_date_needs_a_reason_and_cannot_be_in_the_future(shop, extra, fragment):
    review = draft(shop, entry(shop, **extra))
    assert any(fragment in issue for issue in review["issues"])
    before = balances(shop)
    with pytest.raises(Problem) as refused:
        approve(shop, review)
    assert refused.value.status == 422 and balances(shop) == before


@pytest.mark.parametrize("extra", [{"reason": ""}, {"reason": "x" * 501}, {"reason": 5},
                                   {"reason": "ok", "reference_date": "5 June"},
                                   {"reason": "ok", "reference_date": 20260101}])
def test_malformed_reason_or_date_is_refused_outright(shop, extra):
    with pytest.raises(Problem) as refused:
        draft(shop, entry(shop, **extra))
    assert refused.value.status == 422
