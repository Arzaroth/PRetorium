import logging
import sqlite3
import time
from collections.abc import Callable
from threading import Lock

from .capacity import Capacity
from .engine import Refused, Stop, invoke
from .policy import require
from .preview import preview
from .recovery import HEARTBEATS

SCHEMA = """
CREATE TABLE IF NOT EXISTS queue (
    id INTEGER PRIMARY KEY, lane TEXT NOT NULL, policy TEXT NOT NULL, live INTEGER NOT NULL,
    number INTEGER NOT NULL, head TEXT NOT NULL, actor TEXT NOT NULL, feedback TEXT NOT NULL,
    evidence TEXT NOT NULL, attempts INTEGER NOT NULL, created INTEGER NOT NULL,
    state TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, reason TEXT DEFAULT '',
    base TEXT, candidate TEXT, tree TEXT, run INTEGER, result TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS pending ON queue(lane,number) WHERE active=1;
CREATE UNIQUE INDEX IF NOT EXISTS consent ON queue(lane,number,head,feedback,live,evidence);
"""


class Queue:
    def __init__(self, path, limit=4, reserve=1, previews=None):
        self.lock = Lock()
        self.locks: dict[str, Lock] = {}
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.capacity = Capacity(self, limit, reserve)
        self.db.execute(HEARTBEATS)
        self.previews = previews or {}
        with self.db:
            for field in ("preview TEXT", "preview_run INTEGER", "predecessor INTEGER"):
                if field.split()[0] not in {
                    r[1] for r in self.db.execute("PRAGMA table_info(queue)")
                }:
                    self.db.execute("ALTER TABLE queue ADD COLUMN " + field)
            self.db.execute(
                "UPDATE queue SET preview='unavailable' WHERE preview='dispatching'"
            )

    def rows(self, where, *args):
        with self.lock:
            return [
                dict(row)
                for row in self.db.execute("SELECT * FROM queue WHERE " + where, args)
            ]

    def change(self, row, state, active=True, **values):
        fields = {"state": state, "active": active, "reason": ""} | values
        if state == "dispatching":
            fields["started"] = int(time.time())
        clause = ",".join(f"{key}=?" for key in fields)
        with self.lock, self.db:
            if (
                state in ("merging", "verified", "dispatching")
                and row["state"] != "merging"
            ):
                self.check_deadline(row)
            changed = (
                self.db.execute(
                    f"UPDATE queue SET {clause} WHERE id=? AND active AND state=?",
                    (*fields.values(), row["id"], row["state"]),
                ).rowcount
                == 1
            )

            if changed and state == "dispatching":
                self.capacity.claim(row)
            if changed and (not active or state == "queued"):
                self.capacity.waiters.pop(row["id"], None)
            if changed and state != "testing":
                self.db.execute(
                    """UPDATE queue SET preview='invalidated' WHERE
                    preview IS NOT NULL AND (predecessor=? OR id=?)""",
                    (row["id"], row["id"]),
                )
            if changed and (
                state == "failed" or (state == "merging" and fields["reason"])
            ):
                logging.error(
                    "Mergeval %s lane=%s job=%s", state, row["lane"], row["id"]
                )
            return changed

    def command(
        self,
        api,
        actor,
        cmd,
        number=0,
        head="",
        review="",
        attempts=0,
        evidence="",
        job=0,
    ):
        p = api.policy
        selected = {}

        def result(job):
            records = self.rows("lane=? AND id=?", p.lane, job)
            require(records, "Unknown job")
            selected.update(records[0])
            return selected

        def cancel(before, after, active, values):
            require(
                selected["state"] == before and after == "cancelled",
                "Invalid cancellation",
            )
            return self.change(selected, after, active, **values)

        return invoke(
            "command",
            api,
            {
                "queue": lambda: self.rows(
                    "lane=? AND (active OR id IN (SELECT id FROM queue WHERE lane=? ORDER BY id DESC LIMIT 50)) ORDER BY id",
                    p.lane,
                    p.lane,
                ),
                "result": result,
                "change": cancel,
                "insert": lambda *args: self.insert(p, *args),
            },
            actor=actor,
            cmd=cmd,
            number=number,
            head=head,
            review=review,
            attempts=attempts,
            evidence=evidence,
            job=job,
        )

    def insert(self, p, number, head, actor, feedback, evidence, attempts):
        with self.lock, self.db:
            prior = self.db.execute(
                "SELECT max(attempts) FROM queue WHERE substr(lane,1,instr(lane,'@')-1)=? AND number=?",
                (p.repo, number),
            ).fetchone()[0]
            require(not prior or attempts >= prior, "OCR count cannot decrease")
            try:
                cur = self.db.execute(
                    """INSERT INTO queue(lane,policy,live,number,head,actor,feedback,evidence,attempts,created,state)
                    VALUES(?,?,?,?,?,?,?,?,?,?, 'queued')""",
                    (
                        p.lane,
                        p.fingerprint,
                        p.live,
                        number,
                        head,
                        actor,
                        feedback,
                        evidence,
                        attempts,
                        int(time.time()),
                    ),
                )
            except sqlite3.IntegrityError:
                raise Stop(
                    "Already queued or repeated evidence, check results before a fresh attestation"
                ) from None
            return cur.lastrowid

    def tick(self, api):
        with self.lock:
            guard = self.locks.setdefault(api.policy.lane, Lock())
        with guard:
            api.priority = False
            self.capacity.reap(api)
            self._tick(api)
            if blob := self.previews.get(api.policy.lane):
                preview(self, api, blob)

    def _tick(self, api):
        p = api.policy
        records = self.rows("lane=? AND active ORDER BY id LIMIT 1", p.lane)
        if not records:
            return
        row = records[0]
        api.priority = row["state"] in ("testing", "merging")
        if row["state"] == "queued" and 0 <= time.time() - row["created"] < 86400:
            with self.lock:
                if not self.capacity.eligible(row["id"], p.repo):
                    return
        reserved = None
        submit: Callable | None = None

        def read(path, body=None):
            data = api.read(path, body)
            if (
                path == f"/actions/runs/{row['run']}"
                and data.get("id") == row["run"]
                and data.get("status") == "completed"
            ):
                self.capacity.update(row["id"], False)
            return data

        def change(before, after, active, fields):
            nonlocal reserved, submit
            require(
                before == row["state"]
                and fields.keys()
                <= {"base", "candidate", "tree", "feedback", "reason", "run", "result"},
                "Invalid transition",
            )
            if after == "dispatching":
                submit = api.prepare_dispatch()
            if not self.change(row, after, active, **fields):
                return False
            if (before, after) in (("queued", "dispatching"), ("testing", "merging")):
                reserved = after
            row.update(fields, state=after, active=active)
            return True

        def verified():
            return bool(
                self.rows(
                    "lane=? AND policy=? AND run=? AND state='verified'",
                    p.lane,
                    p.fingerprint,
                    p.verified_run,
                )
            )

        def dispatch(inputs):
            nonlocal reserved
            require(
                reserved == row["state"] == "dispatching"
                and inputs
                == {k: row[k] for k in ("head", "base", "candidate", "tree")},
                "Dispatch without matching reservation",
            )
            reserved = None
            try:
                assert submit is not None
                run = submit(inputs)
            except Refused:
                self.capacity.update(row["id"], False)
                raise
            if type(run) is int and run > 0:
                self.capacity.update(row["id"], False, run)
            return run

        def merge(number, head):
            nonlocal reserved
            require(
                p.live
                and reserved == row["state"] == "merging"
                and number == row["number"]
                and head == row["head"],
                "Merge without matching reservation",
            )
            reserved = None
            return api.merge(number, head)

        try:
            invoke(
                "tick",
                api,
                {
                    "read": read,
                    "change": change,
                    "verified": verified,
                    "deadline": lambda: self.check_deadline(row),
                    "dispatch": dispatch,
                    "prepare": api.prepare_merge,
                    "merge": merge,
                },
                row=row,
                legacy=p.legacy_fingerprint,
            )
        except Exception as error:
            held = row["state"] == "merging"
            self.change(
                row,
                "merging" if held else "failed",
                held,
                reason="Engine interrupted, inspect job: " + type(error).__name__,
            )

    @staticmethod
    def check_deadline(row):
        started = row.get("started")
        if started is None:
            require(
                0 <= time.time() - row["created"] < 86400,
                "Queue wait expired, inspect again",
            )
        else:
            require(
                row["created"] <= started <= time.time() < started + 7200,
                "Execution window expired, inspect again",
            )
