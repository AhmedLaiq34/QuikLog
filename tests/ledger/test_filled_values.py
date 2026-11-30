"""Values filled in by code are rechecked when the owner's draft is saved."""
from uuid import uuid4

import pytest

from qwiklog import ledger


@pytest.mark.parametrize(("change", "warning"), [
    ({"kind": "purchase"}, "catalogue sale price"),
    ({"paid_source": "total", "paid_paisa": 100}, "earlier total"),
])
def test_a_filled_value_that_no_longer_holds_blocks_approval(new_shop, change, warning):
    shop = new_shop()
    payload = {
        "kind": "sale", "party_id": shop.customer_id, "paid_paisa": 15000, "discount_paisa": 0, "issues": [],
        "lines": [{"product_id": shop.product_id, "quantity": "1", "unit_price_paisa": 15000,
                   "price_source": "catalogue"}], **change,
    }
    with shop.session() as (conn, shop_id, actor):
        draft = ledger.create_draft(conn, shop_id, actor, uuid4().hex, payload)
    assert any(warning in issue for issue in draft["issues"]), draft["issues"]
