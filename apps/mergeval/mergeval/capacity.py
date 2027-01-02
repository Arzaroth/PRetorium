import logging
import time

from .engine import Retry, Stop
from .policy import require
from .preview import finish

SCHEMA = """
CREATE TABLE IF NOT EXISTS permits (
    ticket INTEGER PRIMARY KEY, job INTEGER NOT NULL, preview INTEGER NOT NULL,
    repo TEXT NOT NULL, started INTEGER NOT NULL, run INTEGER,
    busy INTEGER NOT NULL DEFAULT 1, UNIQUE(job, preview)
);
CREATE INDEX IF NOT EXISTS occupied ON permits(busy);
CREATE INDEX IF NOT EXISTS history ON permits(repo, preview, ticket);
"""


class Capacity:
    def __init__(self, queue, limit, reserve):
        require(
            type(limit) is int and type(reserve) is int and 1 <= reserve <= limit <= 64,
            "Invalid runner limits",
        )
        self.queue = queue
        self.limit = limit
        self.reserve = reserve
        self.waiters: dict[int, tuple[str, float]] = {}
        db = queue.db
        db.executescript(SCHEMA)
        if "started" not in {r[1] for r in db.execute("PRAGMA table_info(queue)")}:
            with db:
                db.execute("ALTER TABLE queue ADD COLUMN started INTEGER")
                db.execute("UPDATE queue SET started=created WHERE state!='queued'")
                db.execute("""INSERT OR IGNORE INTO permits(job,preview,repo,started,run)
                    SELECT id,0,substr(lane,1,instr(lane,'@')-1),created,run FROM queue
                    WHERE active AND state IN ('testing','dispatching')""")

    def eligible(self, job, repo, preview=False):
        now = time.monotonic()
        db = self.queue.db
        self.waiters = {k: v for k, v in self.waiters.items() if v[1] > now}
        if not preview:
            self.waiters[job] = (repo, now + 90)
        used, extra = db.execute(
            "SELECT count(*),coalesce(sum(preview),0) FROM permits WHERE busy=1"
        ).fetchone()
        if used >= self.limit:
            return False
        if preview:
            return not self.waiters and extra < self.limit - self.reserve

        def rank(k):
            owner = self.waiters[k][0]
            turn = db.execute(
                "SELECT coalesce(max(ticket),0) FROM permits WHERE repo=? AND preview=0",
                (owner,),
            ).fetchone()[0]
            return turn, k

        return job in sorted(self.waiters, key=rank)[: self.limit - used]

    def claim(self, row, preview=False):
        job = row["id"]
        repo = row["lane"].split("@")[0]
        if not self.eligible(job, repo, preview):
            raise Retry("Waiting for integration capacity")
        self.waiters.pop(job, None)
        self.queue.db.execute(
            "INSERT INTO permits(job,preview,repo,started) VALUES(?,?,?,?)",
            (job, preview, repo, int(time.time())),
        )

    def update(self, job, preview, run=None):
        with self.queue.lock, self.queue.db:
            self.queue.db.execute(
                "UPDATE permits SET run=coalesce(?,run),busy=? WHERE job=? AND preview=?",
                (run, run is not None, job, preview),
            )

    def reap(self, api):
        with self.queue.lock, self.queue.db:
            db = self.queue.db
            db.execute(
                "UPDATE permits SET busy=0 WHERE busy=1 AND run IS NULL AND started<=?",
                (time.time() - 86400,),
            )
            rows = db.execute(
                """SELECT job,p.preview,p.run FROM permits p JOIN queue q ON q.id=p.job
                WHERE q.lane=? AND busy=1 AND p.run IS NOT NULL AND
                (p.preview=1 OR NOT q.active OR q.state!='testing')""",
                (api.policy.lane,),
            ).fetchall()
        for job, preview, run in rows:
            try:
                status = api.read(f"/actions/runs/{run}")
                if (
                    not isinstance(status, dict)
                    or status.get("id") != run
                    or not isinstance(status.get("status"), str)
                ):
                    logging.warning("Invalid detached run response job=%s", job)
                    continue
                if status["status"] == "completed":
                    if preview:
                        with self.queue.lock, self.queue.db:
                            finish(self.queue.db, job, status)
                    self.update(job, preview)
            except (Retry, Stop):
                continue
