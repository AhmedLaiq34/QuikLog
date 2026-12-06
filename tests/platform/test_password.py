"""Password hashing (ADR 003, D5)."""

import pytest
from argon2 import PasswordHasher

from qwiklog.errors import Problem
from qwiklog.platform import passwords


def test_the_hash_is_argon2id_and_verifies():
    stored = passwords.hash("correct horse battery")
    assert stored.startswith("$argon2id$")
    assert passwords.verify(stored, "correct horse battery") == (True, None)
    assert passwords.verify(stored, "correct horse batterz") == (False, None)


def test_the_length_is_checked_and_nothing_else():
    for bad in ("short", "x" * 129, None, 12345678901):
        with pytest.raises(Problem) as err:
            passwords.hash(bad)
        assert err.value.status == 422
    assert passwords.hash("aaaaaaaaaa").startswith("$argon2id$")      # no composition rules


def test_an_unknown_identifier_still_runs_a_verify(monkeypatch):
    seen, real = [], passwords._hasher

    class Spy:
        def verify(self, stored, password):
            seen.append(stored)
            return real.verify(stored, password)

        def __getattr__(self, name):
            return getattr(real, name)

    monkeypatch.setattr(passwords, "_hasher", Spy())
    assert passwords.verify(None, "anything at all") == (False, None)
    assert seen and seen[0].startswith("$argon2id$")


def test_a_hash_with_old_parameters_returns_a_new_one():
    old = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash("correct horse battery")
    ok, new = passwords.verify(old, "correct horse battery")
    assert ok and new is not None and new != old
    assert passwords.verify(new, "correct horse battery") == (True, None)
