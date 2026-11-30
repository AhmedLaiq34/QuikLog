"""The suite itself must be unable to spend quota, whatever is in .env."""
import os

import httpx
import pytest

from tests.groq_stub import URL


def test_tests_have_no_key_and_cannot_reach_groq():
    assert "GROQ_API_KEY" not in os.environ
    with pytest.raises(AssertionError, match="api.groq.com"):
        httpx.post(URL, json={})
