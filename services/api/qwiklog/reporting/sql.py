"""A finite SQL grammar for scalar ledger questions. Execute only rebuilt SQL."""

import re

from .registry import METRICS


class Rejected(ValueError):
    """The candidate does not establish the meaning of the question."""


def term_view(metric):
    return "report_customer_terms" if metric["entity_type"] == "customer" else "report_product_terms"


def build_query(spec, selector=None):
    metric = METRICS[spec["metric"]]
    conditions = ["shop_id = :shop", "business_date < :end"]
    if spec["start"]:
        conditions.append("business_date >= :start")
    if selector == "entity":
        conditions.append(f"{metric['entity_column']} = :entity")
    elif selector == "term":
        conditions.append(
            f"{metric['entity_column']} IN (SELECT entity_id FROM {term_view(metric)} "
            "WHERE shop_id = :shop AND LOWER(term) = LOWER(:term))"
        )
    return f"SELECT COALESCE(SUM({metric['column']}), 0) AS value FROM {metric['view']} WHERE " + " AND ".join(conditions)


# All SQL keywords/relations in the grammar are ASCII. A gap between tokens is
# permitted only for whitespace. Strings and numbers other than 0 never appear.
_TOKEN = re.compile(r":[A-Za-z_][A-Za-z_0-9]*|[A-Za-z_][A-Za-z_0-9]*|>=|<=|[<>=(),.0;]|\s+", re.ASCII)
_COLUMNS = {"quantity", "net_paisa", "delta_paisa", "business_date", "shop_id", "party_id", "product_id"}


def _tokens(sql):
    if not isinstance(sql, str) or not 1 <= len(sql) <= 2048:
        raise Rejected("Expected one bounded SQL statement.")
    result = []
    pos = 0
    for match in _TOKEN.finditer(sql):
        if match.start() != pos:
            raise Rejected("Unsupported token in SQL.")
        pos = match.end()
        token = match.group()
        if not token.isspace():
            result.append(token.lower())
    if pos != len(sql):
        raise Rejected("Unsupported token in SQL.")
    if result and result[-1] == ";":
        result.pop()
    return result


def _top_level_and(tokens):
    predicates = []
    start, depth = 0, 0
    for i, token in enumerate(tokens):
        if token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
        elif token == "and" and depth == 0:
            predicates.append(tuple(tokens[start:i]))
            start = i + 1
        if depth < 0:
            raise Rejected("Unbalanced SQL.")
    if depth:
        raise Rejected("Unbalanced SQL.")
    predicates.append(tuple(tokens[start:]))
    return sorted(predicates)


def _signature(sql):
    tokens = _tokens(sql)
    if not (tokens.count("from") and "where" in tokens):
        raise Rejected("Missing reporting relation or predicates.")
    where, source = tokens.index("where"), tokens.index("from")
    head, tail = tokens[:where], tokens[where + 1:]
    # Table alias scope ends at the nested SELECT. In the term lookup the only
    # allowed names are unqualified, so the parent alias is never inherited.
    relation = head[source + 1:source + 2]
    rest = head[source + 2:]
    if rest:
        if rest[0] == "as":
            rest = rest[1:]
        if len(rest) != 1 or not re.fullmatch(r"[a-z_][a-z_0-9]*", rest[0]):
            raise Rejected("Unsupported relation expression.")
        qualifier = rest[0]
    elif relation:
        qualifier = relation[0]
    else:
        raise Rejected("Missing relation.")

    def unqualify(items):
        result = []
        i = 0
        depth, select_depth = 0, None
        while i < len(items):
            token = items[i]
            if token == "(":
                depth += 1
            elif token == ")":
                depth -= 1
                if select_depth is not None and depth < select_depth:
                    select_depth = None
            elif token == "select" and depth:
                select_depth = depth
            if select_depth is None and items[i:i + 2] == [qualifier, "."]:
                if i + 2 >= len(items) or items[i + 2] not in _COLUMNS:
                    raise Rejected("Only reporting columns may be qualified.")
                i += 2
            else:
                result.append(token)
                i += 1
        return result

    expression = unqualify(head[:source])
    if expression[-2:] == ["as", "value"]:
        expression = expression[:-2]
    return (expression, relation, _top_level_and(unqualify(tail)))


def _matching_term(spec, catalog, term):
    if not isinstance(term, str) or not term or len(term) > 200:
        return False
    metric = METRICS[spec["metric"]]
    if metric["entity_type"] == "customer":
        rows = (row for row in catalog["parties"] if row["role"] == "customer")
    else:
        rows = catalog["products"]
    ids = {
        str(row["id"]) for row in rows
        if any(term.lower() == surface.lower() for surface in [row["name"], *row.get("aliases", [])])
    }
    return ids == {str(spec["entity"]["id"])}


def validate(candidate, spec, catalog):
    """Check source, aggregate, units, entity and period before returning bound SQL."""
    params = candidate.get("params")
    if not isinstance(params, dict):
        raise Rejected("A query requires a parameter object.")
    entity = spec["entity"]
    if entity:
        selector = "term" if "term" in params else "entity"
    else:
        selector = None
    expected = build_query(spec, selector)
    if _signature(candidate.get("sql")) != _signature(expected):
        raise Rejected("The SQL measure, relation or required predicates differ from the question.")
    required = {"end"}
    if spec["start"]:
        required.add("start")
    if selector:
        required.add(selector)
    if set(params) != required:
        raise Rejected("Parameters must cover exactly the requested dates and entity. Tenant binding is server-only.")
    for key in required & {"start", "end"}:
        if params[key] != spec[key]:
            raise Rejected("The date window differs from the requested business dates.")
    if selector == "entity" and params[selector] != str(entity["id"]):
        raise Rejected("The selected ID does not match the shop entity in the question.")
    if selector == "term" and not _matching_term(spec, catalog, params[selector]):
        raise Rejected("The supplied catalogue term must resolve to exactly the requested shop entity.")
    return expected, dict(params)


def execute(conn, shop_id, prepared):
    """Return the complete aggregate and up to nine distinct dated event references."""
    spec = prepared["spec"]
    metric = METRICS[spec["metric"]]
    # SQL here was constructed by validate() solely from the registry and grammar.
    predicates = prepared["sql"].split(" WHERE ", 1)[1]
    sql = f"""
        WITH matched AS (
            SELECT event_id, business_date, {metric["column"]} AS measure
            FROM {metric["view"]} WHERE {predicates}
        ), totals AS (
            SELECT COALESCE(SUM(measure), 0) AS value, COUNT(*) AS row_count FROM matched
        ), refs AS (
            SELECT DISTINCT business_date, event_id FROM matched
            ORDER BY business_date DESC, event_id LIMIT 9
        )
        SELECT totals.value, totals.row_count, refs.business_date, refs.event_id
        FROM totals LEFT JOIN refs ON TRUE ORDER BY refs.business_date DESC, refs.event_id
    """
    sql = re.sub(r":([a-z_]+)", r"%(\1)s", sql)
    return conn.execute(sql, {"shop": str(shop_id), **prepared["params"]}).fetchall()
