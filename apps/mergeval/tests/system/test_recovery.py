import fcntl
import json
import shutil
import sqlite3
import time
from contextlib import closing

from bench import STATE, Bench, until
from world import WORK

LANE = "Arzaroth/Example@master"


class Recovery(Bench):
    def setUp(self):
        super().setUp()
        for name in ("backup", "restored"):
            shutil.rmtree(WORK / name, ignore_errors=True)

    def health(self):
        done = self.program("health", STATE)
        return done.returncode, json.loads(done.stdout)

    def test_a_drained_queue_survives_backup_and_restore(self):
        self.start()
        self.enqueue(attempts=2)
        run = until(lambda: self.world.dispatches)[0]["run"]
        until(lambda: self.call("result", 1)["state"] == "testing")
        busy = self.program("backup", STATE, WORK / "backup")
        self.assertNotEqual(busy.returncode, 0)
        self.assertFalse((WORK / "backup").exists())
        self.stop()
        active = self.program("backup", STATE, WORK / "backup")
        self.assertNotEqual(active.returncode, 0)
        self.assertIn(
            "Drain all lanes and reconcile outstanding runs first", active.stderr
        )
        self.assertFalse((WORK / "backup").exists())
        self.world.finish(run)
        self.round()
        before = self.sql("SELECT * FROM queue")
        for source, target in ((STATE, "backup"), (WORK / "backup", "restored")):
            done = self.program(
                "backup" if target == "backup" else "restore", source, WORK / target
            )
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertNotEqual(
                self.program("restore", source, WORK / target).returncode, 0
            )
        self.assertEqual((WORK / "restored").stat().st_mode & 0o777, 0o700)
        self.assertEqual(
            (WORK / "restored" / "queue.sqlite").stat().st_mode & 0o777, 0o600
        )
        shutil.rmtree(STATE)
        shutil.copytree(WORK / "restored", STATE)
        self.assertEqual(self.sql("SELECT * FROM queue"), before)
        self.assertEqual(self.sql("SELECT * FROM heartbeat"), [])
        self.start()
        self.assertEqual(self.call("result", 1), before[0])

    def test_two_services_never_share_a_state(self):
        self.start()
        with (STATE / "lock").open("a") as lock:
            with self.assertRaises(BlockingIOError):
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.stop()
        with (STATE / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaises(AssertionError):
                self.start()
            self.assertNotEqual(
                self.program("backup", STATE, WORK / "backup").returncode, 0
            )

    def test_health_reports_what_needs_a_person(self):
        self.round()
        calm = dict(
            pending=0,
            oldest_seconds=0,
            merging=0,
            failed_enqueued_last_hour=0,
            blocked_until=0,
            alert=False,
        )
        code, found = self.health()
        age = found["lanes"][LANE].pop("heartbeat_age")
        self.assertEqual(
            (code, found),
            (0, dict(lanes={LANE: calm}, occupied=0, unknown_dispatches=0)),
        )
        self.assertLess(age, 60)
        now = int(time.time())
        fields = "lane,policy,live,number,head,actor,feedback,evidence,attempts,created,state,active"

        def job(number, state, age, active):
            values = [
                LANE,
                "p",
                0,
                number,
                self.head,
                "root",
                "f",
                f"log-{number}",
                1,
                now - age,
                state,
                active,
            ]
            self.sql(
                f"INSERT INTO queue({fields}) VALUES({','.join('?' * 12)})", *values
            )

        cases = [
            (lambda: job(1, "queued", 100, 1), dict(pending=1, alert=False)),
            (lambda: job(2, "queued", 4000, 1), dict(pending=2, alert=True)),
            (lambda: job(3, "merging", 10, 1), dict(pending=3, merging=1, alert=True)),
            (lambda: job(4, "failed", 4000, 0), dict(failed_enqueued_last_hour=0)),
            (
                lambda: job(5, "failed", 10, 0),
                dict(failed_enqueued_last_hour=1, alert=True),
            ),
            (
                lambda: self.sql("UPDATE heartbeat SET blocked=?", now + 500),
                dict(blocked_until=now + 500),
            ),
            (
                lambda: self.sql("DELETE FROM heartbeat"),
                dict(blocked_until=0, alert=True),
            ),
        ]
        for change, expected in cases:
            change()
            code, found = self.health()
            lane = found["lanes"][LANE]
            self.assertEqual({key: lane[key] for key in expected}, expected)
            self.assertEqual(code, int(lane["alert"]))
        self.assertGreaterEqual(lane["oldest_seconds"], 4000)
        self.assertGreaterEqual(lane["heartbeat_age"], now)
        self.sql("DELETE FROM queue")
        self.sql("INSERT INTO heartbeat VALUES(?,?,0)", LANE, now)
        self.assertEqual(self.health()[0], 0)
        self.sql(
            "INSERT INTO permits(job,preview,repo,started) VALUES(1,0,'x',?)", now - 700
        )
        code, found = self.health()
        self.assertEqual(
            (code, found["occupied"], found["unknown_dispatches"]), (1, 1, 1)
        )

    def test_a_database_from_the_first_release_is_upgraded(self):
        self.start()
        self.enqueue()
        run = until(lambda: self.world.dispatches)[0]["run"]
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.stop()
        old = "id,lane,policy,live,number,head,actor,feedback,evidence,attempts,created,state,active,reason,base,candidate,tree,run,result"
        with closing(sqlite3.connect(STATE / "queue.sqlite")) as db, db:
            db.executescript(f"""CREATE TABLE kept (
                id INTEGER PRIMARY KEY, lane TEXT NOT NULL, policy TEXT NOT NULL, live INTEGER NOT NULL,
                number INTEGER NOT NULL, head TEXT NOT NULL, actor TEXT NOT NULL, feedback TEXT NOT NULL,
                evidence TEXT NOT NULL, attempts INTEGER NOT NULL, created INTEGER NOT NULL,
                state TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, reason TEXT DEFAULT '',
                base TEXT, candidate TEXT, tree TEXT, run INTEGER, result TEXT);
                INSERT INTO kept SELECT {old} FROM queue;
                DROP TABLE queue; DROP TABLE permits; DROP TABLE heartbeat;
                ALTER TABLE kept RENAME TO queue;
                CREATE UNIQUE INDEX pending ON queue(lane,number) WHERE active=1;
                CREATE UNIQUE INDEX consent ON queue(lane,number,head,feedback,live,evidence);""")
        self.round()
        (row,) = self.sql("SELECT * FROM queue")
        self.assertEqual(
            (row["state"], row["started"], row["preview"]),
            ("testing", row["created"], None),
        )
        self.assertEqual(
            self.sql("SELECT job, preview, run, busy FROM permits"),
            [dict(job=1, preview=0, run=run, busy=1)],
        )
        self.world.finish(run)
        self.round()
        self.assertEqual(self.jobs("state"), [("verified",)])

    def test_an_interrupted_preview_is_not_repeated(self):
        self.round()
        fields = "lane,policy,live,number,head,actor,feedback,evidence,attempts,created,state,active,preview"
        values = [
            LANE,
            "p",
            0,
            1,
            self.head,
            "root",
            "f",
            "log",
            1,
            1,
            "failed",
            0,
            "dispatching",
        ]
        self.sql(f"INSERT INTO queue({fields}) VALUES({','.join('?' * 13)})", *values)
        self.round()
        self.assertEqual(self.jobs("preview"), [("unavailable",)])
