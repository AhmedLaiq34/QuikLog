"""Record lookup offers the shop's own records for differently spelled words, and no other shop's."""
import json
import os
from pathlib import Path

import psycopg
import pytest
from psycopg.rows import dict_row

from qwiklog.platform import manage
from qwiklog.platform.catalog import add_party, add_product
from qwiklog.platform.db import session
from qwiklog.vocabulary.lookup import find

CATALOG = json.loads((Path(__file__).resolve().parents[2] / "evals" / "catalog" / "dev-1.json").read_text("utf-8"))
TEAS = ["Red Tea 95 g", "Red Tea 190 g"]
ASLAMS = ["Aslam Khan", "Aslam Baig"]


def _shop(products, parties):
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        _, token = manage.create_shop(conn, "Lookup shop")
    with session(token, capability="catalogue.write") as (conn, shop, _):
        for product in products:
            add_product(conn, shop, product)
        for party in parties:
            add_party(conn, shop, party)
    return shop, token


@pytest.fixture(scope="module")
def shops(disposable_database):
    teas = [{"name": name, "unit": "packet", "sale_price_paisa": 25000, "aliases": ["laal chai"]} for name in TEAS]
    aslams = [{"name": name, "role": "customer", "aliases": []} for name in ASLAMS]
    other = _shop([{"name": "Other Doodh", "unit": "bottle", "sale_price_paisa": 1, "aliases": ["doodh", "دودھ"]}],
                  [{"name": "Aslam Other", "role": "customer", "aliases": ["aslam"]}])
    return _shop(CATALOG["products"] + teas, CATALOG["parties"] + aslams), other


def search(shops, *requests):
    with session(shops[0][1], readonly=True) as (conn, shop, _):
        return find(conn, shop, list(requests))


def names(records):
    return [record["name"] for record in records]


def test_a_different_spelling_finds_the_record_through_its_alias(shops):
    found, = search(shops, ("product", ["dudh"]))
    assert names(found) == ["Milk"]
    assert found[0] == {"id": found[0]["id"], "name": "Milk", "unit": "bottle",
                        "sale_price_paisa": 15000, "exact": False}


def test_each_request_gets_its_own_list_in_order(shops):
    teas, aslams, nothing = search(shops, ("product", ["laal chai", "chai"]), ("customer", ["aslam"]),
                                   ("product", ["zzqx"]))
    assert set(TEAS) <= set(names(teas))
    assert set(names(aslams)) == {"Aslam", *ASLAMS} and names(aslams)[0] == "Aslam"
    assert [record["exact"] for record in aslams] == [True, False, False]
    assert aslams[0]["unit"] is None and aslams[0]["sale_price_paisa"] is None
    assert nothing == []
    assert set(TEAS) <= set(names(search(shops, ("product", ["chai"]))[0]))


def test_a_role_never_offers_the_other_role(shops):
    suppliers, customers = search(shops, ("supplier", ["aslam", "noor"]), ("customer", ["noor"]))
    assert names(suppliers) == ["Noor"] and customers == []
    with pytest.raises(ValueError):
        search(shops, ("shop", ["noor"]))


def test_urdu_words_find_the_record_they_equal(shops):
    # In a C-locale database pg_trgm ignores Urdu letters, so only this equality is promised.
    milk, aslam = search(shops, ("product", ["دودھ"]), ("customer", ["اسلم"]))
    assert (milk[0]["name"], milk[0]["exact"]) == ("Milk", True)
    assert (aslam[0]["name"], aslam[0]["exact"]) == ("Aslam", True)


def test_exact_matches_come_first_and_at_most_eight_are_offered(shops):
    with session(shops[0][1], capability="catalogue.write") as (conn, shop, _):
        for number in range(10):
            add_party(conn, shop, {"name": f"Rashid {number}", "role": "customer", "aliases": []})
        add_party(conn, shop, {"name": "Zubair", "role": "customer", "aliases": ["  RASHID "]})
    found, = search(shops, ("customer", ["rashid"]))
    assert len(found) == 8
    assert (found[0]["name"], found[0]["exact"]) == ("Zubair", True)
    assert not any(record["exact"] for record in found[1:])


def test_search_words_are_untrusted(shops):
    hostile, many, long, empty = search(
        shops, ("product", ["'; DROP TABLE products; --", "%", "do\x00odh"]),
        ("product", ["zzqx"] * 12 + ["doodh"]), ("product", ["doodh " + "z" * 5000]), ("product", ["", "  "]))
    assert names(hostile) == ["Milk"] and hostile[0]["exact"]
    assert many == [] and empty == []
    assert all(not record["exact"] for record in long)


def test_another_shops_records_never_appear(shops):
    (shop, _), (other, other_token) = shops
    requests = [("product", ["doodh", "دودھ"]), ("customer", ["aslam"])]
    products, parties = search(shops, *requests)
    assert "Other Doodh" not in names(products) and "Aslam Other" not in names(parties)
    # Row-level security holds even if the code were handed the wrong shop...
    with session(shops[0][1], readonly=True) as (conn, _, _):
        assert find(conn, other, requests) == [[], []]
    # ...and the shop filter holds on a connection that row-level security does not restrict.
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row) as conn:
        assert find(conn, shop, requests) == [products, parties]
    with session(other_token, readonly=True) as (conn, _, _):
        assert [names(found) for found in find(conn, other, requests)] == [["Other Doodh"], ["Aslam Other"]]
