import sqlite3
import time
from threading import Lock

from .gates import inputs, merged_commit, snapshot, tips, validated
from .github import Refused
from .policy import Retry, Stop, digest, require, sha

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
    def __init__(self, path):
        self.lock = Lock()
        self.locks: dict[str, Lock] = {}
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def rows(self, where, *args):
        with self.lock:
            return [
                dict(row)
                for row in self.db.execute("SELECT * FROM queue WHERE " + where, args)
            ]

    def change(self, row, state, active=True, **values):
        fields = {"state": state, "active": active, "reason": ""} | values
        clause = ",".join(f"{key}=?" for key in fields)
        with self.lock, self.db:
            if (
                state in ("merging", "verified", "dispatching")
                and row["state"] != "merging"
            ):
                self.check_deadline(row)
            return (
                self.db.execute(
                    f"UPDATE queue SET {clause} WHERE id=? AND active AND state=?",
                    (*fields.values(), row["id"], row["state"]),
                ).rowcount
                == 1
            )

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
        require(actor in p.operators, "Unauthorized operator")
        if cmd == "queue":
            return self.rows(
                "lane=? AND (active OR id IN (SELECT id FROM queue WHERE lane=? ORDER BY id DESC LIMIT 50)) ORDER BY id",
                p.lane,
                p.lane,
            )
        if cmd in ("result", "cancel"):
            records = self.rows("lane=? AND id=?", p.lane, job)
            require(records, "Unknown job")
            row = records[0]
            if cmd == "cancel":
                require(
                    row["state"] in ("queued", "dispatching", "testing")
                    and self.change(
                        row, "cancelled", False, reason="Cancelled by " + actor
                    ),
                    "Too late to cancel",
                )
            return self.rows("id=?", job)[0]
        require(
            cmd in ("inspect", "enqueue") and type(number) is int and number > 0,
            "Expected a positive PR number",
        )
        current = snapshot(api, number, head)
        consent = digest(
            [actor, p.fingerprint, p.live, number, head, current["feedback"]]
        )
        if cmd == "inspect":
            return current | dict(
                review=consent, live=p.live, ocr=p.ocr, coderabbit=p.coderabbit
            )
        require(
            review == consent, "Inspect again and review changed feedback or policy"
        )
        require(
            type(attempts) is int
            and attempts in (1, 2)
            and isinstance(evidence, str)
            and 8 <= len(evidence.strip()) <= 500,
            "Attest one or two OCR attempts and supply a review evidence reference",
        )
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
                        current["feedback"],
                        evidence,
                        attempts,
                        int(time.time()),
                    ),
                )
            except sqlite3.IntegrityError:
                raise Stop(
                    "Already queued or repeated evidence, check results before a fresh attestation"
                ) from None
            return {"job": cur.lastrowid, "live": p.live}

    def tick(self, api):
        with self.lock:
            guard = self.locks.setdefault(api.policy.lane, Lock())
        with guard:
            self._tick(api)

    def _tick(self, api):
        p = api.policy
        records = self.rows("lane=? AND active ORDER BY id LIMIT 1", p.lane)
        if not records:
            return
        row = records[0]
        try:
            if row["state"] == "merging":
                self.reconcile(api, row)
                return
            require(
                row["state"] != "dispatching",
                "Interrupted dispatch, inspect Actions before re-enqueue",
            )
            require(
                row["policy"] == p.fingerprint and row["live"] == p.live,
                "Policy changed, re-enqueue",
            )
            self.check_deadline(row)
            if p.live:
                require(
                    self.rows(
                        "lane=? AND policy=? AND run=? AND state='verified'",
                        p.lane,
                        p.fingerprint,
                        p.verified_run,
                    ),
                    "No matching successful dry run",
                )
            self.advance(api, row)
        except Exception as error:
            message = (
                str(error)
                if isinstance(error, (Stop, Retry))
                else "Integration error: " + type(error).__name__
            )
            if row["state"] == "merging":
                self.change(
                    row, "merging", reason="Lane held for reconciliation: " + message
                )
            elif isinstance(error, Retry) and row["state"] != "dispatching":
                self.change(row, row["state"], reason=message)
            else:
                self.change(row, "failed", False, reason=message)

    @staticmethod
    def check_deadline(row):
        require(
            0 <= time.time() - row["created"] < 7200,
            "Two-hour review window expired, inspect again",
        )

    def advance(self, api, row):
        number, head = row["number"], row["head"]
        if row["state"] == "queued":
            current = snapshot(api, number, head)
            require(
                current["feedback"] == row["feedback"], "Feedback changed, re-review"
            )
            if not self.change(row, "dispatching", **current):
                return
            row.update(current, state="dispatching")
            run = api.dispatch(inputs(row))
            require(type(run) is int and run > 0, "Missing workflow run ID")
            self.change(row, "testing", run=run)
            return
        if not validated(api, row):
            return
        if row["live"]:
            api.prepare_merge()
        current = snapshot(api, number, head)
        require(
            all(row[key] == v for key, v in current.items()),
            "Stale integration or feedback, re-review",
        )
        require(
            tips(api, number, head) == (row["base"], row["candidate"]),
            "Tips changed before merge",
        )
        if not row["live"]:
            self.change(row, "verified", False, reason="Dry run only")
        elif self.change(row, "merging"):
            row["state"] = "merging"
            try:
                result = sha(api.merge(number, head))
            except Refused as error:
                self.change(row, "failed", False, reason=str(error))
                return
            self.change(row, "merging", result=result)
            row["result"] = result
            self.reconcile(api, row)

    def reconcile(self, api, row):
        require(
            row["policy"] == api.policy.fingerprint,
            "Restore the reserved policy before reconciling",
        )
        pr = api.read(f"/pulls/{row['number']}")
        require(pr["merged"] is True, "Uncertain merge outcome, check PR and audit log")
        actual = merged_commit(api, row["number"])
        require(
            pr["base"]["ref"] == api.policy.branch
            and pr["base"]["repo"]["id"] == api.policy.repository_id
            and pr["head"]["sha"] == row["head"]
            and row["result"] in (None, actual),
            "Unexpected PR merge identity",
        )
        commit = api.read("/git/commits/" + actual)
        parents = [row["base"]] + (
            [row["head"]] if api.policy.method == "merge" else []
        )
        require(
            commit["tree"]["sha"] == row["tree"]
            and [v["sha"] for v in commit["parents"]] == parents,
            "MERGE MISMATCH: inspect actual tree and parents",
        )
        self.change(row, "merged", False, result=actual)
