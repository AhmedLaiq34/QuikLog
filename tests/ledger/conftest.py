"""Real PostgreSQL fixtures. Each module gets a disposable database and each test a new shop."""

import os
from dataclasses import dataclass
from uuid import uuid4

import psycopg
import pytest

from qwiklog.platform.catalog import catalog
from qwiklog.platform.db import session
from qwiklog.platform.manage import seed


@dataclass
class Shop:
    token: str
    product_id: str
    customer_id: str
    supplier_id: str

    def session(self, *, readonly=False):
        return session(self.token, readonly=readonly)


@pytest.fixture
def new_shop(disposable_database):
    def provision():
        token = uuid4().hex
        with pytest.MonkeyPatch.context() as env:
            env.setenv("QWIKLOG_DEMO_TOKEN", token)
            with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
                seed(conn, uuid4(), uuid4(), "Ledger Test Shop")
        with session(token) as (conn, shop_id, _):
            items = catalog(conn, shop_id)
        product = next(p for p in items["products"] if "milk" in p["aliases"])
        customer = next(p for p in items["parties"] if p["role"] == "customer")
        supplier = next(p for p in items["parties"] if p["role"] == "supplier")
        return Shop(token, str(product["id"]), str(customer["id"]), str(supplier["id"]))

    return provision


@pytest.fixture
def shop(new_shop):
    return new_shop()
