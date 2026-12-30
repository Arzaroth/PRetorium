import fcntl
import json
import runpy
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path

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


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ("UPDATE permits SET busy=1", "outstanding"),
        ("UPDATE permits SET run=NULL", "history changed"),
        ("DELETE FROM permits", "history changed"),
        ("UPDATE queue SET active=1", "not drained"),
        ("UPDATE queue SET attempts=1", "history changed"),
        ("UPDATE queue SET preview_run=22", "history changed"),
        ("ALTER TABLE queue ADD COLUMN extra INTEGER", "columns changed"),
    ],
)
def test_current_upgrade(tmp_path, change, error):
    verify = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / ".repo/verify_upgrade.py")
    )["verify"]
    api = Fake()
    before = tmp_path / "before.sqlite"
    after = tmp_path / "after.sqlite"
    queue = Queue(before)
    with closing(queue.db):
        enqueue(queue, api, attempts=2)
        queue.tick(api)
        queue.tick(api)
        beat(queue, api.policy.lane, 0)
    shutil.copyfile(before, after)
    with closing(sqlite3.connect(after)) as db, db:
        db.execute("DELETE FROM heartbeat")
    assert verify(before, after, current=True) == 1
    with pytest.raises(SystemExit, match="first migration"):
        verify(before, after)
    with closing(sqlite3.connect(after)) as db, db:
        db.execute(change)
    with pytest.raises(SystemExit, match=error):
        verify(before, after, current=True)
    with pytest.raises(SystemExit, match=error):
        verify(after, before, current=True)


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


def test_upgrade_drained_blood_queue(tmp_path):
    api = Fake()
    path = tmp_path / "queue.sqlite"
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE queue (
            id INTEGER PRIMARY KEY, lane TEXT NOT NULL, policy TEXT NOT NULL,
            live INTEGER NOT NULL, number INTEGER NOT NULL, head TEXT NOT NULL,
            actor TEXT NOT NULL, feedback TEXT NOT NULL, evidence TEXT NOT NULL,
            attempts INTEGER NOT NULL, created INTEGER NOT NULL, state TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1, reason TEXT DEFAULT '', base TEXT,
            candidate TEXT, tree TEXT, run INTEGER, result TEXT)""")
        db.executemany(
            """INSERT INTO queue VALUES (?, ?, ?, ?, 1, ?, 'alice', 'feedback',
                'prior-review', 2, 1000, ?, 0, '', ?, ?, ?, ?, ?)""",
            [
                (
                    i,
                    api.policy.lane,
                    api.policy.fingerprint,
                    live,
                    "a" * 40,
                    state,
                    "b" * 40,
                    "c" * 40,
                    "d" * 40,
                    100 + i,
                    merged,
                )
                for i, live, state, merged in (
                    (1, 0, "verified", None),
                    (2, 1, "merged", "e" * 40),
                )
            ],
        )
        history = [dict(row) for row in db.execute("SELECT * FROM queue ORDER BY id")]

    before = tmp_path / "before.sqlite"
    shutil.copyfile(path, before)
    verify = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / ".repo/verify_upgrade.py")
    )["verify"]
    for _ in range(2):
        queue = Queue(path)
        with closing(queue.db):
            assert queue.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert not queue.db.execute("SELECT 1 FROM permits").fetchall()
            assert not queue.rows("active")
            for previous in history:
                assert result(queue, api, previous["id"]) == previous | {
                    "started": previous["created"],
                    "preview": None,
                    "predecessor": None,
                    "preview_run": None,
                }
            queue.tick(api)
            assert not api.puts and not api.sent
            with pytest.raises(Stop, match="decrease"):
                enqueue(queue, api, attempts=1, evidence="subsequent-review")

        assert verify(before, path) == 2

    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE queue SET attempts=1 WHERE id=2")
    with pytest.raises(SystemExit, match="history changed"):
        verify(before, path)
