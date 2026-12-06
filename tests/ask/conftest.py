"""Fixtures for the Ask tests that need PostgreSQL: a disposable database and a new seeded shop per test.

They reuse the ledger tests' shop fixture and posting helpers, so an Ask test posts entries the way the product
does. `lab` is the Phase 4 step 3 fixture shop with hand-written gold (Track E E7); older tests build their own
small books."""

import importlib.util
import sys
from pathlib import Path

import pytest

LEDGER = Path(__file__).resolve().parents[1] / "ledger"
if str(LEDGER) not in sys.path:
    sys.path.insert(0, str(LEDGER))

_spec = importlib.util.spec_from_file_location("ledger_fixtures", LEDGER / "conftest.py")
_ledger = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ledger)

new_shop = _ledger.new_shop
shop = _ledger.shop


@pytest.fixture(scope="module")
def lab(disposable_database):
    """The Ask fixture shop (Phase 4 step 3): "Lab Kiryana Store" with a month of entries and "Other Shop",
    built through the API in this module's disposable database. Its today is Thursday 3 December 2026."""
    from evals.ask.fixture.seed import build
    return build()
