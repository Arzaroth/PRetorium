import io
import json
import subprocess
import urllib.error
from unittest.mock import Mock

import pytest

from mergeval import github
from mergeval.gates import inputs, snapshot, validated
from mergeval.policy import Retry, Stop

from .fake import BASE, HEAD, MERGE, RESULT, TREE, Fake
from .test_policy import policy


def test_graphql_uses_lane_owner_for_review_and_recovery():
    from mergeval.gates import merged_commit

    api = Fake(policy(repo="Example-Org/Widget", allowed_owners=["Example-Org"]))
    api.read = Mock(wraps=api.read)
    snapshot(api, 1, HEAD)
    api.review["mergeCommit"] = {"oid": RESULT}
    assert merged_commit(api, 1) == RESULT
    queries = [call.args[1] for call in api.read.call_args_list if call.args[0] == ""]
    assert len(queries) == 2
    for query in queries:
        assert query["variables"] == {
            "owner": "Example-Org",
            "name": "Widget",
            "number": 1,
        }


def test_installation(monkeypatch, tmp_path):
    key = tmp_path / "temporary"
    subprocess.run(["openssl", "genrsa", "-out", key, "2048"], check=True)
    opener = Mock()
    monkeypatch.setattr(urllib.request, "build_opener", lambda redirect: opener)

    def reply(**body):
        f = io.BytesIO(json.dumps(body).encode())
        f.headers = {}
        return f

    response = reply()
    response.headers["Link"] = 'foo; rel="next"'
    opener.open.side_effect = [
        reply(token="read"),
        reply(ok=1),
        reply(ok=2),
        reply(token="dispatch"),
        reply(workflow_run_id=42),
        reply(token="write"),
        reply(merged=True, sha=RESULT),
        response,
        TimeoutError(),
        *[urllib.error.HTTPError("", code, "", {}, None) for code in (503, 409)],
    ]
    api = github.GitHub(policy(), 123, key)
    with pytest.raises(Stop):
        api.prepare_merge()
    api.policy = policy(live=True, verified_run=42)
    assert api.read("/sample") == {"ok": 1}
    assert api.read("", {"query": "query"}) == {"ok": 2}
    assert api.prepare_dispatch()({}) == 42
    api.prepare_merge()
    assert api.merge(1, HEAD) == RESULT
    calls = [c.args[0] for c in opener.open.call_args_list]
    assert json.loads(calls[5].data) == {
        "repository_ids": [1],
        "permissions": {"contents": "write"},
    }
    assert calls[6].method == "PUT" and json.loads(calls[6].data) == dict(
        sha=HEAD, merge_method="merge"
    )
    assert github.NoRedirect().redirect_request() is None
    for error in (Stop, Retry, Retry, Stop):
        with pytest.raises(error):
            api.read("/sample")


def test_review():
    api = Fake(
        policy(
            approvals=1,
            ocr="hosted",
            coderabbit=True,
            statuses={"OCR / review": "publisher", "OCR / baseline": "publisher"},
        )
    )
    for context in api.policy.statuses:
        api.paths[f"/commits/{HEAD}/statuses?per_page=100"].append(
            dict(
                context=context,
                state="success",
                creator=dict(login="publisher"),
                description="No findings reported · 1 reviewed · 0 excluded · 0 findings",
            )
        )
    api.review["latestReviews"]["nodes"].append(
        dict(author=dict(login="person"), state="APPROVED", commit=dict(oid=HEAD))
    )
    reviews = api.paths["/pulls/1/reviews?per_page=100"]
    reviews.append(
        dict(user=dict(login="person", type="User"), commit_id=HEAD, state="APPROVED")
    )
    with pytest.raises(Stop, match="review rejected: missing"):
        snapshot(api, 1, HEAD)
    api.paths["/issues/1/comments?per_page=100"].append(
        dict(
            user=dict(login="publisher"),
            body="\n\n".join(
                [
                    f"<!-- ocr-v1 Example 1 {HEAD} -->",
                    "Initial review · One follow-up available on new commits.",
                    "### sOCRates · No findings reported",
                    f"`{HEAD[:12]}` · 1 reviewed · 0 excluded",
                    "0 new · 0 recurring · 0 no longer reported",
                ]
            ),
        )
    )
    with pytest.raises(Stop, match="CodeRabbit"):
        snapshot(api, 1, HEAD)
    reviews.append(
        dict(
            user=dict(login="coderabbitai[bot]", type="Bot"),
            commit_id=HEAD,
            state="COMMENTED",
            body="Actionable comments posted: 3",
        )
    )
    row = snapshot(api, 1, HEAD) | dict(head=HEAD, run=42)
    assert inputs(row) == dict(head=HEAD, candidate=MERGE, base=BASE, tree=TREE)
    assert validated(api, row)
    api.run["status"] = "queued"
    assert not validated(api, row)
    api.run["run_attempt"] = 2
    with pytest.raises(Stop):
        validated(api, row)
    reviews.pop(0)
    with pytest.raises(Stop, match="approval"):
        snapshot(api, 1, HEAD)


def test_fail_closed():
    api = Fake()
    api.pr["mergeable"] = None
    with pytest.raises(Retry):
        snapshot(api, 1, HEAD)
    api.pr["mergeable"] = True
    api.review["reviewThreads"]["nodes"] = [{"isResolved": False}]
    with pytest.raises(Stop, match="threads"):
        snapshot(api, 1, HEAD)
    api.review["reviewThreads"]["nodes"] = []
    api.paths[f"/commits/{HEAD}/check-runs?per_page=100"]["check_runs"][0]["app"][
        "id"
    ] = 7
    with pytest.raises(Stop, match="check"):
        snapshot(api, 1, HEAD)


def test_current_api_refs():
    from mergeval.gates import merged_commit

    api = Fake()
    assert "merge_commit_sha" not in api.pr
    with pytest.raises(Stop, match="not visible"):
        merged_commit(api, 1)
    api.paths["/git/ref/pull/1/merge"]["object"]["sha"] = "invalid"
    with pytest.raises(Stop, match="SHA"):
        snapshot(api, 1, HEAD)
