"""Password hashing (ADR 003, D5): Argon2id by argon2-cffi with the library's default parameters.

Length 10 to 128 characters, no composition rules and no common-password list. An unknown identifier is
verified against a fixed dummy hash, so the time taken does not show which identifiers exist.
"""

from __future__ import annotations

from functools import cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from qwiklog.errors import Problem

MIN_LENGTH, MAX_LENGTH = 10, 128
_hasher = PasswordHasher()


def check_shape(password: object) -> str:
    if not isinstance(password, str) or not MIN_LENGTH <= len(password) <= MAX_LENGTH:
        raise Problem(422, f"Use a password of {MIN_LENGTH} to {MAX_LENGTH} characters.")
    return password


def hash(password: str) -> str:   # noqa: A001 - the module's verb, as in passwords.hash(...)
    return _hasher.hash(check_shape(password))


@cache
def _dummy() -> str:
    return _hasher.hash("an unknown identifier never matches this")


def verify(stored: str | None, password: str) -> tuple[bool, str | None]:
    """(matches, new hash when the stored one uses old parameters). `stored=None` still runs a verify."""
    if not isinstance(password, str) or not password:
        password = "-"
    try:
        _hasher.verify(stored if stored is not None else _dummy(), password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None
    if stored is None:
        return False, None
    return True, (_hasher.hash(password) if _hasher.check_needs_rehash(stored) else None)
