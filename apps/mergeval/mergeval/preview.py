from .engine import Refused, Retry, Stop, invoke
from .policy import require


def preview(queue, api, blob):
    lane = api.policy.lane
    rows = queue.rows("lane=? AND active ORDER BY id LIMIT 2", lane)
    if len(rows) != 2:
        return
    first, second = rows
    if first["state"] != "testing" or second["state"] != "queued" or second["preview"]:
        return
    job = second["id"]
    with queue.lock:
        if not queue.capacity.eligible(job, api.policy.repo, True):
            return
    api.priority = False
    try:
        queue.check_deadline(first)
        queue.check_deadline(second)
        inputs = invoke("preview", api, first=first, second=second, blob=blob)
        require(
            inputs
            == dict(
                base=first["base"], predecessor=first["candidate"], head=second["head"]
            ),
            "Invalid prediction",
        )
        submit = api.prepare_dispatch()
        with queue.lock, queue.db:
            queue.check_deadline(first)
            queue.check_deadline(second)
            if not queue.db.execute(
                """UPDATE queue SET preview='dispatching', predecessor=?
                WHERE id=? AND active AND state='queued' AND preview IS NULL
                AND EXISTS (SELECT 1 FROM queue WHERE id=? AND active AND state='testing')""",
                (first["id"], job, first["id"]),
            ).rowcount:
                return
            queue.capacity.claim(second, True)
    except (Stop, Retry):
        return
    try:
        run = submit(inputs, "mergeval-preview.yml")
        require(type(run) is int and run > 0, "Invalid preview run")
    except (Stop, Retry) as error:
        if isinstance(error, Refused):
            queue.capacity.update(job, True)
        with queue.lock, queue.db:
            queue.db.execute(
                "UPDATE queue SET preview='unavailable' WHERE id=? AND preview='dispatching'",
                (job,),
            )
        return
    with queue.lock, queue.db:
        queue.db.execute(
            "UPDATE permits SET run=? WHERE job=? AND preview=1", (run, job)
        )
        queue.db.execute(
            """UPDATE queue SET preview_run=?, preview=CASE WHEN preview='dispatching'
            THEN 'testing' ELSE preview END WHERE id=?""",
            (run, job),
        )


def finish(db, job, status):
    row = db.execute(
        """SELECT q.head,first.base,first.candidate,first.lane FROM queue q JOIN queue first
        ON first.id=q.predecessor WHERE q.id=? AND q.preview='testing'""",
        (job,),
    ).fetchone()
    if not row:
        return
    head, base, candidate, lane = row
    expected = dict(
        event="workflow_dispatch",
        path=".github/workflows/mergeval-preview.yml",
        head_branch=lane.split("@")[1],
        head_sha=base,
        run_attempt=1,
        display_title=f"Preview {candidate} {head}",
    )
    state = "unavailable"
    if all(status.get(k) == v for k, v in expected.items()):
        state = "passed" if status.get("conclusion") == "success" else "failed"
    db.execute("UPDATE queue SET preview=? WHERE id=?", (state, job))
