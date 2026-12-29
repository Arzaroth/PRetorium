import fcntl
import json
import logging
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from .policy import require

HEARTBEATS = """CREATE TABLE IF NOT EXISTS heartbeat(
    lane TEXT PRIMARY KEY, updated INTEGER NOT NULL, blocked INTEGER NOT NULL)"""


def beat(queue, lane, blocked):
    now = int(time.time())
    with queue.lock, queue.db:
        queue.db.execute(
            "INSERT OR REPLACE INTO heartbeat VALUES(?,?,?)", (lane, now, int(blocked))
        )
        oldest = queue.db.execute(
            "SELECT min(created) FROM queue WHERE lane=? AND active", (lane,)
        ).fetchone()[0]
    if oldest is not None and now - oldest >= 3600:
        logging.warning("Queue age %s %ds", lane, now - oldest)
    if blocked > now:
        logging.warning("GitHub rate limit %s until %s", lane, int(blocked))


def reader(state):
    return sqlite3.connect(
        (state / "queue.sqlite").resolve().as_uri() + "?mode=ro", uri=True
    )


def health(state):
    now = int(time.time())
    with closing(reader(state)) as db:
        lanes = {}
        for lane, updated, blocked in db.execute("""WITH watched AS (
                SELECT lane FROM heartbeat UNION SELECT lane FROM queue WHERE active
                UNION SELECT q.lane FROM permits p JOIN queue q ON p.job=q.id WHERE p.busy)
                SELECT lane,coalesce(updated,0),coalesce(blocked,0)
                FROM watched LEFT JOIN heartbeat USING(lane)"""):
            waiting, age, held = db.execute(
                """SELECT count(*),coalesce(?-min(created),0),
                count(*) FILTER(WHERE state='merging') FROM queue WHERE lane=? AND active""",
                (now, lane),
            ).fetchone()
            failed = db.execute(
                "SELECT count(*) FROM queue WHERE lane=? AND state='failed' AND created>=?",
                (lane, now - 3600),
            ).fetchone()[0]
            lanes[lane] = dict(
                pending=waiting,
                oldest_seconds=age,
                merging=held,
                failed_enqueued_last_hour=failed,
                heartbeat_age=now - updated,
                blocked_until=blocked,
                alert=bool(
                    held
                    or failed
                    or age >= 3600
                    or not 0 <= now - updated < 600
                    or blocked > now
                ),
            )
        busy, unknown = db.execute(
            "SELECT count(*),count(*) FILTER(WHERE run IS NULL AND started<=?) FROM permits WHERE busy",
            (now - 600,),
        ).fetchone()
        print(json.dumps(dict(lanes=lanes, occupied=busy, unknown_dispatches=unknown)))
        if not lanes or unknown or any(item["alert"] for item in lanes.values()):
            raise SystemExit(1)


def copy_drained(source: Path, destination: Path):
    with (source / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(reader(source)) as db:
            require(
                db.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
                "Invalid source database",
            )
            require(
                not db.execute(
                    "SELECT 1 FROM queue WHERE active UNION ALL SELECT 1 FROM permits WHERE busy"
                ).fetchone(),
                "Drain all lanes and reconcile outstanding runs first",
            )
            destination.mkdir(mode=0o700)
            target = destination / "queue.sqlite"
            target.touch(mode=0o600, exist_ok=False)
            with closing(sqlite3.connect(target)) as backup:
                db.backup(backup)
                require(
                    backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
                    "Invalid recovery copy",
                )
                with backup:
                    backup.execute("DELETE FROM heartbeat")
