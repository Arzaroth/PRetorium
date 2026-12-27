from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from mergeval.github import Refused
from mergeval.policy import Retry, Stop
from mergeval.queue import Queue

from .fake import HEAD, RESULT, Fake
from .test_policy import policy


def enqueue(q, api, n=1, attempts=1, evidence="review-id"):
    proof = q.command(api, "alice", "inspect", n, HEAD)
    return q.command(
        api, "alice", "enqueue", n, HEAD, proof["review"], attempts, evidence
    )["job"]


def result(q, api, job=1):
    return q.command(api, "alice", "result", job=job)


def verified(q, api):
    enqueue(q, api)
    q.tick(api)
    q.tick(api)
    assert result(q, api)["state"] == "verified" and not api.puts
    api.policy = policy(live=True, verified_run=42)
    enqueue(q, api)
    q.tick(api)


def test_recovery(tmp_path):
    path = tmp_path / "queue"
    api = Fake()
    q = Queue(path)
    verified(q, api)
    merge = api.merge

    def timeout(*args):
        merge(*args)
        raise Retry("Lost response")

    api.merge = timeout
    q.tick(api)
    assert result(q, api, 2)["state"] == "merging"
    with pytest.raises(Stop):
        q.command(api, "alice", "cancel", job=2)
    q.db.close()
    q = Queue(path)
    api.paths["/git/commits/" + RESULT]["parents"] = []
    q.tick(api)
    assert "MISMATCH" in result(q, api, 2)["reason"]
    from .fake import BASE

    api.paths["/git/commits/" + RESULT]["parents"] = [{"sha": BASE}, {"sha": HEAD}]
    q.tick(api)
    assert result(q, api, 2)["state"] == "merged" and api.puts == [(1, HEAD)]
    q.db.close()


@pytest.mark.parametrize(
    "outcome", ["ok", "refused", "missing", "changed", "unconfirmed", "feedback"]
)
def test_finish(outcome):
    api = Fake()
    q = Queue(":memory:")
    verified(q, api)
    if outcome == "refused":

        def reject(*args):
            raise Refused("409")

        api.merge = reject
    elif outcome == "changed":
        api.pr["head"]["sha"] = "e" * 40
    elif outcome == "missing":
        del api.paths["/pulls/1"]
    elif outcome == "feedback":
        api.paths["/issues/1/comments?per_page=100"].append({"body": "new feedback"})
    elif outcome == "unconfirmed":
        api.merge = lambda *args: RESULT
    q.tick(api)
    q.tick(api)
    expected = {"ok": "merged", "unconfirmed": "merging"}.get(outcome, "failed")
    assert result(q, api, 2)["state"] == expected
    assert len(api.puts) == int(outcome == "ok")
    q.db.close()


def test_races():
    api = Fake()
    other = Fake(policy(branch="release"))
    q = Queue(":memory:")

    def race(n):
        try:
            return enqueue(q, api)
        except Stop:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(race, range(16))).count(1) == 1
        enqueue(q, other)
        started = Event()
        release = Event()

        def slow(inputs):
            started.set()
            assert release.wait(5)
            return 42

        api.dispatch = slow
        worker = pool.submit(q.tick, api)
        assert started.wait(5)
        q.tick(other)
        q.tick(other)
        assert result(q, other, 2)["state"] == "verified"
        q.command(api, "alice", "cancel", job=1)
        release.set()
        worker.result()
    assert result(q, api)["state"] == "cancelled"
    assert len(q.command(api, "alice", "queue")) == 1
    with pytest.raises(Stop):
        enqueue(q, api)
    with pytest.raises(Stop):
        q.command(api, "bob", "queue")
    q.db.close()


def test_next():
    q = Queue(":memory:")
    api = Fake()
    enqueue(q, api)
    enqueue(q, api, 2)
    api.pr["mergeable"] = None
    q.tick(api)
    assert result(q, api)["state"] == "queued"
    api.pr["mergeable"] = True
    q.tick(api)
    api.run["status"] = "in_progress"
    q.tick(api)
    assert len(api.sent) == 1
    api.run.update(status="completed", conclusion="failure")
    q.tick(api)
    assert "failure" in result(q, api)["reason"]
    api.run["conclusion"] = "success"
    q.tick(api)
    q.tick(api)
    assert result(q, api, 2)["state"] == "verified"
    q.db.close()


def test_guards():
    q = Queue(":memory:")
    api = Fake(policy(live=True, verified_run=42))
    enqueue(q, api, attempts=2)
    q.tick(api)
    assert "dry run" in result(q, api)["reason"]
    with pytest.raises(Stop, match="decrease"):
        enqueue(q, api)
    with pytest.raises(Stop, match="attempts"):
        enqueue(q, api, attempts=3)
    with pytest.raises(Stop, match="Inspect"):
        q.command(api, "alice", "enqueue", 1, HEAD, "wrong", 1, "evidence")
    api.policy = policy()
    enqueue(q, api, attempts=2)
    q.change(result(q, api, 2), "dispatching")
    q.tick(api)
    assert "Interrupted" in result(q, api, 2)["reason"]
    enqueue(q, api, 2)
    api.dispatch = lambda *args: None
    q.tick(api)
    assert "run ID" in result(q, api, 3)["reason"]
    q.db.close()


def test_expiry_during_recheck(monkeypatch):
    api = Fake()
    q = Queue(":memory:")
    verified(q, api)
    now = result(q, api, 2)["created"]
    original = api.read

    def delayed(path, body=None):
        if path.startswith("/git/ref/"):
            monkeypatch.setattr("mergeval.queue.time.time", lambda: now + 7200)
        return original(path, body)

    api.read = delayed
    q.tick(api)
    assert not api.puts and "expired" in result(q, api, 2)["reason"]
    q.db.close()


def test_reconcile_policy_change():
    api = Fake()
    q = Queue(":memory:")
    verified(q, api)
    api.paths["/git/commits/" + RESULT]["parents"].pop()
    q.tick(api)
    assert "MISMATCH" in result(q, api, 2)["reason"]
    api.policy = policy(method="squash", live=True, verified_run=42)
    q.tick(api)
    assert result(q, api, 2)["state"] == "merging"
    assert "policy" in result(q, api, 2)["reason"]
    assert len(api.puts) == 1
    q.db.close()


def test_live_activation_requires_new_consent_and_an_independent_run():
    api = Fake()
    q = Queue(":memory:")
    try:
        dry = q.command(api, "alice", "inspect", 1, HEAD)
        q.command(api, "alice", "enqueue", 1, HEAD, dry["review"], 1, "pilot-review")
        q.tick(api)
        q.tick(api)
        assert result(q, api)["state"] == "verified"

        api.policy = policy(live=True, verified_run=42)
        with pytest.raises(Stop, match="Inspect"):
            q.command(api, "alice", "enqueue", 1, HEAD, dry["review"], 1, "new-review")
        api.start_next_run(43)
        job = enqueue(q, api, evidence="live-review")
        q.tick(api)
        q.tick(api)
        assert result(q, api, job)["run"] == 43
        assert result(q, api, job)["state"] == "testing"
        assert not api.puts

        api.run.update(status="completed", conclusion="success")
        q.tick(api)
        assert result(q, api, job)["state"] == "merged"
        assert len(api.sent) == 2 and api.puts == [(1, HEAD)]
        assert result(q, api)["state"] == "verified"
    finally:
        q.db.close()
