import pytest

from mergeval.policy import Policy, Stop, sha


def policy(**kw):
    return Policy(
        **(
            dict(
                repo="Arzaroth/Example",
                allowed_owners=["Arzaroth"],
                branch="master",
                repository_id=1,
                installation=2,
                workflow_blob="f" * 40,
                operators=["alice"],
                checks={"test": 123},
                statuses={},
                approvals=0,
                ocr="local",
                coderabbit=False,
            )
            | kw
        )
    )


def test_rollout():
    p = policy()
    assert p.lane == "Arzaroth/Example@master"
    assert not p.live
    assert policy(live=True, verified_run=1).fingerprint == p.fingerprint
    assert policy(branch="next").fingerprint != p.fingerprint
    for changes in (
        dict(repo="Somewhere/Else"),
        dict(repo="../Example", allowed_owners=[".."]),
        dict(repo="/Example", allowed_owners=[""]),
        dict(repo="Arzaroth/demo/other"),
        dict(repo="Arzaroth/.."),
        dict(ocr="hosted"),
        dict(live=True),
        dict(live="false"),
        dict(checks={}),
        dict(operators="alice"),
    ):
        with pytest.raises(Stop):
            policy(**changes)
    with pytest.raises(Stop):
        sha("short")
