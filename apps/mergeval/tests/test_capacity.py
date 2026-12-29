from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from mergeval.engine import Refused, Retry
from mergeval.queue import Queue

from .fake import Fake
from .test_policy import policy
from .test_queue import enqueue, result


def test_separate_clocks(monkeypatch):
    q = Queue(":memory:")
    api = Fake()
    with closing(q.db):
        monkeypatch.setattr("time.time", lambda: 10)
        for i in [1, 2, 3]:
            enqueue(q, api, i)
        monkeypatch.setattr("time.time", lambda: 9000)
        q.tick(api)
        assert result(q, api)["started"] == 9000
        monkeypatch.setattr("time.time", lambda: 16200)
        q.tick(api)
        assert "expired" in result(q, api)["reason"]
        q.tick(api)
        q.tick(api)
        assert result(q, api, 2)["state"] == "verified"
        monkeypatch.setattr("time.time", lambda: 86410)
        q.tick(api)
        assert "wait expired" in result(q, api, 3)["reason"]


def test_cancelled_run_still_occupies_slot_after_restart(tmp_path):
    a = Fake()
    b = Fake(policy(branch="release"))
    c = Fake(policy(repo="Arzaroth/Other"))
    db = tmp_path / "queue"
    q = Queue(db, limit=1)
    with closing(q.db):
        for api in (a, b, c):
            enqueue(q, api)
        q.tick(a)
        q.command(a, "alice", "cancel", job=1)
    q = Queue(db, limit=1)
    with closing(q.db):
        q.tick(b)
        q.tick(c)
        assert not b.sent and not c.sent
        with pytest.raises(Retry):
            with q.lock, q.db:
                q.capacity.claim(dict(id=2, lane=b.policy.lane))
        read = a.read

        def unavailable(*args):
            raise Retry("back off")

        a.read = unavailable
        q.tick(a)
        a.read = read
        q.tick(a)
        q.tick(b)
        q.tick(c)
        assert c.sent and not b.sent
        q.tick(c)

        def denied(inputs):
            raise Refused("dispatch denied")

        b.dispatch = denied
        q.tick(b)
        assert "denied" in result(q, b, 2)["reason"]
        assert not q.db.execute("SELECT 1 FROM permits WHERE busy").fetchall()


def test_fleet_pressure():
    q = Queue(":memory:", limit=4)
    fleet = [Fake(policy(repo=f"Arzaroth/R{i}")) for i in range(40)]
    with closing(q.db), ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(lambda api: enqueue(q, api), fleet))
        peak = 0
        for _ in range(50):
            list(pool.map(q.tick, fleet))
            running = q.db.execute(
                "SELECT count(*) FROM permits WHERE busy"
            ).fetchone()[0]
            assert running <= 4
            peak = max(peak, running)
            if not q.rows("active"):
                break
        assert peak > 0 and len(q.rows("state='verified'")) == 40
        assert all(len(api.sent) == 1 for api in fleet)
