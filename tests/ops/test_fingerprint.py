"""ops/fingerprint.py: the canonical form two stacks are compared by (the restore rehearsal)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("qwiklog_fingerprint", ROOT / "ops" / "fingerprint.py")
fingerprint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fingerprint)


def test_key_order_and_generated_timestamps_do_not_change_the_hash():
    one = {"cash_paisa": 100, "lines": [{"a": 1, "b": 2}], "generated_at": "2026-12-06T10:00:00Z"}
    two = {"lines": [{"b": 2, "a": 1}], "generated_at": "2026-12-07T11:00:00Z", "cash_paisa": 100}
    assert fingerprint.digest(one) == fingerprint.digest(two)


def test_a_changed_amount_or_order_of_rows_changes_the_hash():
    base = {"rows": [{"amount": 1}, {"amount": 2}]}
    assert fingerprint.digest(base) != fingerprint.digest({"rows": [{"amount": 1}, {"amount": 3}]})
    assert fingerprint.digest(base) != fingerprint.digest({"rows": [{"amount": 2}, {"amount": 1}]})


def test_volatile_keys_are_dropped_at_every_depth_and_urdu_is_kept():
    assert fingerprint.canonical({"x": {"now": 1, "name": "دودھ"}}) == '{"x":{"name":"دودھ"}}'
