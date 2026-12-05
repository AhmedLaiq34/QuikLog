"""Fixtures for the Ask tests that need PostgreSQL: a disposable database and a new seeded shop per test.

They reuse the ledger tests' shop fixture and posting helpers, so an Ask test posts entries the way the product
does. Phase 4 step 3 adds the fixture shop with hand-written gold (Track E E7); these tests build their own small
books until then."""

import importlib.util
import sys
from pathlib import Path

LEDGER = Path(__file__).resolve().parents[1] / "ledger"
if str(LEDGER) not in sys.path:
    sys.path.insert(0, str(LEDGER))

_spec = importlib.util.spec_from_file_location("ledger_fixtures", LEDGER / "conftest.py")
_ledger = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ledger)

new_shop = _ledger.new_shop
shop = _ledger.shop
