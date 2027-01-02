from contextlib import closing

import pytest

from mergeval.engine import Refused
from mergeval.queue import Queue
from mergeval.service import policies

from .fake import BASE, HEAD, MERGE, Fake
from .test_queue import enqueue, result

PIN = "9" * 40


def setup(limit=2):
    api = Fake()
    cfg = {
        "app": 1,
        "allowed_owners": ["Arzaroth"],
        "lanes": [vars(api.policy)],
        "previews": {api.policy.lane: PIN},
    }
    policies(cfg)
    q = Queue(":memory:", limit=limit, previews=cfg["previews"])
    api.paths["/contents/.github/workflows/mergeval-preview.yml?ref=" + BASE] = {
        "sha": PIN,
        "type": "file",
    }
    enqueue(q, api)
    enqueue(q, api, 2)
    api.run["status"] = "in_progress"
    return q, api


@pytest.mark.parametrize(
    "problem",
    [
        "success",
        "failure",
        "wrong_run",
        "denied",
        "stale",
        "reserved",
        "cancel",
        "race",
    ],
)
def test_preview_is_never_merge_evidence(problem):
    q, api = setup(1 if problem == "reserved" else 2)
    with closing(q.db):

        def dispatch(inputs, workflow=None):
            api.sent.append(workflow)
            if not workflow:
                return 42
            assert inputs == dict(base=BASE, predecessor=MERGE, head=HEAD)
            assert workflow == "mergeval-preview.yml"
            if problem == "denied":
                raise Refused("no")
            if problem == "race":
                q.command(api, "alice", "cancel", job=2)
            api.paths["/actions/runs/43"] = dict(
                api.run,
                id=43,
                status="completed",
                conclusion=problem,
                head_sha=HEAD if problem == "wrong_run" else BASE,
                path=".github/workflows/mergeval-preview.yml",
                display_title=f"Preview {MERGE} {HEAD}",
            )
            return 43

        api.dispatch = dispatch
        if problem == "stale":
            api.paths["/pulls/2"]["head"]["sha"] = BASE
        q.tick(api)
        if problem in ("reserved", "stale"):
            assert api.sent == [None]
            return
        assert len(api.sent) == 2
        if problem == "cancel":
            q.command(api, "alice", "cancel", job=1)
        q.tick(api)
        row = result(q, api, 2)
        if problem in ("cancel", "race"):
            assert row["preview"] == "invalidated"
            return
        expected = {"success": "passed", "failure": "failed"}.get(
            problem, "unavailable"
        )
        assert row["state"] == "queued" and row["preview"] == expected
        api.run["status"] = "completed"
        q.tick(api)
        assert result(q, api, 2)["preview"] == "invalidated"
        q.tick(api)
        assert api.sent == [None, "mergeval-preview.yml", None]
        assert result(q, api, 2)["state"] == "testing" and not api.puts


def test_predecessor_cancel_during_snapshot():
    q, api = setup()
    with closing(q.db):
        read = api.read

        def race(path, body=None):
            if "preview.yml" in path:
                q.command(api, "alice", "cancel", job=1)
            return read(path, body)

        api.read = race
        q.tick(api)
        assert len(api.sent) == 1
