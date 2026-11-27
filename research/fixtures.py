"""Development receipts and local reporting-view projections."""
from dataclasses import dataclass
from datetime import date
import re
import sqlite3

from .manifest import SHOP_ID


def uid(group, number):
    return f"{group}0000000-0000-4000-8000-{number:012d}"


def product(n, name, unit, price, *aliases):
    return dict(id=uid(2, n), name=name, unit=unit, sale_price_paisa=price, aliases=list(aliases))


def party(n, name, role, *aliases):
    return dict(id=uid(3, n), name=name, role=role, aliases=list(aliases))


PRODUCTS = {
    "milk": product(1, "Full Cream Milk 1 L", "bottle", 15000, "milk", "doodh", "دودھ"),
    "tea95": product(2, "Red Tea 95 g", "packet", 20000, "95 g tea", "95 gram chai", "۹۵ گرام چائے", "red tea", "laal chai", "لال چائے"),
    "tea190": product(3, "Red Tea 190 g", "packet", 37000, "190 g tea", "190 gram chai", "۱۹۰ گرام چائے", "red tea", "laal chai", "لال چائے"),
    "rice": product(4, "Basmati Rice 1 kg", "bag", 30000, "rice", "chawal", "چاول"),
}
PARTIES = {
    "khan": party(1, "Aslam Khan", "customer", "اسلم خان", "aslam", "اسلم"),
    "baig": party(2, "Aslam Baig", "customer", "اسلم بیگ", "aslam", "اسلم"),
    "sana": party(3, "Sana Ali", "customer", "Sana", "ثنا", "ثنا علی"),
    "noor": party(4, "Noor Supply", "supplier", "Noor", "نور"),
}
CATALOG = {"products": list(PRODUCTS.values()), "parties": list(PARTIES.values())}


@dataclass(frozen=True)
class Receipt:
    number: int
    day: str
    kind: str
    # Each line specifies SKU, quantity and actual unit price in paisa.
    lines: tuple[tuple[str, int, int], ...]
    party: str | None = None
    paid: int = 0
    discount: int = 0


BASE = (
    Receipt(1, "2026-11-14", "purchase", (("milk", 32, 10000), ("rice", 12, 20000),
                                          ("tea95", 30, 13000), ("tea190", 10, 20000)), "noor"),
    Receipt(2, "2026-11-15", "sale", (("tea95", 1, 20000),), paid=20000),
    Receipt(3, "2026-11-16", "sale", (("tea95", 2, 20000),), "sana", discount=1000),
    Receipt(4, "2026-11-22", "sale", (("tea95", 1, 20000),), paid=20000),
    Receipt(5, "2026-11-23", "sale", (("tea95", 3, 20000),), "baig"),
    Receipt(6, "2026-11-25", "sale", (("rice", 2, 30000),), "khan"),
    Receipt(7, "2026-11-26", "sale", (("milk", 3, 15000),), "sana", paid=30000),
    Receipt(8, "2026-11-27", "sale", (("milk", 1, 15000), ("milk", 1, 15000), ("rice", 1, 30000)), "khan", paid=5000),
    Receipt(9, "2026-11-27", "sale", (("tea95", 1, 20000),), "sana"),
    Receipt(10, "2026-11-28", "sale", (("milk", 1, 15000),), "khan"),
    Receipt(11, "2026-11-20", "sale", (("tea190", 2, 37000),), "baig"),
)
ADDED = (
    Receipt(12, "2026-11-20", "sale", (("tea95", 1, 30000),), "sana", paid=5000),
    Receipt(13, "2026-11-26", "sale", (("rice", 3, 30000),), "khan", paid=10000),
    Receipt(14, "2026-11-27", "sale", (("milk", 2, 15000),), "khan", paid=5000),
)
SNAPSHOTS = {"base": BASE, "changed": BASE + ADDED}
# Independently calculated from receipts, in units or paisa respectively.
EXPECTED = {
    "s1": (27, 25), "s2": (23, 22), "s3": (9, 6),
    "v1": (2, 4), "v2": (59000, 89000), "v3": (0, 3),
    "b1": (115000, 220000), "b2": (54000, 79000), "p1": (27, 25),
}
GOLD_FIELDS = {
    "stock": ("report_stock_moves", "product_id", "quantity"),
    "quantity": ("report_sale_lines", "product_id", "quantity"),
    "net": ("report_sale_lines", "product_id", "net_paisa"),
    "balance": ("report_customer_entries", "party_id", "delta_paisa"),
}


class Fixture:
    def __init__(self, receipts):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = lambda cur, row: dict(zip((col[0] for col in cur.description), row))
        self.db.executescript("""
            CREATE TABLE report_stock_moves(shop_id TEXT, event_id TEXT, business_date TEXT, product_id TEXT, quantity INTEGER);
            CREATE TABLE report_sale_lines(shop_id TEXT, event_id TEXT, business_date TEXT, product_id TEXT, quantity INTEGER, net_paisa INTEGER);
            CREATE TABLE report_customer_entries(shop_id TEXT, event_id TEXT, business_date TEXT, party_id TEXT, delta_paisa INTEGER);
            CREATE TABLE report_product_terms(shop_id TEXT, entity_id TEXT, term TEXT);
            CREATE TABLE report_customer_terms(shop_id TEXT, entity_id TEXT, term TEXT);
        """)
        for table, entities in (("report_product_terms", PRODUCTS.values()), ("report_customer_terms", PARTIES.values())):
            for entity in entities:
                if entity.get("role") == "supplier":
                    continue
                self.db.executemany(f"INSERT INTO {table} VALUES (?,?,?)", [
                    (SHOP_ID, entity["id"], term) for term in [entity["name"], *entity["aliases"]]
                ])
        for receipt in receipts:
            self._project(receipt)
        self.db.execute("PRAGMA query_only = ON")

    def _project(self, receipt):
        prefix = (SHOP_ID, uid(4, receipt.number), receipt.day)
        net = 0
        for key, quantity, price in receipt.lines:
            product_id = PRODUCTS[key]["id"]
            movement = quantity if receipt.kind == "purchase" else -quantity
            self.db.execute("INSERT INTO report_stock_moves VALUES (?,?,?,?,?)", (*prefix, product_id, movement))
            if receipt.kind == "sale":
                # The only discounted pilot receipt has one line.
                if receipt.discount and len(receipt.lines) != 1:
                    raise ValueError("Split the discount explicitly for a multi-line fixture")
                line_net = price * quantity - receipt.discount
                self.db.execute("INSERT INTO report_sale_lines VALUES (?,?,?,?,?,?)", (*prefix, product_id, quantity, line_net))
                net += line_net
        if receipt.kind == "sale" and net > receipt.paid:
            self.db.execute("INSERT INTO report_customer_entries VALUES (?,?,?,?,?)",
                            (*prefix, PARTIES[receipt.party]["id"], net - receipt.paid))

    def execute(self, sql, params):
        bound = {key: value.isoformat() if isinstance(value, date) else value for key, value in params.items()}
        return self.db.execute(re.sub(r"%\((\w+)\)s", r":\1", sql), bound)

    def gold(self, family, snapshot):
        if not family.entity:
            return {"status": family.status, "options": family.options}
        relation, dimension, measure = GOLD_FIELDS[family.metric]
        entity = (PARTIES if family.metric == "balance" else PRODUCTS)[family.entity]
        sql = f"""SELECT event_id, business_date, sum({measure}) AS amount, count(*) AS row_count FROM {relation}
                  WHERE shop_id = :shop AND {dimension} = :entity
                    AND (:start IS NULL OR business_date >= :start) AND business_date < :end
                  GROUP BY event_id, business_date"""
        rows = self.db.execute(sql, {"shop": SHOP_ID, "entity": entity["id"],
                                     "start": family.start, "end": family.end}).fetchall()
        value = EXPECTED[family.id][0 if snapshot == "base" else 1]
        if sum(row["amount"] for row in rows) != value:
            raise ValueError(f"Reference SQL disagrees with receipt arithmetic for {snapshot}/{family.id}")
        return {"status": family.status, "entity_id": entity["id"], "entity_name": entity["name"],
                "value": value, "unit": "paisa" if family.metric in {"net", "balance"} else entity["unit"],
                "start": family.start, "end": family.end, "row_count": sum(row["row_count"] for row in rows),
                "evidence": sorted(row["event_id"] for row in rows),
                "dates": {row["event_id"]: row["business_date"] for row in rows}}

    def close(self):
        self.db.close()
