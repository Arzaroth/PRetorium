import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "review"
VERDICTS = {
    "clear": ("full", "clear"),
    "findings": ("full", "findings"),
    "delta-clear": ("delta", "clear"),
    "delta-findings": ("delta", "findings"),
}


def load(name):
    return json.loads((CONTRACT / f"{name}.json").read_text())


def resolve(value, names):
    if isinstance(value, dict):
        return {key: resolve(item, names) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve(item, names) for item in value]
    if isinstance(value, str):
        for name in sorted(names, key=len, reverse=True):
            value = value.replace(name, names[name])
    return value


def evidence(reviewer):
    contract = load("evidence")
    names = dict(contract["values"])
    names |= {f"{key}12": names[key][:12] for key in ("$HEAD", "$PREVIOUS")}
    names["$REVIEWER"] = reviewer
    publisher, head = names["$PUBLISHER"], names["$HEAD"]
    for case in resolve(contract["cases"], names):
        case["statuses"] = [
            {"creator": publisher, "commit": head} | status
            for status in case["statuses"]
        ]
        case["comments"] = [
            {
                "author": comment.get("author", publisher),
                "body": "\n\n".join(comment["body"]),
            }
            for comment in case["comments"]
        ]
        yield case


def attempts():
    contract = load("attempts")
    commits = contract["commits"]
    for case in contract["cases"]:
        expect = dict(case["expect"])
        if "start" in expect:
            expect["start"] = commits[expect["start"]]
        yield case | {
            "base": contract["base"],
            "request": commits[case["request"]],
            "before": [e | {"commit": commits[e["commit"]]} for e in case["before"]],
            "expect": expect,
        }


def disagreements(observed):
    found = set()
    for reviewer, cases in observed["evidence"].items():
        for case in evidence(reviewer):
            expect, seen = case["expect"], cases[case["id"]]
            if (seen["mergeval"] == "accepted") != expect["eligible"]:
                found.add(("mergeval", case["id"], reviewer))
            label = (expect["scope"], expect["outcome"]) if expect["recognized"] else None
            if VERDICTS.get(seen["skills"]) != label:
                found.add(("skills", case["id"], reviewer))
    for case in attempts():
        expect = {k: v for k, v in case["expect"].items() if k != "attempts_left"}
        if observed["attempts"][case["id"]] != expect:
            found.add(("socrates", case["id"], ""))
    return found
