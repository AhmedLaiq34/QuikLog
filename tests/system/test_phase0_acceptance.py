"""What Phase 0 must do (docs/Phase 0 Docs/phase-0.md).

These were written before the code, as strict expected failures. Model replies here are
hand-written, to force exact situations. Recorded live replies are in tests/evals.
"""
import hashlib
import os
import sys
from uuid import uuid4

import psycopg
import pytest

from qwiklog.platform import manage
from tests.groq_stub import stub_groq
from tests.ask.scripted import aslam_balance, script

pytestmark = pytest.mark.anyio


@pytest.fixture
def groq(client, monkeypatch):
    return lambda reply: stub_groq(monkeypatch, reply)


def fact(value, source):
    return {"value": value, "source": source,
            "written": "digits" if any(c.isdigit() for c in source) else "words"}


def line(product, quantity=None, unit=None, price=None):
    return {"product": product, "terms": [], "quantity": quantity, "unit": unit, "unit_price_paisa": price}


def entry(kind, lines, party=None, paid=None):
    return {"kind": kind and {"value": kind["value"], "source": kind["source"]}, "lines": lines, "party": party,
            "party_terms": [], "paid_paisa": paid, "discount_paisa": None, "issues": []}


async def draft(client, text):
    response = await client.post("/api/drafts", json={"text": text})
    assert response.status_code == 201, response.text
    return response.json()


async def named(client, kind, name):
    catalog = (await client.get("/api/catalog")).json()
    return next(row["id"] for row in catalog[kind] if row["name"] == name)


# 0.2 Keep partial entries

NOOR = "Noor se 10 bottles khareedi 100 rupay each ki."
NOOR_LINE = line(None, fact("10", "10"), "bottles", fact(10000, "100 rupay each"))


@pytest.mark.parametrize(("party", "unit"), [("noor", "bottles"), ("Noor", "Bottles")])
async def test_case_difference_keeps_the_entry(client, groq, party, unit):
    groq(entry(fact("purchase", "khareedi"), [{**NOOR_LINE, "unit": unit}], party=party))
    result = await draft(client, NOOR)
    payload = result["payload"]
    assert (payload["kind"], payload["party_id"]) == ("purchase", await named(client, "parties", "Noor"))
    assert payload["lines"] == [{"product_id": None, "quantity": "10", "quoted_unit": "bottle", "unit_price_paisa": 10000}]
    # It then asks which product, and how much was paid.
    assert any("product" in issue for issue in result["issues"])
    assert any("cash" in issue for issue in result["issues"])


async def test_one_invented_phrase_blanks_only_that_field(client, groq):
    groq(entry(fact("purchase", "khareedi"), [NOOR_LINE], party="Kamran"))
    result = await draft(client, NOOR)
    assert result["payload"]["party_id"] is None
    assert result["payload"]["lines"][0]["quantity"] == "10"
    assert result["payload"]["lines"][0]["unit_price_paisa"] == 10000


async def test_missing_unit_keeps_the_quantity(client, groq):
    groq(entry(fact("sale", "becha"), [line("doodh", fact("2", "2"), None, fact(15000, "150 ka"))],
               party="Aslam"))
    payload = (await draft(client, "Aslam ko 2 doodh becha 150 ka"))["payload"]
    assert payload["lines"][0]["product_id"] == await named(client, "products", "Full Cream Milk 1 L")
    assert payload["lines"][0]["quantity"] == "2"
    assert payload["lines"][0]["unit_price_paisa"] is None  # 150 each, or for both? It must ask.
    assert payload["party_id"] == await named(client, "parties", "Aslam")
    assert any("one unit or the whole bill" in issue for issue in payload["issues"])


async def test_a_different_unit_that_was_said_still_blocks_the_figures(client, groq):
    words = "Aslam ko 2 packet doodh becha 150 rupay each"
    groq(entry(fact("sale", "becha"), [line("doodh", fact("2", "2"), "packet", fact(15000, "150 rupay each"))]))
    payload = (await draft(client, words))["payload"]
    assert (payload["lines"][0]["quantity"], payload["lines"][0]["unit_price_paisa"]) == (None, None)


# 0.5 Product Ask is separate from the experiment

async def test_ask_does_not_run_the_experiment(client, groq):
    response = await client.post("/api/ask", json={"question": "doodh kitna bacha hai?", "arm": "graph"})
    assert response.status_code == 422


# 0.6 Gateway hardening

async def test_viewer_cannot_spend_model_quota(client, groq):
    calls = groq({"operation": "stock", "entity": "doodh", "period": None, "unit": None, "whole_shop": False})
    token, viewer = uuid4().hex, uuid4()
    party = await named(client, "parties", "Aslam")
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop = conn.execute("SELECT shop_id FROM parties WHERE id = %s", (party,)).fetchone()[0]
        conn.execute("INSERT INTO shop_actors VALUES (%s, %s, 'viewer')", (shop, viewer))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (hashlib.sha256(token.encode()).hexdigest(), shop, viewer))
    headers = {"Authorization": f"Bearer {token}"}
    refused = [
        await client.post("/api/ask", json={"question": "doodh kitna bacha hai?"}, headers=headers),
        await client.post("/api/drafts", json={"text": NOOR}, headers=headers),
        await client.post("/api/transcribe", files={"audio": ("a.webm", b"x", "audio/webm")}, headers=headers),
    ]
    assert [response.status_code for response in refused] == [403, 403, 403]
    assert calls == []
    assert (await client.get("/api/summary", headers=headers)).status_code == 200  # the books stay readable


async def test_ready_reports_ready(client):
    assert (await client.get("/api/ready")).status_code == 200


@pytest.mark.parametrize(("name", "value", "failure"), [
    ("QWIKLOG_WRITER_DSN", "postgresql://qwiklog_writer:x@127.0.0.1:1/none", "database"),
    ("QWIKLOG_READER_DSN", "postgresql://qwiklog_reader:x@127.0.0.1:1/none", "database"),
    ("QWIKLOG_GATEWAY_DB", "/proc/none/gateway.sqlite3", "model budget store"),
    ("QWIKLOG_CONTINUATION_KEY_FILE", "/proc/none/continuation.key", "question follow-up key"),
])
async def test_ready_names_what_is_broken_while_health_stays_up(client, monkeypatch, name, value, failure):
    monkeypatch.setenv(name, value)
    response = await client.get("/api/ready")
    assert response.status_code == 503 and response.json()["detail"] == f"Not ready: {failure}."
    assert (await client.get("/api/health")).status_code == 200


async def test_a_shop_over_its_allowance_gets_a_clear_refusal(client, groq, monkeypatch):
    monkeypatch.setenv("QWIKLOG_SHOP_DAILY_TOKENS", "3000")  # room for one entry's two calls
    groq(CASH_SALE)
    await draft(client, CASH_WORDS)
    response = await client.post("/api/drafts", json={"text": CASH_WORDS})
    assert response.status_code == 429 and int(response.headers["Retry-After"]) > 3600
    assert "used today's model allowance" in response.json()["detail"]


# 0.7 Reservation calibration

CASH_SALE = entry(fact("sale", "becha"),
                  [line("doodh", fact("2", "2"), None, fact(15000, "150 rupay each"))],
                  paid=None)
CASH_WORDS = "2 doodh cash mein becha 150 rupay each"


async def test_chosen_model_is_the_default(client, groq):
    calls = groq(CASH_SALE)
    await draft(client, CASH_WORDS)
    assert calls[0]["model"] == "qwen/qwen3.8-27b"


async def test_three_entries_fit_in_one_minute(client, groq, monkeypatch):
    # Phase 0 required eight. The entry graph makes two or three calls an entry, and its plan accepts
    # two to three entries a minute (QWIKLOG_BUILD_PLAN.md section 10).
    monkeypatch.setenv("QWIKLOG_GROQ_MODEL", "qwen/qwen3.8-27b")
    groq(CASH_SALE)
    for _ in range(3):
        await draft(client, CASH_WORDS)


async def test_longest_allowed_entry_is_accepted(client, groq):
    groq(CASH_SALE)
    words = (CASH_WORDS + " " + "aur " * 1000)[:4000]
    await draft(client, words)


# 0.8 Shop provisioning

async def test_create_shop_starts_empty(client, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["manage", "create-shop", "--shop-name", "Naya Store"])
    assert manage.main() == 0
    token = capsys.readouterr().out.split()[-1]  # the token is the last thing printed
    headers = {"Authorization": f"Bearer {token}"}
    assert (await client.get("/api/catalog", headers=headers)).json() == {"products": [], "parties": []}
    assert (await client.get("/api/summary", headers=headers)).json()["cash_paisa"] == 0
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:  # the token itself is never stored
        stored = conn.execute("SELECT count(*) FROM shop_credentials WHERE token_hash = %s", (token,)).fetchone()
    assert stored == (0,)


async def test_seeding_without_a_token_is_refused(disposable_database, monkeypatch):
    monkeypatch.delenv("QWIKLOG_DEMO_TOKEN", raising=False)
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        try:
            with pytest.raises(ValueError):
                manage.seed(conn, manage.DEMO_SHOP_ID, manage.DEMO_ACTOR_ID, "Demo")
        finally:
            conn.rollback()

async def test_seeding_the_demo_twice_adds_nothing(disposable_database, monkeypatch):
    token, shop, actor = uuid4().hex, uuid4(), uuid4()
    monkeypatch.setenv("QWIKLOG_DEMO_TOKEN", token)
    counts = []
    for _ in range(2):
        with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
            manage.seed(conn, shop, actor, "Demo")
            counts.append(conn.execute(
                "SELECT (SELECT count(*) FROM products WHERE shop_id = %(s)s),"
                " (SELECT count(*) FROM parties WHERE shop_id = %(s)s),"
                " (SELECT count(*) FROM shop_credentials WHERE shop_id = %(s)s)", {"s": shop}).fetchone())
    assert counts == [(1, 2, 1), (1, 2, 1)]


# 0.9 Live path fixes. The "chai liye is a sale" check depends on the prompt, so it is live only.

CREDIT_WORDS = "Aslam ko do botal doodh udhaar diye."
CREDIT_SALE = entry(fact("sale", "diye"), [line("doodh", fact("2", "do"), "botal")], party="Aslam")


async def test_credit_words_with_blank_payment_are_flagged(client, groq):
    groq(CREDIT_SALE)
    # The ledger already asks about any blank payment. This is the entry reader noticing the words.
    issues = (await draft(client, CREDIT_WORDS))["payload"]["issues"]
    assert any("udhaar" in issue.lower() or "credit" in issue.lower() for issue in issues)


async def test_unpriced_sale_takes_the_catalogue_price(client, groq):
    groq(CREDIT_SALE)
    assert (await draft(client, CREDIT_WORDS))["payload"]["lines"][0]["unit_price_paisa"] == 15000


async def test_number_word_quantity_is_converted(client, groq):
    words = "نور سے دس بوتل دودھ خریدا"
    groq(entry(fact("purchase", "خریدا"), [line("دودھ", fact("دس", "دس"), "بوتل")], party="نور"))
    assert (await draft(client, words))["payload"]["lines"][0]["quantity"] == "10"


async def test_cash_sale_without_an_amount_is_paid_in_full(client, groq):
    groq(CASH_SALE)
    assert (await draft(client, CASH_WORDS))["payload"]["paid_paisa"] == 30000


async def test_abhi_missed_by_the_model_does_not_ask_for_a_period(client, monkeypatch):
    await named(client, "parties", "Aslam")
    script(monkeypatch, aslam_balance())
    response = await client.post("/api/ask", json={"question": "Aslam se abhi kitne paise lene hain?"})
    assert response.json()["status"] == "answered", response.text


# 0.10 No offline mode

async def test_without_a_key_nothing_substitutes_for_the_model(client):
    before = (await client.get("/api/summary")).json()
    for url, body in (("/api/drafts", {"text": NOOR}), ("/api/ask", {"question": "doodh kitna bacha hai?"})):
        response = await client.post(url, json=body)
        assert response.status_code == 503 and "not set up" in response.json()["detail"]
        assert "manual" not in response.json()["detail"]
    assert (await client.get("/api/summary")).json() == before


@pytest.mark.parametrize("status", [401, 403])
async def test_a_key_the_provider_refuses_fails_clearly(client, groq, monkeypatch, status):
    stub_groq(monkeypatch, {}, status=status)
    for url, body in (("/api/drafts", {"text": NOOR}), ("/api/ask", {"question": "doodh kitna bacha hai?"})):
        response = await client.post(url, json=body)
        assert response.status_code == 503 and "refused the model key" in response.json()["detail"]
