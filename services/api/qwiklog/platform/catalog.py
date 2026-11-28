"""Shop catalogue used by both capture and reporting."""

from psycopg.errors import UniqueViolation
from qwiklog.capture.vocab import base_unit
from qwiklog.errors import Problem


def catalog(conn, shop_id):
    products = conn.execute(
        """SELECT id::text, name, unit, sale_price_paisa, aliases FROM public.products
           WHERE shop_id = %s ORDER BY lower(name), id""", (shop_id,)
    ).fetchall()
    parties = conn.execute(
        """SELECT id::text, name, role, aliases FROM public.parties
           WHERE shop_id = %s ORDER BY lower(name), role, id""", (shop_id,)
    ).fetchall()
    return {"products": [dict(p, base_unit=base_unit(p["unit"])) for p in products], "parties": parties}


def _text(value, field):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise Problem(422, f"{field} must be nonempty text.")
    return value.strip()


def _aliases(body):
    values = body.get("aliases", [])
    if not isinstance(values, list):
        raise Problem(422, "Aliases must be a list of names.")
    return list(dict.fromkeys(_text(value, "Each alias") for value in values))


def add_product(conn, shop_id, body):
    name = _text(body.get("name"), "Name")
    unit = _text(body.get("unit"), "Unit")
    price = body.get("sale_price_paisa")
    if type(price) is not int or not 0 <= price <= 2**63 - 1:
        raise Problem(422, "Sale price must be a nonnegative integer in paisa.")
    try:
        product = conn.execute(
            """INSERT INTO public.products (shop_id, name, unit, sale_price_paisa, aliases)
               VALUES (%s, %s, %s, %s, %s)
               RETURNING id::text, name, unit, sale_price_paisa, aliases""",
            (shop_id, name, unit, price, _aliases(body)),
        ).fetchone()
        return dict(product, base_unit=base_unit(product["unit"]))
    except UniqueViolation as exc:
        raise Problem(409, "A product with that name already exists in this shop.") from exc


def add_party(conn, shop_id, body):
    name = _text(body.get("name"), "Name")
    role = body.get("role")
    if role not in ("customer", "supplier"):
        raise Problem(422, "Party role must be customer or supplier.")
    try:
        return conn.execute(
            """INSERT INTO public.parties (shop_id, name, role, aliases)
               VALUES (%s, %s, %s, %s) RETURNING id::text, name, role, aliases""",
            (shop_id, name, role, _aliases(body)),
        ).fetchone()
    except UniqueViolation as exc:
        raise Problem(409, f"A {role} with that name already exists in this shop.") from exc
