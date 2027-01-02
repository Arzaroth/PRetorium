import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "operations"
FORGE = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
here = Path(os.environ["FORGE_STATE"])
args = sys.argv[1:]
if "graphql" in args:
    method = "MUTATION" if any("query=mutation" in a for a in args) else "QUERY"
    values = [a for a in args if "=" in a and not a.startswith("query=")]
    target = " ".join(["graphql", *sorted(values)])
else:
    method = args[args.index("--method") + 1] if "--method" in args else "GET"
    target = next(a for a in args[1:] if "/" in a)
with (here / "calls").open("a") as calls:
    print(method, target, file=calls)
replies = json.loads((here / "replies").read_text())
if not replies:
    sys.exit("unexpected request")
reply = replies.pop(0)
(here / "replies").write_text(json.dumps(replies))
if "fail" in reply:
    sys.exit(reply["fail"])
print(json.dumps(reply["ok"]))
"""


def load(name):
    return json.loads((CONTRACT / f"{name}.json").read_text())


def surface(skills):
    found = {}
    for path in sorted(skills.rglob("*.py")):
        if path.name.startswith("test_"):
            continue
        result = subprocess.run(
            [sys.executable, "-B", Path(__file__).with_name("surface.py"), path],
            cwd=skills,
            capture_output=True,
            text=True,
        )
        lines = result.stdout.splitlines()
        parsed = lines and lines[-1].startswith("{")
        found[path.relative_to(skills).as_posix()] = json.loads(lines[-1]) if parsed else None
    return found


def files(root):
    return {
        path.relative_to(root).as_posix(): (path.read_bytes(), path.stat().st_mode)
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }


def observe(skills, work, case):
    root, home, state, tools = (work / name for name in ("repo", "home", "state", "bin"))
    for path in (root, home, state, tools):
        path.mkdir(parents=True)
    for name in ("gh", "glab"):
        (tools / name).write_text(FORGE)
        (tools / name).chmod(0o700)
    env = {
        "PATH": f"{tools}:{os.environ['PATH']}",
        "HOME": str(home),
        "FORGE_STATE": str(state),
        "GIT_CONFIG_GLOBAL": os.devnull,
    }
    git = ["git", "-C", root]
    remote = "https://github.com/example-owner/example.git"
    subprocess.run([*git, "init", "--quiet"], check=True, env=env)
    subprocess.run([*git, "remote", "add", "origin", remote], check=True, env=env)
    seen = []
    for step in case["steps"]:
        for name, content in step.get("edit", {}).items():
            (root / name).write_text(content)
        subprocess.run([*git, "add", "-A"], check=True, env=env)
        (state / "replies").write_text(json.dumps(step.get("replies", [])))
        (state / "calls").write_text("")
        before = files(root)
        script = (root if step["helper"].startswith(".repo/") else skills) / step["helper"]
        if not script.is_file():
            raise SystemExit(f"{case['id']}: {step['helper']} is missing")
        result = subprocess.run(
            [sys.executable, "-B", script, *step["args"]],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        if "Traceback" in result.stderr or "unexpected request" in result.stderr:
            raise SystemExit(f"{case['id']}: {result.stderr}")
        calls = (state / "calls").read_text().splitlines()
        if len(calls) != len(step.get("replies", [])):
            raise SystemExit(f"{case['id']}: the calls do not match the replies: {calls}")
        writes = [i for i, call in enumerate(calls) if call.split()[0] not in ("GET", "QUERY")]
        row = {"exit": result.returncode, "calls": calls, "writes": [calls[i] for i in writes]}
        if writes:
            row["reads_back"] = writes[-1] < len(calls) - 1
        row["changes"] = files(root) != before
        seen.append(row)
    return seen


def replay(skills, work):
    helpers = skills / "skills"
    return {
        "surface": surface(helpers),
        "cases": {
            case["id"]: observe(helpers, work / case["id"], case)
            for case in load("cases")["cases"]
        },
    }
