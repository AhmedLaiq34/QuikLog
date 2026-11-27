"""Offline development checks with fictional shop vocabulary."""

import pytest

from qwiklog.capture.offline import extract_offline


@pytest.fixture
def catalog():
    return {
        "products": [
            {"id": "milk", "name": "Full Cream Milk 1 L", "unit": "bottle",
             "aliases": ["milk", "doodh", "دودھ"], "sale_price_paisa": 15000},
            {"id": "sugar", "name": "Loose sugar", "unit": "kg", "aliases": ["چینی", "cheeni"],
             "sale_price_paisa": 15000},
        ],
        "parties": [
            {"id": "a", "name": "Aslam", "role": "customer", "aliases": ["اسلم"]},
            {"id": "n", "name": "Noor", "role": "supplier", "aliases": ["نور"]},
        ],
    }


@pytest.mark.parametrize(("words", "kind", "product", "quantity", "price", "party", "paid"), [
    ("Bought 10 bottles of milk from Noor at PKR 100 each", "purchase", "milk", "10", 10000, "n", None),
    ("Bought 10 milk bottles at 100 rupees per bottle.", "purchase", "milk", "10", 10000, None, None),
    ("Sold 2 bottles of milk to Aslam at PKR 150 each on credit", "sale", "milk", "2", 15000, "a", 0),
    ("Aslam ko do botal doodh udhaar diye.", "sale", "milk", "2", 15000, "a", 0),
    ("Noor se das botal doodh 100 rupay fi botal khareeda.", "purchase", "milk", "10", 10000, "n", None),
    ("اسلم کو ۲ بوتلیں دودھ ادھار بیچا۔", "sale", "milk", "2", 15000, "a", 0),
    ("آدھا کلو چینی، ڈیڑھ سو روپے فی کلو، نقد بیچی۔", "sale", "sugar", "0.5", 15000, None, 7500),
    ("SOLD １ Full Cream Milk 1 L at Rs. 100.99 each for cash.", "sale", "milk", "1", 10099, None, 10099),
    ("Sold 0.5 kg cheeni at PKR 1.01 per kilogram in cash", "sale", "sugar", "0.5", 101, None, 51),
])
def test_complete_readings(catalog, words, kind, product, quantity, price, party, paid):
    assert extract_offline(words, catalog) == {
        "kind": kind, "lines": [{"product_id": product, "quantity": quantity, "unit_price_paisa": price}],
        "party_id": party, "paid_paisa": paid, "discount_paisa": 0, "issues": [],
    }


@pytest.mark.parametrize("words", [
    "Sold 2 bottles of milk to Aslam at PKR 150",
    "Sold 2 bottles of milk to Aslam at PKR 150 total on credit",
    "Sold 2 cases of milk at PKR 150 each",
    "Sold 2 bottles of milk at PKR 150 per case",
    "Sold 1 cheeni at PKR 20 per kilo",
    "Sold 2 kg cheeni at PKR 150 each",
    "Sold 2 bottles of milk at PKR 1,500 each",
    "Sold 2 bottles of milk at PKR 1, 500 each",
    "Sold 2 bottles of milk at PKR -150 each",
    "Sold 2 bottles of milk at PKR 150.001 each",
    "Sold -2 bottles of milk at PKR 150 each",
    "Sold 2.5.5 bottles of milk",
    "Sold 2-5 bottles of milk",
    "Sold 2 ½ bottles of milk",
    "Sold 2¹ bottles of milk",
    "Sold 2 bottles of milk to Aslam on credit?",
    "Sold 2 bottles of milk to Aslam yesterday on credit",
    "Sold 2 bottles of milk to Aslam on credit except one",
    "Sold 2 bottles of milk to Aslam, discount 50, on credit",
    "Sold 2 bottles of milk to Aslam, 100 cash, rest on credit",
    "Sold 2 bottles of milk for cash and another on credit",
    "Sold 2 bottles of milk at PKR 150 each. Returned one.",
    "Sold 2 bottles of milk and 1 kg cheeni for cash",
    "Sold 2 bottles of milk to Noor on credit",
    "Bought 2 bottles of milk from Aslam at PKR 100 each",
    "Aslam ko 2 botal doodh diya.",
    "Do not record this sale. Sold 2 bottles of milk to Aslam on credit",
    "Ali ke khate mein paanch sau.",
])
def test_unrepresentable_words_hold_review(catalog, words):
    assert extract_offline(words, catalog)["issues"]


def test_purchase_never_uses_selling_price(catalog):
    draft = extract_offline("Bought 2 bottles of milk from Noor", catalog)
    assert draft["lines"][0]["unit_price_paisa"] is None
    assert draft["paid_paisa"] is None


@pytest.mark.parametrize("item", ["milk", "bottles of milk"])
def test_duplicate_product_requires_selection(catalog, item):
    catalog["products"].append({**catalog["products"][0], "id": "skimmed", "unit": "packet"})
    draft = extract_offline(f"Sold 2 {item} to Aslam on credit", catalog)
    assert draft["lines"][0]["product_id"] is None
    assert draft["issues"]


def test_same_role_party_collision(catalog):
    catalog["parties"].append({**catalog["parties"][0], "id": "a2"})
    draft = extract_offline("Sold 2 bottles of milk to Aslam on credit", catalog)
    assert draft["party_id"] is None
    assert draft["issues"]


def test_cross_role_party_name_is_resolved_from_direction(catalog):
    catalog["parties"].append({**catalog["parties"][1], "aliases": ["Aslam"], "id": "a-supplier"})
    draft = extract_offline("Bought 2 bottles of milk from Aslam at PKR 100 each", catalog)
    assert draft["party_id"] == "a-supplier"
    assert draft["issues"] == []
