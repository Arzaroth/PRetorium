from contextlib import closing

from mergeval import github
from mergeval.queue import Queue

from .fake import BASE, HEAD, MERGE, TREE, Fake


def test_dry_run_restarts_without_contents_write_or_redispatch(tmp_path, monkeypatch):
    fixture = Fake()
    policy = fixture.policy
    root = "/repos/" + policy.repo
    issued = []
    dispatches = []

    def request(method, path, token, body=None):
        if path == f"/app/installations/{policy.installation}/access_tokens":
            assert method == "POST"
            assert token == "signed"
            assert body["repository_ids"] == [policy.repository_id]
            permissions = body["permissions"]
            issued.append(permissions)
            return {
                "token": "dispatcher"
                if permissions.get("actions") == "write"
                else "reader"
            }
        if path == "/graphql":
            assert token == "reader" and method == "POST"
            return fixture.read("", body)
        assert path.startswith(root + "/")
        if method == "POST":
            assert token == "dispatcher"
            assert path == root + "/actions/workflows/mergeval.yml/dispatches"
            dispatches.append(body)
            return {"workflow_run_id": 42}
        assert token == "reader" and method == "GET"
        return fixture.read(path.removeprefix(root))

    monkeypatch.setattr(github, "request", request)
    monkeypatch.setattr(github, "jwt", lambda app, key: "signed")
    db = tmp_path / "queue.sqlite"
    api = github.GitHub(policy, 1, tmp_path / "unused")
    queue = Queue(db)
    with closing(queue.db):
        proof = queue.command(api, "alice", "inspect", 1, HEAD)
        job = queue.command(
            api, "alice", "enqueue", 1, HEAD, proof["review"], 1, "review-log"
        )
        assert not job["live"]
        queue.tick(api)
        row = queue.command(api, "alice", "result", job=job["job"])
        assert row["state"] == "testing" and row["run"] == 42

    resumed = Queue(db)
    with closing(resumed.db):
        api = github.GitHub(policy, 1, tmp_path / "unused")
        resumed.tick(api)
        row = resumed.command(api, "alice", "result", job=job["job"])
        assert row["state"] == "verified"
        assert row["run"] == 42 and row["result"] is None

    reader = dict.fromkeys(
        ["pull_requests", "contents", "checks", "statuses", "actions"], "read"
    )
    assert issued == [reader, {"actions": "write"}, reader]
    assert dispatches == [
        {
            "ref": policy.branch,
            "inputs": {"base": BASE, "head": HEAD, "candidate": MERGE, "tree": TREE},
        }
    ]
