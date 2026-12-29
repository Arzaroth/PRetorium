import json
import subprocess
import sys
import zipfile
from contextlib import closing, contextmanager

import pytest

from mergeval import engine
from mergeval.queue import Queue

from .fake import HEAD, Fake
from .test_policy import policy
from .test_queue import enqueue, result, verified


def test_native_bundle(tmp_path, monkeypatch):
    cfg = tmp_path / "policy"
    cfg.write_text(
        json.dumps(
            {"app": 1, "allowed_owners": ["Arzaroth"], "lanes": [vars(policy())]}
        )
    )
    target = tmp_path / "mergeval.pyz"
    subprocess.run(["mise-tasks/bundle", target], check=True)
    subprocess.run([sys.executable, "-I", target, "check", cfg], check=True)
    monkeypatch.setattr(engine, "__file__", str(target / "mergeval" / "engine.py"))
    path, private = engine.executable.__wrapped__()
    with private:
        assert path.stat().st_mode & 0o777 == 0o500
        with zipfile.ZipFile(target) as bundle:
            assert path.read_bytes() == bundle.read("engine")
    assert not path.exists()


@pytest.mark.parametrize("output", ["", '["done",true]'])
def test_bad_engine(monkeypatch, tmp_path, output):
    path = tmp_path / "bad"
    emit = f"echo '{output}'" if output else ":"
    path.write_text(f"#!/bin/sh\nread line\n{emit}\nexit 1\n")
    path.chmod(0o700)
    monkeypatch.setattr(engine, "executable", lambda: (path, None))
    with pytest.raises(engine.Stop, match="engine"):
        engine.invoke("policy")


def test_lost_engine_after_write(monkeypatch):
    api = Fake()
    queue = Queue(":memory:")
    with closing(queue.db):
        verified(queue, api)
        original = engine.process
        merge = api.merge

        @contextmanager
        def crash(path):
            with original(path) as child:

                def lose_response(*args):
                    merge(*args)
                    child.kill()
                    child.wait()

                api.merge = lose_response
                yield child

        with monkeypatch.context() as patch:
            patch.setattr(engine, "process", crash)
            queue.tick(api)
        assert result(queue, api, 2)["state"] == "merging"
        queue.tick(api)
        assert result(queue, api, 2)["state"] == "merged"
        assert api.puts == [(1, HEAD)]


def test_legacy_proof_only_valid_for_reconciliation():
    api = Fake()
    queue = Queue(":memory:")
    with closing(queue.db):
        verified(queue, api)
        legacy = api.policy.legacy_fingerprint
        with queue.db:
            queue.db.execute("UPDATE queue SET policy=? WHERE id=1", (legacy,))
        queue.tick(api)
        assert not api.puts and "dry run" in result(queue, api, 2)["reason"]
        with queue.db:
            queue.db.execute(
                "UPDATE queue SET policy=?,state='merging',active=1 WHERE id=2",
                (legacy,),
            )
        queue.tick(api)
        assert not api.puts and "Uncertain" in result(queue, api, 2)["reason"]
        api.merge(1, HEAD)
        queue.tick(api)
        assert result(queue, api, 2)["state"] == "merged"
        assert api.puts == [(1, HEAD)]


def test_large_feedback_and_consent_encoding():
    api = Fake()
    q = Queue(":memory:")
    comments = [{"body": "漢字☀\n" * 17000}]
    api.paths["/issues/1/comments?per_page=100"] = comments
    with closing(q.db):
        proof = q.command(api, "alice", "inspect", 1, HEAD)
        assert proof["feedback"] == engine.digest([api.review, comments, [], []])
        assert proof["review"] == engine.digest(
            ["alice", api.policy.fingerprint, False, 1, HEAD, proof["feedback"]]
        )
        enqueue(q, api)
        comments[0]["body"] += "!"
        q.tick(api)
        assert "Feedback changed" in result(q, api)["reason"]
        assert not api.sent


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("ordered_parents", "parents"),
        ("workflow", "workflow changed"),
        ("check_duplicate", "ambiguous"),
        ("pagination", "Too many review"),
        ("missing_decision", "reviewDecision"),
        ("skipped", "validation job"),
        ("tip_race", "Tips changed"),
    ],
)
def test_recheck_before_live_merge(case, reason):
    from .fake import BASE, MERGE

    api = Fake()
    queue = Queue(":memory:")
    with closing(queue.db):
        verified(queue, api)
        if case == "ordered_parents":
            api.paths["/git/commits/" + MERGE]["parents"].reverse()
        if case == "workflow":
            api.paths["/contents/.github/workflows/mergeval.yml?ref=" + BASE]["sha"] = (
                HEAD
            )
        if case == "check_duplicate":
            data = api.paths[f"/commits/{HEAD}/check-runs?per_page=100"]
            data["check_runs"] *= 2
            data["total_count"] = 2
        if case == "pagination":
            api.review["latestReviews"]["pageInfo"]["hasNextPage"] = True
        if case == "missing_decision":
            del api.review["reviewDecision"]
        if case == "skipped":
            api.paths["/actions/runs/42/jobs?per_page=100"]["jobs"][0]["conclusion"] = (
                "skipped"
            )
        if case == "tip_race":
            read = api.read

            def move_target(path, body=None):
                if path == "/pulls/1/comments?per_page=100":
                    api.paths["/git/ref/heads/master"]["object"]["sha"] = HEAD
                    api.pr["base"]["sha"] = HEAD
                return read(path, body)

            api.read = move_target
        queue.tick(api)
        row = result(queue, api, 2)
        assert not api.puts and row["state"] == "failed"
        assert reason in row["reason"]


def test_squash_recovery_requires_only_the_tested_base():
    api = Fake(policy(method="squash"))
    queue = Queue(":memory:")
    with closing(queue.db):
        enqueue(queue, api)
        queue.tick(api)
        queue.tick(api)
        api.policy = policy(method="squash", live=True, verified_run=42)
        enqueue(queue, api)
        queue.tick(api)
        queue.tick(api)
        row = result(queue, api, 2)
        assert row["state"] == "merging" and "MISMATCH" in row["reason"]
        api.paths["/git/commits/" + row["result"]]["parents"].pop()
        queue.tick(api)
        assert result(queue, api, 2)["state"] == "merged"
        assert api.puts == [(1, HEAD)]


def test_engine_preserves_github_refusal():
    from mergeval.gates import snapshot

    def reject(*args):
        raise engine.Refused("403")

    api = Fake()
    api.read = reject
    with pytest.raises(engine.Refused, match="403"):
        snapshot(api, 1, HEAD)
