"""The tool list sent to Groq (Phase 4 step 10): its shape and its size."""

import json

from qwiklog.ask.schemas import DESCRIPTIONS, PERIOD_HELP, QUERY, size, tool_specs
from qwiklog.ask.tools import Tools

# The plan's aim is 6,000 characters. With every period inlined (Groq takes no shared definitions across tools)
# the list measures about 12,600 with the query tool; the period words are sent once, in the system prompt,
# instead. Pinned here so that it does not grow unnoticed.
BUDGET = 13000


def walk(schema):
    yield schema
    for value in schema.values():
        if isinstance(value, dict):
            yield from walk(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    yield from walk(item)


def test_tool_schemas_shape():
    specs = tool_specs()
    names = [s["function"]["name"] for s in specs]
    assert names == [*[n for n in DESCRIPTIONS if n != "finish"], "query", "finish"]
    assert set(names) == set(Tools(None, None, sql=True).names)
    off = [s["function"]["name"] for s in tool_specs(sql=False)]
    assert off == list(DESCRIPTIONS) and set(off) == set(Tools(None, None, sql=False).names)
    assert "search_help" not in names
    for spec in specs:
        params = spec["function"]["parameters"]
        for node in walk(params):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False, spec["function"]["name"]
            assert not isinstance(node.get("type"), list), spec["function"]["name"]   # nullable is anyOf
            assert "$ref" not in node and "title" not in node
        for name, field in params["properties"].items():
            nullable = any(item.get("type") == "null" for item in field.get("anyOf", []))
            assert not (nullable and name in params["required"]), (spec["function"]["name"], name)
    expenses = next(s for s in specs if s["function"]["name"] == "expenses")["function"]["parameters"]
    category = expenses["properties"]["category"]["anyOf"][0]
    assert category == {"type": "string"}                     # a plain string, checked per request, not an enum
    sales = next(s for s in specs if s["function"]["name"] == "sales")["function"]["parameters"]
    assert sales["required"] == ["period"] and sales["properties"]["period"]["required"] == ["kind"]


def test_tool_text_budget():
    assert size(tool_specs()) <= BUDGET
    assert all(len(text) <= 300 for _, text in DESCRIPTIONS.values()) and len(QUERY[1]) <= 700
    assert len(PERIOD_HELP) <= 600
    json.dumps(tool_specs())     # plain JSON
