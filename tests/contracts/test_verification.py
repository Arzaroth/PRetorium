import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "verification"


def load(name):
    return json.loads((CONTRACT / f"{name}.json").read_text())


def git(root, *args):
    identity = {f"GIT_{who}_{key}": "test" for who in ("AUTHOR", "COMMITTER") for key in ("NAME", "EMAIL")}
    env = os.environ | identity | {"GIT_CONFIG_GLOBAL": os.devnull}
    return subprocess.check_output(["git", "-C", root, *args], text=True, env=env).strip()


def commit(root, files):
    for name, content in files.items():
        path = root / name
        if content is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    git(root, "add", "-A")
    git(root, "commit", "--quiet", "-m", "change")
    return git(root, "rev-parse", "HEAD")


def history(root, contract, case):
    """Build the history of one selection case and return its base and head."""
    git(root, "init", "--quiet", "--initial-branch=target")
    selector = {".repo/evidence.py": (ROOT / "assets/baseline/.repo/evidence.py").read_text()}
    base = commit(root, contract["base"] | selector)
    if case.get("history") == "criss-cross":
        target = commit(root, {"target.txt": "target\n"})
        git(root, "checkout", "--quiet", "-b", "candidate", base)
        other = commit(root, {"candidate.txt": "candidate\n"})
        git(root, "merge", "--quiet", "--no-edit", target)
        git(root, "checkout", "--quiet", "target")
        git(root, "merge", "--quiet", "--no-edit", other)
        base = git(root, "rev-parse", "HEAD")
        git(root, "checkout", "--quiet", "candidate")
    return base, commit(root, case["change"])


def frozen_selection(contract, case):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        base, head = history(root, contract, case)
        result = subprocess.run(
            [sys.executable, "-B", ".repo/evidence.py", "scope"],
            cwd=root,
            env=os.environ | {"BASE": base, "HEAD": head},
            capture_output=True,
            text=True,
        )
    if result.returncode:
        return "refuse"
    return "run" if "run=yes" in result.stdout.splitlines() else "skip"


def apply(contract, change):
    record = deepcopy({key: contract[key] for key in ("requirement", "result", "observed")})
    for path, value in change.items():
        keys = path.split(".")
        # Input names contain dots, so everything after "inputs" is one key.
        if "inputs" in keys:
            cut = keys.index("inputs") + 1
            keys = [*keys[:cut], ".".join(keys[cut:])]
        target = record
        for key in keys[:-1]:
            target = target[key]
        if target[keys[-1]] == value:
            raise AssertionError(f"{path} does not change")
        target[keys[-1]] = value
    return record


class Selection(unittest.TestCase):
    def test_frozen_selector_and_its_gaps(self):
        contract = load("selection")
        for case in contract["cases"]:
            with self.subTest(case["id"]):
                self.assertEqual(frozen_selection(contract, case), case["frozen"])
                differs = case["frozen"] != case["expect"]["plan"]
                self.assertEqual(differs, "difference" in case)


class Results(unittest.TestCase):
    def test_base_record_satisfies_the_requirement(self):
        contract = load("results")
        requirement, result, observed = (contract[key] for key in ("requirement", "result", "observed"))
        for key in ("repository", "candidate", "check", "definition", "policy", "inputs"):
            self.assertEqual(result[key], requirement[key])
        self.assertIn(observed["collector"], requirement["collectors"])
        self.assertEqual(observed["artifact"], result["artifact"])
        self.assertEqual(result["work"]["executed"], requirement["expected_work"])
        self.assertLessEqual(observed["age_hours"], requirement["reuse"]["max_age_hours"])

    def test_each_case_is_a_distinct_change_with_one_verdict(self):
        contract = load("results")
        seen = []
        for case in contract["cases"]:
            with self.subTest(case["id"]):
                record = apply(contract, case["change"])
                self.assertNotIn(record, seen)
                seen.append(record)
                expect = case["expect"]
                self.assertIn("as" if expect["accepted"] else "reason", expect)
                self.assertEqual(len(expect), 2)
                if expect["accepted"]:
                    same = record["result"]["candidate"] == record["requirement"]["candidate"]
                    self.assertEqual(expect["as"], "fresh" if same else "reused")


class Qualification(unittest.TestCase):
    def test_labels_follow_the_reference_outcomes(self):
        contract = load("qualification")
        reference = contract["reference"]
        for case in contract["cases"]:
            with self.subTest(case["id"]):
                agrees = case["observed"] == reference["examples"]
                trusted = case["collector"] == reference["collector"]
                self.assertEqual(case["expect"]["qualified"], agrees and trusted)
                self.assertEqual("reason" in case["expect"], not case["expect"]["qualified"])


if __name__ == "__main__":
    unittest.main()
