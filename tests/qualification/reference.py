"""What PRetorium's own checkers have to show."""

import json
import os
import subprocess
import sys
from pathlib import Path

from collector import Example

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "contracts"))
from test_verification import apply

REPOSITORY = "Arzaroth/PRetorium"
TOOLS = ["bwrap", "blood", "clang", "ld.lld", "git", "kcov"]
PROTECTED = ["tests", "contracts", ".repo", "mise-tasks", "apps/gitruvius/tests", "apps/tarsci/tests"]
JUDGE = "tarsci"
PROGRAMS = {
    name: {
        "folder": f"apps/{name}",
        "fetch": [["blood", "pkg", "fetch"]],
        "build": ["blood", "build", "--frozen", "-o", "{target}"],
    }
    for name in ("gitruvius", "tarsci")
}
SUITES = [
    {
        "check": "gitruvius-tests",
        "tests": "apps/gitruvius/tests",
        "inputs": ["apps/gitruvius"],
        "env": {"GITRUVIUS": "{programs}/gitruvius", "GITRUVIUS_TRACE": "{folder}/trace"},
    },
    {
        "check": "tarsci-tests",
        "tests": "apps/tarsci/tests",
        "inputs": ["apps/tarsci"],
        "needs": ["Pillow==12.2.0"],
    },
]
SCANNER = """#!{python}
import json, pathlib, sys
name = pathlib.Path(sys.argv[0]).name
found = [dict(Commit="0" * 40, File="key", StartLine=1, RuleID="planted")] if pathlib.Path("key").exists() else []
if name == "betterleaks" and found:
    print(json.dumps(found))
    sys.exit(1)
print(json.dumps(dict(semgrep=dict(results=[]), trivy=dict(Results=[])).get(name, [])))
"""
MISSING = "#!/bin/sh\nexit 127\n"
SCANNERS = ("betterleaks", "semgrep", "actionlint", "zizmor", "trivy")
RECORD = """# DEC-0101 Sample

**Kind** Rule
**Status** active
**Who** Ada
**When** 2027-01-02
**What** Keep it.
**Why** It works.
**Where** `{where}`.
**Tests** `app.py`.
**Evidence** Seen.
**Revisit** Later.
"""


def contract(trusted, name):
    return json.loads((trusted / f"contracts/verification/{name}.json").read_text())


def results(trusted, folder):
    cases = contract(trusted, "results")
    roles = {"fresh-run": "valid-change", "failed": "known-defect"}
    found = {}
    for case in cases["cases"]:
        fine = case["expect"]["accepted"]
        found[roles.get(case["id"], case["id"])] = Example(
            ["accept"], "pass" if fine else "fail", 0 if fine else 1, case["expect"], json.dumps(apply(cases, case["change"]))
        )
    return found


def verdicts(trusted, folder):
    cases = contract(trusted, "qualification")
    roles = {"correct-checker": "valid-change", "always-green": "known-defect"}
    found = {}
    empty = {"id": "no-work", "collector": "reference-collector", "observed": {}, "expect": {"qualified": False, "reason": "missing-example"}}
    for case in [*cases["cases"], empty]:
        fine = case["expect"]["qualified"]
        trial = {key: case[key] for key in ("collector", "observed")}
        text = json.dumps({"reference": cases["reference"], "trial": trial})
        found[roles.get(case["id"], case["id"])] = Example(["qualify"], "pass" if fine else "fail", 0 if fine else 1, case["expect"], text)
    return found


def repository(root, files):
    identity = {f"GIT_{who}_{key}": "test@example.invalid" for who in ("AUTHOR", "COMMITTER") for key in ("NAME", "EMAIL")}
    settings = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    root.mkdir()
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(content)
    for args in (["init", "--quiet"], ["add", "-A"], ["commit", "--quiet", "--allow-empty", "-m", "change"]):
        subprocess.run(["git", *args], cwd=root, check=True, env=identity | settings)
    return root


def scans(trusted, folder):
    tools, absent = folder / "tools", folder / "absent"
    for place, text in ((tools, SCANNER.format(python=sys.executable)), (absent, MISSING)):
        place.mkdir()
        for name in SCANNERS:
            (place / name).write_text(text)
            (place / name).chmod(0o755)
    clean, other = (repository(folder / name, {"app.py": "1\n"}) for name in ("clean", "other"))
    planted = repository(folder / "planted", {"key": "1\n"})
    return {
        "valid-change": Example(["scan"], "pass", 0, path=[tools], cwd=clean),
        "known-defect": Example(["scan"], "fail", 1, path=[tools], cwd=planted),
        "no-work": Example(["scan"], "fail", 2, path=[absent], cwd=other),
    }


def registers(trusted, folder):
    page = "brain/decisions/DEC-0101-sample.md"
    files = {"app.py": "1\n", "brain/decisions/README.md": "Guide\n"}
    return {
        "valid-change": Example(["decisions", "check"], "pass", 0, cwd=repository(folder / "valid", files | {page: RECORD.format(where="app.py")})),
        "known-defect": Example(["decisions", "check"], "fail", 1, cwd=repository(folder / "broken", files | {page: RECORD.format(where="gone.py")})),
        "no-work": Example(["decisions", "check"], "fail", 1, cwd=repository(folder / "empty", {"app.py": "1\n"})),
    }


CHECKERS = [
    {"check": "gitruvius decisions check", "program": "gitruvius", "examples": registers},
    {"check": "tarsci accept", "program": "tarsci", "examples": results},
    {"check": "tarsci qualify", "program": "tarsci", "examples": verdicts},
    {"check": "tarsci scan", "program": "tarsci", "examples": scans},
]
