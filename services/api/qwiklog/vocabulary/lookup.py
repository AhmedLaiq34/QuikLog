"""Offer the shop's records that resemble a model's search words.

The search words are untrusted: they are capped and only ever sent as query parameters. Run on the
reader connection inside the shop's session, so row-level security applies as well as the shop filter.
"""
from qwiklog.capture.vocab import normalize

LIMIT = 8
MAX_TERMS = 12  # further terms of a request are ignored
MAX_TERM_LENGTH = 100  # longer terms are cut
# Low enough that "dudh" finds the alias "doodh" (0.22). The records are only offered, never chosen here.
THRESHOLD = 0.2

# Scored here, not filtered: pg_trgm ignores non-ASCII letters in a C-locale database, so an exact
# Urdu match can score 0 and is found in Python instead.
# shortcut: every record of the kind is read for each request; filter in SQL if a catalogue grows to
# many thousands.
_SCORE = ("(SELECT max(public.similarity(term, label)) FROM unnest(%s::text[]) AS term,"
          " unnest(array_prepend(r.name, r.aliases)) AS label) AS score")
_PRODUCTS = ("SELECT r.id::text AS id, r.name, r.unit, r.sale_price_paisa, r.aliases, " + _SCORE +
             " FROM public.products AS r WHERE r.shop_id = %s")
_PARTIES = ("SELECT r.id::text AS id, r.name, NULL AS unit, NULL AS sale_price_paisa, r.aliases, " + _SCORE +
            " FROM public.parties AS r WHERE r.shop_id = %s AND r.role = %s")


def _find(conn, shop_id, kind, terms):
    if kind not in ("product", "customer", "supplier"):
        raise ValueError(f"Unknown record kind: {kind}")
    # PostgreSQL stores no NUL characters, and a model reply may contain one.
    terms = [normalize(term.replace("\x00", "")[:MAX_TERM_LENGTH]) for term in terms[:MAX_TERMS]]
    terms = [term for term in terms if term]
    if not terms:
        return []
    if kind == "product":
        rows = conn.execute(_PRODUCTS, (terms, shop_id)).fetchall()
    else:
        rows = conn.execute(_PARTIES, (terms, shop_id, kind)).fetchall()
    matches = []
    for row in rows:
        exact = any(normalize(label) in terms for label in (row["name"], *row["aliases"]))
        if exact or row["score"] >= THRESHOLD:
            matches.append((not exact, -row["score"], normalize(row["name"]), row["id"], row))
    return [{"id": row["id"], "name": row["name"], "unit": row["unit"],
             "sale_price_paisa": row["sale_price_paisa"], "exact": not inexact}
            for inexact, _, _, _, row in sorted(matches, key=lambda match: match[:4])[:LIMIT]]


def find(conn, shop_id: str, requests: list[tuple[str, list[str]]]) -> list[list[dict]]:
    """One list per (kind, terms) request: at most 8 records, exact matches first, then most alike.

    kind is "product", "customer" or "supplier". "exact" means a term equals the name or an alias
    after normalising. Nothing alike gives an empty list.
    """
    return [_find(conn, shop_id, kind, terms) for kind, terms in requests]
