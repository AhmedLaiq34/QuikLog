"""Phase 1 acceptance: the specification's own fixtures, run through the public API on fresh shops.

refinement/bookkeeping.md, "Reconciliation fixture": the sugar table (events 0 to 8), the refund branch and the
correction branch. Then the milk fixture of the payment workflow. Amounts in the specification are rupees and
here they are paisa (PKR 1 = 100). Every row of the table is checked after every event, and nothing in the
expectations was adjusted to what the code does.

A sale or purchase draft is made by the model in the product (POST /api/drafts), so the model's reply is the
shared stand-in (tests/groq_stub.py) and the draft is then written in full with PUT /api/drafts/{id}, exactly
as an owner checking the card would. Nothing here calls Groq."""
import os
from uuid import uuid4

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient

from qwiklog.main import app
from qwiklog.platform.manage import create_shop
from tests.groq_stub import stub_groq
from tests.ask.scripted import aslam_balance, script

pytestmark = pytest.mark.anyio

WORDS = {"purchase": "Sugar khareedi", "sale": "Sugar becha"}
SOURCE = {"purchase": "khareedi", "sale": "becha"}


@pytest.fixture
async def shop(disposable_database):
    """A shop with nothing in it: no opening cash, no stock, no debts. The PKR 2,000 is opened through the API."""
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        _, token = create_shop(conn, "Phase 1 acceptance")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as client:
        yield client


async def merchandise(client, monkeypatch, kind, lines, paid, party=None, discount=0):
    """A sale or purchase, drafted, written in full, approved, and the approval replayed."""
    stub_groq(monkeypatch, {"kind": {"value": kind, "source": SOURCE[kind]}, "lines": [], "party": None,
                            "party_terms": [], "paid_paisa": None, "discount_paisa": None, "issues": []})
    created = await client.post("/api/drafts", json={"text": WORDS[kind]})
    assert created.status_code == 201, created.text
    draft = created.json()
    payload = {"kind": kind, "lines": lines, "paid_paisa": paid, "party_id": party, "discount_paisa": discount,
               "issues": []}
    edited = await client.put(f"/api/drafts/{draft['id']}", json={"version": draft["version"], "payload": payload})
    assert edited.status_code == 200, edited.text
    assert edited.json()["issues"] == [], edited.json()["issues"]
    return await approve(client, edited.json())


async def approve(client, preview, replay=True):
    """The event id of an approval. Sending the same approval again must return the same receipt."""
    body = {"version": preview["version"], "key": uuid4().hex}
    first = await client.post(f"/api/drafts/{preview['id']}/confirm", json=body)
    assert first.status_code == 200, first.text
    if replay:
        again = await client.post(f"/api/drafts/{preview['id']}/confirm", json=body)
        assert again.status_code == 200 and again.json() == first.json()
    return first.json()["event_id"]


async def entry(client, body, issues=()):
    created = await client.post("/api/entries", json=body)
    assert created.status_code == 201, created.text
    assert created.json()["issues"] == list(issues), created.json()["issues"]
    return created.json()


async def settle(client, party, amount, invoice=None, tender="cash"):
    body = {"party_id": party, "amount_paisa": amount, "tender": tender} | ({"invoice_id": invoice} if invoice else {})
    created = await client.post("/api/settlements", json=body)
    assert created.status_code == 201 and created.json()["issues"] == [], created.text
    return await approve(client, created.json())


async def row(client, aslam, noor):
    """The five columns of the specification's table, from the public reports, with the books checked to balance."""
    summary = (await client.get("/api/summary")).json()
    stock = (await client.get("/api/reports/stock")).json()
    trial = (await client.get("/api/reports/trial-balance")).json()
    assert trial["total_paisa"] == 0
    units = sum(float(p["quantity"]) for p in stock["products"])
    assert units == int(units)
    assert stock["total_paisa"] == summary["inventory_paisa"]
    customer = (await client.get(f"/api/parties/{aslam}/statement")).json()["balance_paisa"]
    supplier = (await client.get(f"/api/parties/{noor}/statement")).json()["balance_paisa"]
    assert (customer, supplier) == (summary["receivable_paisa"], summary["payable_paisa"])  # the only parties
    assert (summary["bank_paisa"], summary["wallet_paisa"]) == (0, 0)
    return summary["cash_paisa"], str(int(units)), stock["total_paisa"], customer, supplier


# The specification's table, in paisa: cash, stock units, stock value, customer due, supplier due after each event.
TABLE = [
    (200000, "0", 0, 0, 0),             # 0 Confirm opening cash
    (100000, "10", 100000, 0, 0),       # 1 Buy 10 packets at 100, pay cash
    (100000, "20", 220000, 0, 120000),  # 2 Buy 10 at 120 from Noor on credit
    (130000, "14", 154000, 60000, 120000),  # 3 Sell Aslam 6 at 160, 60 discount, take 300 cash
    (130000, "16", 176000, 30000, 120000),  # 4 Aslam returns 2 resalable packets
    (155000, "16", 176000, 5000, 120000),   # 5 Receive 250 cash from Aslam against that invoice
    (105000, "16", 176000, 5000, 70000),    # 6 Pay Noor 500 cash against the second purchase
    (105000, "15", 165000, 5000, 70000),    # 7 Count 15 packets, approve one missing unit
    (101000, "15", 165000, 5000, 70000),    # 8 Pay 40 cash for shop cleaning
]


class Sugar:
    """The shop of the reconciliation fixture, brought to event 8 with every row of the table checked."""

    async def build(self, client, monkeypatch):
        self.client = client
        self.sugar = (await client.post("/api/products", json={
            "name": "Sugar", "unit": "packet", "sale_price_paisa": 16000})).json()["id"]
        self.aslam = (await client.post("/api/parties", json={"name": "Aslam", "role": "customer"})).json()["id"]
        self.noor = (await client.post("/api/parties", json={"name": "Noor", "role": "supplier"})).json()["id"]
        self.event = {}

        async def checked(n):
            assert await row(client, self.aslam, self.noor) == TABLE[n], f"event {n}"

        assert await row(client, self.aslam, self.noor) == (0, "0", 0, 0, 0)    # a shop with nothing in it
        opening = await entry(client, {"kind": "opening", "tenders": [{"tender": "cash", "amount_paisa": 200000}]})
        assert opening["total_paisa"] == 200000
        self.event[0] = await approve(client, opening)
        await checked(0)

        self.event[1] = await merchandise(client, monkeypatch, "purchase", [
            {"product_id": self.sugar, "quantity": "10", "unit_price_paisa": 10000}], 100000)
        await checked(1)
        self.event[2] = await merchandise(client, monkeypatch, "purchase", [
            {"product_id": self.sugar, "quantity": "10", "unit_price_paisa": 12000}], 0, self.noor)
        await checked(2)

        self.event[3] = await merchandise(client, monkeypatch, "sale", [
            {"product_id": self.sugar, "quantity": "6", "unit_price_paisa": 16000}], 30000, self.aslam,
            discount=6000)
        sale = (await client.get("/api/events/" + self.event[3])).json()
        assert (sale["total_paisa"], sale["paid_paisa"], sale["due_paisa"], sale["discount_paisa"]) == (
            90000, 30000, 60000, 6000)
        await checked(3)

        back = await entry(client, {"kind": "sales_return", "original_event_id": self.event[3],
                                    "lines": [{"original_line_no": 1, "quantity": "2", "condition": "resalable"}]})
        assert back["total_paisa"] == 30000 and (back["effects"]["credit_paisa"], back["effects"]["refund_paisa"]) == (
            30000, 0)                                       # reduces Aslam's debt by 300, refunds nothing
        self.event[4] = await approve(client, back)
        restored = (await client.get("/api/events/" + self.event[4])).json()
        assert [(r["account"], r["delta_paisa"]) for r in restored["journal"] if r["account"] == "inventory"] == [
            ("inventory", 22000)]                           # and restores 220 of stock cost
        await checked(4)

        self.event[5] = await settle(client, self.aslam, 25000, self.event[3])
        await checked(5)
        self.event[6] = await settle(client, self.noor, 50000, self.event[2])
        await checked(6)

        count = await entry(client, {"kind": "stock_count", "reason": "Shelf count",
                                     "lines": [{"product_id": self.sugar, "counted_quantity": "15"}]})
        assert [(s["before"], s["change"], s["after"]) for s in count["effects"]["stock"]] == [("16", "-1", "15")]
        self.event[7] = await approve(client, count)
        await checked(7)

        self.event[8] = await approve(client, await entry(client, {
            "kind": "expense", "category": "cleaning", "amount_paisa": 4000,
            "payments": [{"tender": "cash", "amount_paisa": 4000}], "note": "Shop cleaning"}))
        await checked(8)
        return self

    async def profit(self):
        return {name: line["paisa"] for name, line in (await self.client.get("/api/reports/profit")).json()["lines"].items()}

    async def books(self):
        return await row(self.client, self.aslam, self.noor)


async def test_the_sugar_fixture_matches_every_row_of_the_specification(shop, monkeypatch):
    fixture = await Sugar().build(shop, monkeypatch)
    # Net sales 600, net cost of goods sold 440, gross profit 160, shrinkage 110, cleaning 40, operating profit 10.
    assert await fixture.profit() == {
        "gross_sales": 90000, "sales_returns": 30000, "net_sales": 60000, "cogs": 44000, "gross_profit": 16000,
        "expenses": 4000, "shrinkage": 11000, "damage": 0, "purchase_return_variance": 0, "count_gains": 0,
        "operating_profit": 1000}
    report = (await shop.get("/api/reports/profit")).json()["lines"]["expenses"]["categories"]
    assert [(c["category"], c["paisa"]) for c in report] == [("cleaning", 4000)]
    # Closing cash, stock and receivables sum to 2,710; less the 700 payable, 2,000 opening equity plus the 10 profit.
    summary = (await shop.get("/api/summary")).json()
    assets = summary["cash_paisa"] + summary["inventory_paisa"] + summary["receivable_paisa"]
    assert assets == 271000 and assets - summary["payable_paisa"] == 201000 == 200000 + 1000
    accounts = {a["account"]: a["balance_paisa"] for a in (await shop.get("/api/reports/trial-balance")).json()["accounts"]}
    assert accounts["opening_equity"] == -200000
    # The summary agrees with the profit report (net of returns), and every posted event is visible, in order.
    assert (summary["net_sales_paisa"], summary["cogs_paisa"]) == (60000, 44000)
    kinds = [e["kind"] for e in reversed((await shop.get("/api/events", params={"limit": 20})).json()["events"])]
    assert kinds == ["opening", "purchase", "purchase", "sale", "sales_return", "customer_receipt",
                     "supplier_payment", "stock_count", "expense"]
    # Each tender's book closes where the table says, and the bank and wallet never moved.
    cash = (await shop.get("/api/reports/tenders/cash")).json()
    assert (cash["opening_paisa"], cash["closing_paisa"]) == (0, 101000) and cash["entries"][-1]["balance_paisa"] == 101000
    for tender in ("bank", "wallet"):
        assert (await shop.get(f"/api/reports/tenders/{tender}")).json()["closing_paisa"] == 0
    # The statements keep every document, settled or not, oldest first.
    aslam = (await shop.get(f"/api/parties/{fixture.aslam}/statement")).json()
    assert [(e["kind"], e["delta_paisa"], e["balance_paisa"], e["outstanding_paisa"]) for e in aslam["entries"]] == [
        ("sale", 60000, 60000, 5000), ("sales_return", -30000, 30000, None), ("customer_receipt", -25000, 5000, None)]
    noor = (await shop.get(f"/api/parties/{fixture.noor}/statement")).json()
    assert [(e["kind"], e["delta_paisa"], e["balance_paisa"], e["outstanding_paisa"]) for e in noor["entries"]] == [
        ("purchase", 120000, 120000, 70000), ("supplier_payment", -50000, 70000, None)]


async def test_the_refund_branch_after_event_8(shop, monkeypatch):
    fixture = await Sugar().build(shop, monkeypatch)
    before = await fixture.books()
    events_before = (await shop.get("/api/events", params={"limit": 100})).json()["events"]

    # One more resalable packet from the same invoice: its selling value is 150. The remaining 50 receivable is
    # cleared, 100 is refunded in cash and 110 of stock cost is restored.
    shown = await entry(shop, {"kind": "sales_return", "original_event_id": fixture.event[3],
                               "lines": [{"original_line_no": 1, "quantity": "1", "condition": "resalable"}],
                               "payments": [{"tender": "cash", "amount_paisa": 10000}]})
    assert shown["total_paisa"] == 15000
    assert (shown["effects"]["credit_paisa"], shown["effects"]["refund_paisa"]) == (5000, 10000)
    assert shown["effects"]["party"] == {"id": fixture.aslam, "name": "Aslam", "before": 5000, "change": -5000, "after": 0}
    assert shown["effects"]["tenders"] == [{"tender": "cash", "before": 101000, "change": -10000, "after": 91000}]
    assert [(s["before"], s["change"], s["after"]) for s in shown["effects"]["stock"]] == [("15", "1", "16")]
    assert await fixture.books() == before                  # a preview posts nothing

    key = uuid4().hex
    body = {"version": shown["version"], "key": key}
    first = await shop.post(f"/api/drafts/{shown['id']}/confirm", json=body)
    assert first.status_code == 200, first.text
    duplicate = await shop.post(f"/api/drafts/{shown['id']}/confirm", json=body)    # a duplicate submission
    assert duplicate.status_code == 200 and duplicate.json() == first.json()
    # Closing cash 910, stock 16 units worth 1,760, customer due zero, supplier due 700.
    assert await fixture.books() == (91000, "16", 176000, 0, 70000)
    receipt = (await shop.get("/api/events/" + first.json()["event_id"])).json()
    assert [(r["account"], r["delta_paisa"]) for r in receipt["journal"]] == [
        ("sales_returns", 15000), ("receivable", -5000), ("cash", -10000), ("inventory", 11000), ("cogs", -11000)]
    assert (receipt["total_paisa"], receipt["paid_paisa"], receipt["due_paisa"]) == (15000, 10000, 0)
    assert await fixture.profit() == {      # net sales 450, cost 330: the refund goes through the profit report too
        "gross_sales": 90000, "sales_returns": 45000, "net_sales": 45000, "cogs": 33000, "gross_profit": 12000,
        "expenses": 4000, "shrinkage": 11000, "damage": 0, "purchase_return_variance": 0, "count_gains": 0,
        "operating_profit": -3000}

    # Four more packets exceed the three remaining eligible units, and leave the totals unchanged.
    sale = (await shop.get("/api/events/" + fixture.event[3])).json()
    assert [(r["quantity"], r["remaining"]) for r in sale["returnable"]] == [("6", "3")]
    settled = await fixture.books()
    events_after = (await shop.get("/api/events", params={"limit": 100})).json()["events"]
    assert len(events_after) == len(events_before) + 1
    too_many = await entry(shop, {"kind": "sales_return", "original_event_id": fixture.event[3],
                                  "lines": [{"original_line_no": 1, "quantity": "4", "condition": "resalable"}],
                                  "payments": [{"tender": "cash", "amount_paisa": 60000}]},
                           issues=["Line 1: only 3 can still be returned from line 1."])
    assert too_many["total_paisa"] is None
    refused = await shop.post(f"/api/drafts/{too_many['id']}/confirm", json={"version": 1, "key": uuid4().hex})
    assert refused.status_code == 422, refused.text
    assert await fixture.books() == settled == (91000, "16", 176000, 0, 70000)
    assert (await shop.get("/api/events", params={"limit": 100})).json()["events"] == events_after


async def test_the_correction_branch_after_event_8(shop, monkeypatch):
    fixture = await Sugar().build(shop, monkeypatch)
    cleaning = fixture.event[8]

    # The cleaning cost PKR 30 and was entered as 40. Preview a linked reversal returning 40 to cash and a
    # replacement paying 30.
    made = await shop.post(f"/api/events/{cleaning}/correction", json={"reason": "Cleaning cost 30, not 40", "replace": True})
    assert made.status_code == 201, made.text
    reversal, replacement = made.json()["reversal"], made.json()["replacement"]
    assert reversal["issues"] == [] and reversal["total_paisa"] == 4000 and reversal["effects"]["dependents"] == []
    assert reversal["effects"]["tenders"] == [{"tender": "cash", "before": 101000, "change": 4000, "after": 105000}]
    assert replacement["kind"] == "expense" and replacement["input"]["amount_paisa"] == 4000
    assert await fixture.books() == TABLE[8]                # drafting posted nothing

    edited = await shop.put(f"/api/entries/{replacement['id']}", json={"version": 1, "entry": {
        **replacement["input"], "amount_paisa": 3000, "payments": [{"tender": "cash", "amount_paisa": 3000}]}})
    assert edited.status_code == 200 and edited.json()["issues"] == []
    replacement = edited.json()
    assert replacement["effects"]["tenders"] == [{"tender": "cash", "before": 105000, "change": -3000, "after": 102000}]

    alone = await shop.post(f"/api/drafts/{replacement['id']}/confirm", json={"version": replacement["version"],
                                                                            "key": uuid4().hex})
    assert alone.status_code == 409 and await fixture.books() == TABLE[8]   # a replacement cannot stand alone

    # Commit the two together.
    key = uuid4().hex
    body = {"version": reversal["version"], "key": key,
            "replacement": {"draft_id": replacement["id"], "version": replacement["version"]}}
    committed = await shop.post(f"/api/drafts/{reversal['id']}/confirm", json=body)
    assert committed.status_code == 200, committed.text
    receipt = committed.json()
    assert receipt["total_paisa"] == 4000 and receipt["replacement"]["total_paisa"] == 3000

    # Closing cash 1,020; operating profit 20; stock 1,650 + cash 1,020 + receivables 50 - payables 700 = 2,020.
    cash, units, value, customer, supplier = await fixture.books()
    assert (cash, units, value, customer, supplier) == (102000, "15", 165000, 5000, 70000)
    assert value + cash + customer - supplier == 202000
    profit = await fixture.profit()
    assert profit["operating_profit"] == 2000 and profit["expenses"] == 3000
    assert (profit["net_sales"], profit["cogs"], profit["gross_profit"], profit["shrinkage"]) == (
        60000, 44000, 16000, 11000)
    categories = (await shop.get("/api/reports/profit")).json()["lines"]["expenses"]["categories"]
    assert [(c["category"], c["paisa"]) for c in categories] == [("cleaning", 3000)]

    # Both the original expense and its correction stay visible, and each points to the other.
    listed = (await shop.get("/api/events", params={"limit": 4})).json()["events"]
    assert [e["kind"] for e in listed] == ["expense", "reversal", "expense", "stock_count"]
    assert [e["event_id"] for e in listed[:3]] == [receipt["replacement"]["event_id"], receipt["event_id"], cleaning]
    assert [e["total_paisa"] for e in listed[:3]] == [3000, 4000, 4000]
    original = (await shop.get("/api/events/" + cleaning)).json()
    assert (original["total_paisa"], original["reversed_by"], original["replaced_by"]) == (
        4000, receipt["event_id"], receipt["replacement"]["event_id"])
    reversed_ = (await shop.get("/api/events/" + receipt["event_id"])).json()
    assert reversed_["kind"] == "reversal" and reversed_["original_event_id"] == cleaning
    assert reversed_["reason"] == "Cleaning cost 30, not 40"
    assert (await shop.get("/api/events/" + receipt["replacement"]["event_id"])).json()["replaces_event_id"] == cleaning

    # Replaying the confirmation keeps the closing balance, and returns the same receipt.
    replay = await shop.post(f"/api/drafts/{reversal['id']}/confirm", json=body)
    assert replay.status_code == 200 and replay.json() == receipt
    assert await fixture.books() == (102000, "15", 165000, 5000, 70000)
    assert (await fixture.profit())["operating_profit"] == 2000
    assert (await shop.get("/api/events", params={"limit": 100})).json()["events"][:3] == listed[:3]
    assert len((await shop.get("/api/events", params={"limit": 100})).json()["events"]) == 11
    # The same key with another replacement is refused, and so is correcting the same entry twice.
    assert (await shop.post(f"/api/drafts/{reversal['id']}/confirm", json={
        "version": 1, "key": key})).status_code == 409
    again = (await shop.post(f"/api/events/{cleaning}/correction", json={"reason": "again", "replace": False})).json()
    assert again["reversal"]["issues"] == ["This entry was already reversed."]


async def test_the_milk_fixture_noors_partial_purchase_and_aslams_200_balance(client, monkeypatch):
    """The payment workflow on a seeded shop (PKR 1,000 in cash): 10 bottles from Noor at 100 on credit, 2 bottles
    to Aslam at 150 on credit, Aslam pays 100 and the shop pays Noor 400 against it."""
    catalog = (await client.get("/api/catalog")).json()
    parties = {p["name"]: p["id"] for p in catalog["parties"]}
    milk = next(p["id"] for p in catalog["products"] if "milk" in p["aliases"])
    purchase = await merchandise(client, monkeypatch, "purchase", [
        {"product_id": milk, "quantity": "10", "unit_price_paisa": 10000}], 0, parties["Noor"])
    sale = await merchandise(client, monkeypatch, "sale", [
        {"product_id": milk, "quantity": "2", "unit_price_paisa": 15000}], 0, parties["Aslam"])
    assert (await client.get(f"/api/parties/{parties['Aslam']}/statement")).json()["balance_paisa"] == 30000
    assert (await client.get(f"/api/parties/{parties['Noor']}/statement")).json()["balance_paisa"] == 100000

    receipt = await settle(client, parties["Aslam"], 10000, sale)
    await settle(client, parties["Noor"], 40000, purchase)
    aslam = (await client.get(f"/api/parties/{parties['Aslam']}/statement")).json()
    noor = (await client.get(f"/api/parties/{parties['Noor']}/statement")).json()
    assert aslam["balance_paisa"] == 20000                  # Aslam's PKR 200 balance
    assert [(e["kind"], e["delta_paisa"], e["outstanding_paisa"]) for e in aslam["entries"]] == [
        ("sale", 30000, 20000), ("customer_receipt", -10000, None)]
    assert noor["balance_paisa"] == 60000                   # what is left of Noor's partial purchase
    assert [(e["kind"], e["delta_paisa"], e["outstanding_paisa"]) for e in noor["entries"]] == [
        ("purchase", 100000, 60000), ("supplier_payment", -40000, None)]
    totals = (await client.get("/api/summary")).json()
    assert (totals["receivable_paisa"], totals["payable_paisa"], totals["cash_paisa"], totals["inventory_paisa"]) == (
        20000, 60000, 70000, 80000)
    assert totals["stock"][0]["quantity"] == "8" and (totals["net_sales_paisa"], totals["cogs_paisa"]) == (30000, 20000)
    assert (await client.get("/api/reports/trial-balance")).json()["total_paisa"] == 0
    assert (await client.get("/api/events/" + receipt)).json()["allocations"][0]["invoice_id"] == sale

    # Ask reads the same books, through a scripted agent (no model is called).
    script(monkeypatch, aslam_balance())
    answer = (await client.post("/api/ask", json={"question": "aaj Aslam ka kitna udhaar baqi hai?"})).json()
    assert (answer["status"], answer["figures"][0]["raw"]) == ("answered", 20000)


async def test_the_milk_return_fixture_of_the_build_plan(client, monkeypatch):
    """Build plan section 8: start with PKR 1,000 cash and no stock. Buy 10 bottles of milk at 100 from Noor on
    credit, sell 2 at 150 to Aslam on credit, receive 100 from Aslam, pay Noor 400, credit Aslam for one returned
    bottle, record a 20 expense paid in cash. Expect 9 bottles worth 900, cash 680, receivable 50, payable 600,
    net sales 150, cost of goods sold 100, gross profit 50, operating profit 30."""
    catalog = (await client.get("/api/catalog")).json()
    parties = {p["name"]: p["id"] for p in catalog["parties"]}
    milk = next(p["id"] for p in catalog["products"] if "milk" in p["aliases"])
    purchase = await merchandise(client, monkeypatch, "purchase", [
        {"product_id": milk, "quantity": "10", "unit_price_paisa": 10000}], 0, parties["Noor"])
    sale = await merchandise(client, monkeypatch, "sale", [
        {"product_id": milk, "quantity": "2", "unit_price_paisa": 15000}], 0, parties["Aslam"])
    await settle(client, parties["Aslam"], 10000, sale)
    await settle(client, parties["Noor"], 40000, purchase)
    back = await entry(client, {"kind": "sales_return", "original_event_id": sale,
                                "lines": [{"original_line_no": 1, "quantity": "1", "condition": "resalable"}]})
    assert back["total_paisa"] == 15000 and (back["effects"]["credit_paisa"], back["effects"]["refund_paisa"]) == (
        15000, 0)                                           # the 150 credits Aslam's open 200; nothing is refunded
    await approve(client, back)
    await approve(client, await entry(client, {
        "kind": "expense", "category": "other", "note": "Milk fixture expense", "amount_paisa": 2000,
        "payments": [{"tender": "cash", "amount_paisa": 2000}]}))

    totals = (await client.get("/api/summary")).json()
    assert (totals["cash_paisa"], totals["inventory_paisa"], totals["receivable_paisa"], totals["payable_paisa"]) == (
        68000, 90000, 5000, 60000)
    assert totals["stock"][0]["quantity"] == "9"
    profit = {name: line["paisa"] for name, line in (await client.get("/api/reports/profit")).json()["lines"].items()}
    assert (profit["net_sales"], profit["cogs"], profit["gross_profit"], profit["operating_profit"]) == (
        15000, 10000, 5000, 3000)
    assert (await client.get("/api/reports/trial-balance")).json()["total_paisa"] == 0
