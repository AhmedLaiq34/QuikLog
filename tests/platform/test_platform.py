import secrets
from uuid import uuid4

from psycopg import errors
import pytest

from qwiklog.errors import Problem
from qwiklog.platform.catalog import add_party, add_product, catalog
from qwiklog.platform.db import session


RICE = {"name": "Rice 1 kg", "unit": "bag", "sale_price_paisa": 24000, "aliases": ["chawal"]}
AISHA = {"name": "Aisha", "role": "customer", "aliases": ["Aisha Begum"]}


def test_credentials_and_role_bindings(tenants):
    for tenant in tenants:
        for readonly in (False, True):
            with session(tenant.token, readonly=readonly) as (conn, shop, actor):
                assert (shop, actor) == (tenant.shop, tenant.actor)
                row = conn.execute(
                    "SELECT current_setting('app.shop_id') AS shop, "
                    "current_setting('transaction_read_only') AS read_only, "
                    "has_table_privilege(current_user, 'shop_credentials', 'SELECT') "
                    "AS can_read_credentials"
                ).fetchone()
                assert row["shop"] == tenant.shop
                assert row["read_only"] == ("on" if readonly else "off")
                assert not row["can_read_credentials"]


@pytest.mark.parametrize("readonly", [True, False])
def test_invalid_token_rejected(tenants, readonly):
    for token in ("", secrets.token_hex(32)):
        with pytest.raises(Problem) as denied:
            with session(token, readonly=readonly):
                pytest.fail("An unknown token opened a session")
        assert denied.value.status == 401


def test_catalog_round_trip_and_isolation(tenants):
    first, second = tenants
    with session(first.token) as (conn, shop, _):
        product = add_product(conn, shop, RICE.copy())
        party = add_party(conn, shop, AISHA.copy())
        assert product == {"id": product["id"], **RICE, "base_unit": "bag"}
        assert party == {"id": party["id"], **AISHA}
    with session(first.token, readonly=True) as (conn, shop, _):
        assert catalog(conn, shop) == {"products": [product], "parties": [party]}

    with session(second.token) as (conn, shop, _):
        assert catalog(conn, shop) == {"products": [], "parties": []}
        other_product = add_product(conn, shop, RICE.copy())
        other_party = add_party(conn, shop, {**AISHA, "role": "supplier"})
        assert other_product["id"] != product["id"]
        assert other_party["id"] != party["id"]
    with session(second.token, readonly=True) as (conn, shop, _):
        assert catalog(conn, shop) == {"products": [other_product], "parties": [other_party]}


@pytest.mark.parametrize(
    ("create", "invalid"),
    [
        (add_product, {**RICE, "name": "  "}),
        (add_product, {**RICE, "unit": ""}),
        (add_product, {**RICE, "sale_price_paisa": -1}),
        (add_product, {**RICE, "sale_price_paisa": 10.25}),
        (add_product, {**RICE, "aliases": "chawal"}),
        (add_party, {**AISHA, "role": "cashier"}),
    ],
)
def test_invalid_catalog_entry_rolls_back_transaction(tenants, create, invalid):
    tenant, _ = tenants
    with pytest.raises(Problem) as denied:
        with session(tenant.token) as (conn, shop, _):
            add_product(conn, shop, RICE.copy())
            create(conn, shop, invalid)
    assert denied.value.status in (400, 422)
    with session(tenant.token, readonly=True) as (conn, shop, _):
        assert catalog(conn, shop) == {"products": [], "parties": []}


def test_reader_grants_and_write_rejection(tenants):
    tenant, _ = tenants
    with session(tenant.token, readonly=True) as (conn, _, _):
        for table in ("products", "parties"):
            for privilege in ("INSERT", "UPDATE", "DELETE", "TRUNCATE"):
                row = conn.execute(
                    "SELECT has_table_privilege(current_user, %s, %s) AS allowed",
                    (table, privilege),
                ).fetchone()
                assert not row["allowed"], (table, privilege)
    with pytest.raises((errors.ReadOnlySqlTransaction, errors.InsufficientPrivilege)):
        with session(tenant.token, readonly=True) as (conn, shop, _):
            conn.execute(
                "INSERT INTO parties (id, shop_id, name, role, aliases) "
                "VALUES (%s, %s, %s, %s, %s)",
                (uuid4(), shop, "Aisha", "customer", []),
            )


@pytest.mark.parametrize("readonly", [True, False])
def test_row_policy_binds_shop_to_authenticated_credential(tenants, readonly):
    first, second = tenants
    with session(second.token) as (conn, shop, _):
        add_product(conn, shop, RICE.copy())
        add_party(conn, shop, AISHA.copy())
    with session(first.token, readonly=readonly) as (conn, _, _):
        for context_shop in (first.shop, second.shop):
            conn.execute("SELECT set_config('app.shop_id', %s, true)", (context_shop,))
            assert conn.execute(
                "SELECT id FROM products WHERE shop_id = %s", (second.shop,)
            ).fetchall() == []
            assert conn.execute(
                "SELECT id FROM parties WHERE shop_id = %s", (second.shop,)
            ).fetchall() == []


@pytest.mark.parametrize("change_context", [True, False])
def test_writer_cannot_insert_for_another_shop(tenants, change_context):
    first, second = tenants
    with pytest.raises(errors.InsufficientPrivilege):
        with session(first.token) as (conn, _, _):
            if change_context:
                conn.execute("SELECT set_config('app.shop_id', %s, true)", (second.shop,))
            conn.execute(
                "INSERT INTO parties (id, shop_id, name, role, aliases) "
                "VALUES (%s, %s, %s, %s, %s)",
                (uuid4(), second.shop, "Unposted party", "supplier", []),
            )
    with session(second.token, readonly=True) as (conn, shop, _):
        assert catalog(conn, shop)["parties"] == []


def test_reporting_terms_expose_only_current_shop_products_and_customers(tenants):
    expected = {}
    for tenant in tenants:
        with session(tenant.token) as (conn, shop, _):
            product = add_product(conn, shop, RICE.copy())
            customer = add_party(conn, shop, AISHA.copy())
            add_party(conn, shop, {"name": "Noor", "role": "supplier", "aliases": ["Noor Co"]})
            expected[shop] = (product, customer)
    for tenant in tenants:
        with session(tenant.token, readonly=True) as (conn, shop, _):
            product, customer = expected[shop]
            products = conn.execute(
                "SELECT shop_id::text, entity_id::text, term FROM report_product_terms"
            ).fetchall()
            customers = conn.execute(
                "SELECT shop_id::text, entity_id::text, term FROM report_customer_terms"
            ).fetchall()
            for rows, item in ((products, product), (customers, customer)):
                assert {(row["shop_id"], row["entity_id"], row["term"]) for row in rows} == {
                    (shop, item["id"], term) for term in [item["name"], *item["aliases"]]
                }
