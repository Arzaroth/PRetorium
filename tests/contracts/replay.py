#!/usr/bin/env python3
"""Run the review and operator fixtures through the pinned upstream programs."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import operations
from review import CONTRACT, attempts, evidence, load

GH = """#!/usr/bin/env python3
import json, sys
from pathlib import Path
here = Path(__file__).parent
replies = json.loads((here / "replies.json").read_text())
queue = replies[sys.argv[2]]
print(json.dumps(queue.pop(0) if len(queue) > 1 else queue[0]))
(here / "replies.json").write_text(json.dumps(replies))
"""


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def run(*args, **kw):
    return subprocess.run(args, check=True, text=True, **kw)


def fetch(source, commit, target):
    run("git", "init", "--quiet", target)
    run("git", "-C", target, "fetch", "--quiet", "--depth=1", source, commit)
    run("git", "-C", target, "checkout", "--quiet", "FETCH_HEAD")
    found = run("git", "-C", target, "rev-parse", "HEAD", stdout=subprocess.PIPE)
    check(found.stdout.strip() == commit, f"{source} did not return {commit}")


def rest_statuses(case, commit):
    return [
        {
            "context": s["context"],
            "state": s["state"],
            "description": s["description"],
            "creator": {"login": s["creator"]},
        }
        for s in case["statuses"]
        if s["commit"] == commit
    ]


def rest_comments(case):
    return [{"user": {"login": c["author"]}, "body": c["body"]} for c in case["comments"]]


def skills(source, work, subject, publisher, case):
    repo, number, head = (subject[k] for k in ("repository", "pull_request", "head"))
    final = case.get("head_after_read", head)
    root = f"repos/{repo}"
    replies = {
        f"{root}/pulls/{number}": [{"head": {"sha": h}} for h in (head, final)],
        f"{root}/commits/{head}/statuses?per_page=100": [rest_statuses(case, head)],
        f"{root}/issues/{number}/comments": [[rest_comments(case)]],
    }
    (work / "replies.json").write_text(json.dumps(replies))
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            source / "skills/babysit-pr/scripts/ocr.py",
            repo,
            str(number),
            "--publisher",
            publisher,
        ],
        env={"PATH": f"{work}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
    )
    check(result.stdout and not result.stderr, result.stderr or "No reader output")
    found, verdict = result.stdout.split()
    check(found == head, f"The reader answered for {found}")
    exits = {"incomplete": 2, "skipped": 3, "findings": 1, "delta-findings": 1}
    check(result.returncode == exits.get(verdict, 0), f"Wrong exit for {verdict}")
    return verdict


def mergeval(subject, publisher, case):
    from mergeval.engine import Retry, Stop
    from mergeval.gates import snapshot
    from tests import fake
    from tests.test_policy import policy

    repo, number, head = (subject[k] for k in ("repository", "pull_request", "head"))
    known = (head, subject["base"], number) == (fake.HEAD, fake.BASE, 1)
    check(known, "The subject differs from the frozen test double")
    contexts = ("OCR / review", "OCR / baseline")
    api = fake.Fake(
        policy(
            repo=repo,
            allowed_owners=[repo.split("/")[0]],
            ocr="hosted",
            statuses=dict.fromkeys(contexts, publisher),
        )
    )
    api.review["headRefOid"] = case.get("head_after_read", head)
    api.paths[f"/commits/{head}/statuses?per_page=100"] = [
        {"context": contexts[1], "state": "success", "creator": {"login": publisher}},
        *rest_statuses(case, head),
    ]
    api.paths[f"/issues/{number}/comments?per_page=100"] = rest_comments(case)
    try:
        snapshot(api, number, head)
    except (Retry, Stop) as error:
        return str(error)
    return "accepted"


def producer(probe, contract, cases):
    subject = contract["subject"]
    owner, name = subject["repository"].split("/")
    request = {
        "pull": {
            "number": subject["pull_request"],
            "head": {"sha": subject["head"]},
            "base": {"sha": subject["base"], "repo": {"id": subject["repository_id"]}},
        },
        "reports": [
            case["report"] | {"link": contract["values"]["$LINK"]} for case in cases
        ],
        "attempts": list(attempts()),
    }
    result = run(
        probe,
        input=json.dumps(request, ensure_ascii=False, separators=(",", ":")),
        stdout=subprocess.PIPE,
        env={"SOCRATES_OWNER": owner, "SOCRATES_REPOSITORIES": name},
    )
    return json.loads(result.stdout)


def replay(sources, work):
    for name, source in sources.items():
        fetch(source["url"], source["commit"], work / name)
    env = os.environ | {
        "BLOOD_CC": str(work / "mergeval/.repo/cc"),
        "BLOOD_CPU": "generic",
    }
    run(work / "mergeval/.repo/build-engine", env=env, stdout=sys.stderr)
    shutil.copy(Path(__file__).with_name("probe.blood"), work / "socrates/testkit")
    command = "blood build socrates.probe.main --dev --frozen -o".split()
    run(*command, work / "probe", cwd=work / "socrates", env=env, stdout=sys.stderr)

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(work / "mergeval"))
    sys.modules.setdefault("pytest", types.ModuleType("pytest"))
    (work / "bin").mkdir()
    (work / "bin/gh").write_text(GH)
    (work / "bin/gh").chmod(0o700)

    contract = load("evidence")
    subject, publisher = contract["subject"], contract["values"]["$PUBLISHER"]
    current = [c for c in evidence("sOCRates") if "report" in c and "producer" not in c]
    made = producer(work / "probe", contract, current)
    for case, report in zip(current, made["reports"], strict=True):
        same = (report["body"], report["description"]) == (
            case["comments"][0]["body"],
            case["statuses"][0]["description"],
        )
        check(same, f"The frozen producer writes a different report for {case['id']}")
    print(f"{len(current)} reports match the frozen producer.", file=sys.stderr)
    return {
        "evidence": {
            reviewer: {
                case["id"]: {
                    "mergeval": mergeval(subject, publisher, case),
                    "skills": skills(
                        work / "skills", work / "bin", subject, publisher, case
                    ),
                }
                for case in evidence(reviewer)
            }
            for reviewer in contract["reviewer_names"]
        },
        "attempts": {
            case["id"]: result
            for case, result in zip(attempts(), made["attempts"], strict=True)
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="record the results")
    for name in ("skills", "mergeval", "socrates"):
        parser.add_argument(f"--{name}", help="fetch the pin from this clone")
    args = parser.parse_args()
    sources = load("sources")
    for name, source in sources.items():
        if clone := getattr(args, name):
            source["url"] = str(Path(clone).resolve())
    with tempfile.TemporaryDirectory() as work:
        observed = {CONTRACT: replay(sources, Path(work))}
        helpers = Path(work) / "skills"
        observed[operations.CONTRACT] = operations.replay(helpers, Path(work) / "cases")
    for contract, result in observed.items():
        path = contract / "observed.json"
        if args.write:
            path.write_text(json.dumps(result, indent=2) + "\n")
        elif result != json.loads(path.read_text()):
            raise SystemExit(f"The frozen programs no longer match {path}.")
    print("Replayed the frozen programs.", file=sys.stderr)


if __name__ == "__main__":
    main()
