import fcntl
import json
import time
from contextlib import closing

import pytest

from mergeval.engine import Stop
from mergeval.queue import Queue
from mergeval.recovery import beat
from mergeval.service import main

from .fake import Fake
from .test_queue import enqueue, result


def test_offline_roundtrip(tmp_path):
    api = Fake()
    state = tmp_path / "state"
    state.mkdir()
    backup = tmp_path / "backup"
    restored = tmp_path / "restored"
    q = Queue(state / "queue.sqlite")
    with closing(q.db):
        enqueue(q, api, attempts=2)
        q.tick(api)
        with pytest.raises(Stop, match="Drain"):
            main(["backup", str(state), str(backup)])
        q.tick(api)
        original = result(q, api)
        assert original["state"] == "verified"
    with (state / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(BlockingIOError):
            main(["backup", str(state), str(backup)])
    main(["backup", str(state), str(backup)])
    main(["restore", str(backup), str(restored)])
    with pytest.raises(FileExistsError):
        main(["restore", str(backup), str(restored)])
    assert restored.stat().st_mode & 0o077 == 0
    q = Queue(restored / "queue.sqlite")
    with closing(q.db):
        assert result(q, api) == original
        with pytest.raises(Stop, match="decrease"):
            enqueue(q, api, attempts=1, evidence="next-review")


def test_health(tmp_path, capsys, caplog, monkeypatch):
    api = Fake()
    q = Queue(tmp_path / "queue.sqlite")
    lane = api.policy.lane
    now = int(time.time())

    def health():
        main(["health", str(tmp_path)])

    with closing(q.db):
        beat(q, lane, 0)
        health()
        assert not json.loads(capsys.readouterr().out)["lanes"][lane]["alert"]
        enqueue(q, api)
        monkeypatch.setattr("time.time", lambda: now + 4000)
        beat(q, lane, now + 4200)
        with pytest.raises(SystemExit):
            health()
        assert "Queue age" in caplog.text and "rate limit" in caplog.text
        assert json.loads(capsys.readouterr().out)["lanes"][lane]["pending"] == 1
        q.change(result(q, api), "merging", reason="uncertain")
        with pytest.raises(SystemExit):
            health()
        assert json.loads(capsys.readouterr().out)["lanes"][lane]["merging"] == 1
        assert "uncertain" not in caplog.text
