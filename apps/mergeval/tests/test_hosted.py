import importlib.util
from pathlib import Path

import pytest

from mergeval.gates import snapshot
from mergeval.policy import Stop

from .fake import HEAD, Fake
from .test_policy import policy

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "contract", ROOT / "tests/contracts/review.py"
)
assert SPEC and SPEC.loader
contract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(contract)
VALUES = contract.load("evidence")["values"]
PUBLISHER = VALUES["$PUBLISHER"]
NAMES = contract.load("evidence")["reviewer_names"]
CASES = [
    pytest.param(case, id=f"{case['id']}-{name}")
    for name in NAMES
    for case in contract.evidence(name)
]


def rest(creator, state, description, context="OCR / review"):
    return dict(
        creator=dict(login=creator),
        state=state,
        description=description,
        context=context,
    )


def gate(case):
    repo = contract.load("evidence")["subject"]["repository"]
    contexts = ("OCR / review", "OCR / baseline")
    api = Fake(
        policy(
            repo=repo,
            allowed_owners=[repo.split("/")[0]],
            ocr="hosted",
            statuses=dict.fromkeys(contexts, PUBLISHER),
        )
    )
    api.review["headRefOid"] = case.get("head_after_read", HEAD)
    for run in case["executions"]:
        if run["commit"] != HEAD:
            done = run["outcome"] == "published"
            text = "No findings reported · 3 reviewed · 1 excluded · 0 findings"
            row = (
                rest(PUBLISHER, "success", text)
                if done
                else rest(PUBLISHER, "error", "Failed")
            )
            api.paths[f"/commits/{run['commit']}/statuses?per_page=100"] = [row]
    api.paths["/pulls/1/commits?per_page=100"] = [
        dict(sha=sha) for sha in ("9" * 40, VALUES["$PREVIOUS"], HEAD)
    ]
    api.paths[f"/commits/{HEAD}/statuses?per_page=100"] = [
        rest(PUBLISHER, "success", None, contexts[1]),
        *(
            rest(row["creator"], row["state"], row["description"])
            for row in case["statuses"]
            if row["commit"] == HEAD
        ),
    ]
    target = case.get("target", dict(merge_base=VALUES["$BASE"]))
    fork = target["merge_base"]
    branch = f"/compare/{api.policy.branch}...{HEAD}?per_page=1"
    api.paths[branch] = dict(merge_base_commit=dict(sha=fork))
    if "relation" in target:
        span = f"/compare/{VALUES['$BASE']}...{fork}?per_page=1"
        api.paths[span] = dict(status=target["relation"])
    api.paths["/issues/1/comments?per_page=100"] = [
        dict(user=dict(login=row["author"]), body=row["body"])
        for row in case["comments"]
    ]
    return api


@pytest.mark.parametrize("case", CASES)
def test_the_gate_follows_the_review_contract(case):
    api = gate(case)
    if case["expect"]["eligible"]:
        assert snapshot(api, 1, HEAD)["feedback"]
        return
    with pytest.raises(Stop) as stopped:
        snapshot(api, 1, HEAD)
    current = [row for row in case["statuses"] if row["commit"] == HEAD]
    if "head_after_read" in case:
        expected = "PR moved during review"
    elif (
        current
        and current[0]["creator"] == PUBLISHER
        and current[0]["state"] == "success"
    ):
        expected = f"Hosted review rejected: {case['expect']['reason']}"
    else:
        expected = "Missing or unsuccessful status: OCR / review"
    assert str(stopped.value) == expected


def test_a_delta_from_a_commit_outside_the_pull_request_is_rejected():
    case = next(c for c in contract.evidence(NAMES[0]) if c["id"] == "delta-review")
    api = gate(case)
    api.paths["/pulls/1/commits?per_page=100"] = [dict(sha=HEAD)]
    with pytest.raises(Stop, match="uncovered-range"):
        snapshot(api, 1, HEAD)
