"""The guard on Ask's SQL tool: one read over the ask views, or a ToolError (Phase 4 plan, section 10.1).

The guard is the first line of defence; the Ask reader role, its views and the read-only transaction are the
second (step 6). What runs is the guard's own re-serialised text, never the model's string.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp

from qwiklog.ask.errors import ToolError

MAX_SQL = 4000
ROW_LIMIT = 51          # rows fetched; 20 are shown, the 21st says that more exist
VIEWS = frozenset({"products", "parties", "entries", "entry_lines", "journal", "sale_lines"})

# Statement nodes, and clauses that write or lock. Command covers EXPLAIN, SHOW, RESET and VACUUM.
FORBIDDEN = (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Alter, exp.Command, exp.Merge,
             exp.Into, exp.Lock, exp.Copy, exp.Set, exp.Transaction, exp.Commit, exp.Rollback, exp.Grant,
             exp.Lateral, exp.Unnest, exp.Values)
ALLOWED_FUNCS = (exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max, exp.Coalesce, exp.Abs, exp.Round, exp.Lower,
                 exp.Upper, exp.Nullif, exp.Greatest, exp.Least, exp.Extract, exp.DateTrunc, exp.TimestampTrunc,
                 exp.Case, exp.If, exp.CurrentDate, exp.DateAdd, exp.DateSub, exp.Length, exp.ArrayAgg,
                 exp.GroupConcat, exp.Window, exp.RowNumber, exp.Rank, exp.DenseRank, exp.Filter, exp.Paren,
                 exp.Interval, exp.Distinct, exp.Cast, exp.TryCast, exp.Anonymous)
ALLOWED_ANONYMOUS = frozenset({"date_trunc", "string_agg", "array_agg", "to_char"})
ALLOWED_CASTS = frozenset({exp.DataType.Type.DATE, exp.DataType.Type.TIMESTAMP, exp.DataType.Type.TIMESTAMPTZ,
                           exp.DataType.Type.INT, exp.DataType.Type.BIGINT, exp.DataType.Type.DECIMAL,
                           exp.DataType.Type.TEXT})


def _name(identifier: exp.Expression | None) -> str | None:
    """An identifier as PostgreSQL reads it: unquoted names fold to lower case, quoted ones are kept."""
    if identifier is None:
        return None
    if not isinstance(identifier, exp.Identifier):
        return "\0"                         # a function or an expression where a name belongs
    return identifier.this if identifier.quoted else identifier.this.lower()


def _limit(tree: exp.Query) -> exp.Query:
    limit = tree.args.get("limit")
    value = limit.args.get("expression") if limit is not None else None
    if not (isinstance(value, exp.Literal) and value.is_int and int(value.this) <= ROW_LIMIT):
        tree = tree.limit(ROW_LIMIT)
    return tree


def guard(sql: str) -> tuple[str, exp.Query]:
    """The checked SQL to run and its tree, or ToolError. One SELECT over the ask views, allowed functions only,
    at most 51 rows."""
    if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_SQL:
        raise ToolError(f"give one SELECT statement of at most {MAX_SQL} characters.")
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except sqlglot.errors.SqlglotError:
        raise ToolError("The SQL could not be parsed.") from None
    if len(statements) != 1:
        raise ToolError("exactly one statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise ToolError("only a SELECT is allowed.")
    for node in tree.walk():
        if isinstance(node, FORBIDDEN):
            raise ToolError("only reading the ask views is allowed.")
        if isinstance(node, exp.With) and node.parent is not tree:
            raise ToolError("a WITH is allowed only at the start of the query.")
    ctes = {_name(cte.args.get("alias") and cte.args["alias"].this) for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name, schema, catalog = _name(table.this), _name(table.args.get("db")), _name(table.args.get("catalog"))
        if catalog is None and schema is None and name in ctes:
            continue
        if catalog is not None or schema != "ask" or name not in VIEWS:
            raise ToolError("only the views ask." + ", ask.".join(sorted(VIEWS)) + " may be read.")
    for func in tree.find_all(exp.Func):
        if isinstance(func, exp.Connector):      # AND and OR: sqlglot files them under Func
            continue
        if not isinstance(func, ALLOWED_FUNCS) or type(func) is exp.Func:
            raise ToolError(f"the function {func.sql_name().lower()} is not allowed.")
        if isinstance(func, exp.Anonymous) and func.name.lower() not in ALLOWED_ANONYMOUS:
            raise ToolError(f"the function {func.name.lower()[:40]} is not allowed.")
        if isinstance(func, (exp.Cast, exp.TryCast)):
            to = func.args.get("to")
            if not isinstance(to, exp.DataType) or type(to) is not exp.DataType or to.this not in ALLOWED_CASTS:
                raise ToolError("a cast is allowed only to date, timestamp, timestamptz, int, bigint, numeric "
                                "or text.")
    offset = tree.args.get("offset")
    if offset is not None:
        value = offset.args.get("expression")
        if not (isinstance(value, exp.Literal) and value.is_int):
            raise ToolError("OFFSET must be a plain whole number.")
    tree = _limit(tree)
    return tree.sql(dialect="postgres"), tree
