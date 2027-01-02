import io
import json
import urllib.request
from contextlib import closing
from unittest.mock import Mock

import pytest

from mergeval import github
from mergeval.budget import Budget
from mergeval.engine import Retry
from mergeval.queue import Queue
from mergeval.recovery import beat, health

from .fake import Fake
from .test_policy import policy
from .test_preview import setup
from .test_queue import enqueue, result


def test_missing_lane_heartbeat(tmp_path, capsys):
    api = Fake()
    q = Queue(tmp_path / "queue.sqlite")
    with closing(q.db):
        enqueue(q, api)
        q.change(result(q, api), "merging")
        beat(q, policy(branch="other").lane, 0)
        with pytest.raises(SystemExit):
            health(tmp_path)
        assert (
            json.loads(capsys.readouterr().out)["lanes"][api.policy.lane]["merging"]
            == 1
        )


def test_graphql_throttled_success(monkeypatch):
    budget = Budget()
    opener = Mock()
    monkeypatch.setattr(urllib.request, "build_opener", lambda redirect: opener)
    response = io.BytesIO(
        b'{"errors":[{"type":"RATE_LIMITED","message":"secondary rate limit"}]}'
    )
    response.headers = {"X-RateLimit-Remaining": "1000"}
    opener.open.return_value = response
    with pytest.raises(Retry):
        github.request("POST", "/graphql", "x", budget=budget)
    with pytest.raises(Retry):
        budget.admit("core", True, False)


def test_token_failure_never_commits_dispatch(monkeypatch):
    api = github.GitHub(policy(), 1, "key")
    api.read = Fake().read

    def delay(*args):
        raise Retry("throttle")

    monkeypatch.setattr(api, "token", delay)
    q = Queue(":memory:")
    with closing(q.db):
        enqueue(q, api)
        q.tick(api)
        assert result(q, api)["state"] == "queued"
        assert not q.db.execute("SELECT 1 FROM permits WHERE busy").fetchall()


def test_old_bad_run_does_not_block_reconciliation():
    q, api = setup()
    with closing(q.db):
        api.dispatch = lambda *args: 42 if len(args) == 1 else 43
        q.tick(api)
        api.paths["/actions/runs/43"] = {}
        api.run["status"] = "completed"
        q.tick(api)
        assert result(q, api)["state"] == "verified"
        assert q.db.execute("SELECT busy FROM permits WHERE preview").fetchone()[0]


def test_preview_expired_at_reservation(monkeypatch):
    q, api = setup()
    with closing(q.db):
        read = api.read

        def delay(path, body=None):
            data = read(path, body)
            if "preview.yml" in path:
                now = result(q, api)["started"]
                monkeypatch.setattr("time.time", lambda: now + 7200)
            return data

        api.read = delay
        q.tick(api)
        assert result(q, api, 2)["preview"] is None


def test_truncated_response_retains_reset(monkeypatch):
    budget = Budget()
    monkeypatch.setattr("time.time", lambda: 10)
    opener = Mock()
    monkeypatch.setattr(urllib.request, "build_opener", lambda redirect: opener)
    response = io.BytesIO(b'{"data":')
    response.headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "500"}
    opener.open.return_value = response
    with pytest.raises(Retry):
        github.request("GET", "/repo", "token", budget=budget)
    with pytest.raises(Retry):
        budget.admit("core", True, False)
