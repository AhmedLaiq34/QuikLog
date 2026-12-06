"""Isolated tenant fixtures for the migrated PostgreSQL database."""

from dataclasses import dataclass
import hashlib
import os
import secrets
from uuid import uuid4

import psycopg
import pytest


@dataclass(frozen=True)
class Tenant:
    shop: str
    actor: str
    token: str


@pytest.fixture
def tenants():
    dsn_names = (
        "QWIKLOG_MIGRATOR_DSN",
        "QWIKLOG_WRITER_DSN",
        "QWIKLOG_READER_DSN",
    )
    missing = [name for name in dsn_names if not os.environ.get(name)]
    if missing:
        pytest.skip("PostgreSQL integration tests require " + ", ".join(missing))

    migrator = os.environ["QWIKLOG_MIGRATOR_DSN"]
    shops = tuple(
        Tenant(str(uuid4()), str(uuid4()), secrets.token_hex(32)) for _ in range(2)
    )
    with psycopg.connect(migrator) as conn:
        for tenant in shops:
            conn.execute(
                "INSERT INTO shops (id, name) VALUES (%s, %s)",
                (tenant.shop, f"Test shop {tenant.shop}"),
            )
            conn.execute(
                "INSERT INTO shop_credentials (shop_id, actor_id, token_hash) "
                "VALUES (%s, %s, %s)",
                (tenant.shop, tenant.actor, hashlib.sha256(tenant.token.encode()).hexdigest()),
            )
    try:
        yield shops
    finally:
        with psycopg.connect(migrator) as conn:
            for tenant in shops:
                for audit_table in ("interpretation_steps", "interpretations", "questions"):
                    conn.execute(f"DELETE FROM {audit_table} WHERE shop_id = %s", (tenant.shop,))
                conn.execute("DELETE FROM products WHERE shop_id = %s", (tenant.shop,))
                conn.execute("DELETE FROM parties WHERE shop_id = %s", (tenant.shop,))
                conn.execute("DELETE FROM shop_credentials WHERE shop_id = %s", (tenant.shop,))
                conn.execute("DELETE FROM shops WHERE id = %s", (tenant.shop,))
