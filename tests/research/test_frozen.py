"""A product change must not be able to alter research results (build plan, section 3)."""
import ast
from pathlib import Path
import re

import qwiklog
import qwiklog.research

# Infrastructure the experiment may use: the quota gateway and the shared error type.
SHARED = ("ai.gateway", "errors")


def imported(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (name.name.removeprefix("qwiklog.") for name in node.names if name.name.startswith("qwiklog"))
        elif isinstance(node, ast.ImportFrom):
            if node.level == 2:  # from .. import x, or from ..x import y
                yield from (".".join(filter(None, (node.module, name.name))) for name in node.names)
            elif node.level == 0 and node.module and node.module.startswith("qwiklog"):
                base = node.module.removeprefix("qwiklog").lstrip(".")
                yield from (".".join(filter(None, (base, name.name))) for name in node.names)


def test_experiment_shares_no_code_with_the_product():
    for path in Path(qwiklog.research.__file__).parent.glob("*.py"):
        for module in imported(ast.parse(path.read_text(encoding="utf-8"))):
            allowed = module.startswith(SHARED) or module.split(".")[0] == "research"
            assert allowed, f"{path.name} imports product code: {module}"


def test_product_code_never_uses_the_experiments_rule_interpreter():
    """Offline mode is retired (task 0.10): nothing outside research/ imports research."""
    package = Path(qwiklog.__file__).parent
    for path in package.rglob("*.py"):
        if "research" in path.relative_to(package).parts:
            continue
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(?:from|import)\s+[\w.]*research|from \.+ import .*\bresearch\b", text, re.M), path
    assert not (package / "capture" / "offline.py").exists()
