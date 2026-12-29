import io
import urllib.error
from unittest.mock import Mock

import pytest

from mergeval import github
from mergeval.budget import Budget
from mergeval.engine import Refused, Retry

from .test_policy import policy


def test_installation_reserve(monkeypatch):
    budget = Budget()
    monkeypatch.setattr("time.time", lambda: 100)
    monkeypatch.setattr(github, "jwt", lambda *a: "jwt")
    opener = Mock()
    monkeypatch.setattr(urllib.request, "build_opener", lambda redirect: opener)
    response = io.BytesIO(b'{"token":"reader"}')
    response.headers = {
        "X-RateLimit-Reset": "180",
        "X-RateLimit-Limit": "100",
        "X-RateLimit-Remaining": "6",
    }
    opener.open.return_value = response
    a = github.GitHub(policy(), 1, "key", budget)
    assert a.token({}) == "reader"
    budget.admit("core", False, False)
    with pytest.raises(Retry):
        github.GitHub(policy(branch="release"), 1, "key", budget).token({})
    budget.admit("core", True, False)
    budget.admit("graphql", False, False)
    budget.observe("core", response.headers, 200)
    assert budget.windows["core"][1] == 4
    monkeypatch.setattr("time.time", lambda: 181)
    budget.admit("core", False, False)


@pytest.mark.parametrize(
    ("code", "headers", "msg", "delay"),
    [
        (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "220"}, b"", 120),
        (403, {}, b"secondary rate limit", 60),
        (429, {"Retry-After": "90"}, b"", 90),
    ],
)
def test_shared_backoff(monkeypatch, code, headers, msg, delay):
    budget = Budget()
    monkeypatch.setattr("time.time", lambda: 100)
    opener = Mock()
    monkeypatch.setattr(urllib.request, "build_opener", lambda redirect: opener)
    opener.open.side_effect = urllib.error.HTTPError(
        "", code, "", headers, io.BytesIO(msg)
    )
    with pytest.raises(Retry):
        github.request("GET", "/repo", "token", budget=budget)
    assert budget.blocked == 100 + delay
    with pytest.raises(Refused):
        github.request("PUT", "/merge", "token", budget=budget, priority=True)
    assert opener.open.call_count == 1
    monkeypatch.setattr("time.time", lambda: 101 + delay)
    opener.open.side_effect = urllib.error.HTTPError(
        "", 403, "", {}, io.BytesIO(b"forbidden")
    )
    with pytest.raises(Refused, match="403"):
        github.request("GET", "/repo", "token", budget=budget)
