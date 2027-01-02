import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/contracts"), str(Path(__file__).resolve().parent)]
from test_compare import Compare, unreached
from test_scan import Scan
from test_verification import apply, commit, git, history, load


class TarsCI(Compare, Scan, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.program = Path(cls.work.name) / "tarsci"
        # kcov can write its breakpoints into a child process that is loaded at the same address.
        linker = Path(cls.work.name) / "cc"
        linker.write_text(f'#!/bin/sh\nexec {shlex.quote(os.environ.get("BLOOD_CC", "clang"))} -no-pie "$@"\n')
        linker.chmod(0o755)
        build = ["blood", "build", "tarsci.main", "--dev", "--symbols", "-o", cls.program]
        subprocess.run(build, cwd=ROOT, check=True, capture_output=True, env={**os.environ, "BLOOD_CC": str(linker)})

    @classmethod
    def tearDownClass(cls):
        work = Path(cls.work.name)
        subprocess.run(["kcov", "--merge", work / "merged", *work.glob("trace*")], check=True, stdout=subprocess.DEVNULL)
        (path,) = work.glob("merged/*/coverage.json")
        report = json.loads(path.read_text())
        lines = {Path(row["file"]).name: float(row["percent_covered"]) for row in report["files"]}
        print("TarsCI line coverage", report["percent_covered"], lines)
        if float(report["percent_covered"]) < 98:
            raise AssertionError("TarsCI needs 98% line coverage")
        if missed := unreached(work):
            raise AssertionError(f"The scenario host has untested lines: {missed}")

    def run_program(self, *args, text="", cwd=ROOT, **options):
        trace = tempfile.mkdtemp(prefix="trace", dir=self.work.name)
        command = [shutil.which("kcov"), f"--include-path={ROOT / 'apps/tarsci/src'}", trace, self.program, *args]
        return subprocess.run(command, input=text, cwd=cwd, capture_output=True, text=True, **options)

    def answer(self, *args, good, **options):
        result = self.run_program(*args, **options)
        self.assertEqual(result.returncode, 0 if good else 1, result.stderr)
        return json.loads(result.stdout)

    def unusable(self, *args, message, **options):
        result = self.run_program(*args, **options)
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertIn(message, result.stderr)

    def repository(self, temp, contract, case):
        root = Path(temp) / "repository"
        root.mkdir()
        base, head = history(root, contract, case)
        policy = Path(temp) / "policy.json"
        policy.write_text(json.dumps(contract["policy"]))
        return root, policy, base, head

    def test_every_change_gets_the_expected_plan(self):
        contract = load("selection")
        for case in contract["cases"]:
            with self.subTest(case["id"]), tempfile.TemporaryDirectory() as temp:
                root, policy, base, head = self.repository(temp, contract, case)
                expect = case["expect"]
                plan = self.answer("plan", policy, base, head, cwd=root, good=expect["plan"] != "refuse")
                paths = plan.pop("paths")
                self.assertEqual(plan, expect)
                self.assertEqual(bool(paths), expect["plan"] != "refuse")
                self.assertLessEqual(set(paths), set(case["change"]))

    def test_an_unreadable_history_is_refused(self):
        contract = load("selection")
        case = contract["cases"][0]
        with tempfile.TemporaryDirectory() as temp:
            root, policy, base, head = self.repository(temp, contract, case)
            git(root, "checkout", "--quiet", "--orphan", "other")
            other = commit(root, {"app/queue.py": "LIMIT = 3\n"})
            plan = self.answer("plan", policy, base, other, cwd=root, good=False)
            self.assertEqual(plan["reason"], "unrelated-history")
            shallow = Path(temp) / "shallow"
            git(root, "clone", "--quiet", "--depth=1", "--branch=target", root.as_uri(), shallow)
            tip = git(shallow, "rev-parse", "HEAD")
            plan = self.answer("plan", policy, tip, tip, cwd=shallow, good=False)
            self.assertEqual(plan["reason"], "shallow-history")
            self.unusable("plan", policy, base, "1" * 40, cwd=root, message="git rev-parse failed")
            git(root, "branch", "a" * 64, head)
            self.unusable("plan", policy, base, "a" * 64, cwd=root, message="Unknown commit")
            self.unusable("plan", policy, base, "--all", cwd=root, message="full commit IDs")
            self.unusable("plan", policy, base, "g" * 40, cwd=root, message="full commit IDs")
            self.unusable("plan", policy, base, head, cwd=temp, message="git rev-parse failed")

    def test_a_policy_that_covers_everything_is_unusable(self):
        policy = load("selection")["policy"]
        weak = [{"unaffected": [""]}, {"unaffected": ["/"]}, {"definition": []}, {"inputs": []}, {"check": ""}]
        weak += [{"inputs": [rule]} for rule in ("./app/", "/app/", "app//", "app/../app/", "app/./", "..")]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "policy.json"
            for change in weak:
                with self.subTest(change):
                    path.write_text(json.dumps(policy | change))
                    self.unusable("plan", path, "a" * 40, "b" * 40, message="policy is incomplete")
            path.write_text("{}")
            self.unusable("plan", path, "a" * 40, "b" * 40, message="policy is not valid")
            self.unusable("plan", path.with_name("none"), "a" * 40, "b" * 40, message="Cannot read the policy")

    def judge(self, record, good):
        return self.answer("accept", text=json.dumps(record), good=good)

    def test_every_result_gets_its_verdict(self):
        contract = load("results")
        for case in contract["cases"]:
            with self.subTest(case["id"]):
                expect = case["expect"]
                self.assertEqual(self.judge(apply(contract, case["change"]), expect["accepted"]), expect)

    def test_damaged_results_are_refused(self):
        contract = load("results")
        cases = [
            ({"result.inputs.extra": "sha256:extra"}, "unknown-input"),
            ({"result.work.executed": 13}, "contradictory"),
            ({"result.work.skipped": 13}, "contradictory"),
            ({"result.work": None}, "malformed-result"),
            ({"result.version": "1"}, "malformed-result"),
            ({"result": []}, "malformed-result"),
            ({"result.artifact": None}, "malformed-result"),
            ({"result.artifact": "", "observed.artifact": ""}, "missing-artifact"),
            ({"result.candidate": ""}, "malformed-result"),
            ({"result.run": ""}, "malformed-result"),
        ]
        for change, reason in cases:
            with self.subTest(change):
                record = deepcopy({key: contract[key] for key in ("requirement", "result", "observed")})
                for path, value in change.items():
                    *keys, last = path.split(".")
                    target = record
                    for key in keys:
                        target = target[key]
                    target[last] = value
                self.assertEqual(self.judge(record, False), {"accepted": False, "reason": reason})

    def test_an_incomplete_requirement_accepts_nothing(self):
        contract = load("results")
        weak = [
            {"definition": ""},
            {"inputs": {}},
            {"inputs": {"app/queue.py": ""}},
            {"inputs": {"": "sha256:queue-1"}},
            {"expected_work": 0},
            {"collectors": []},
            {"collectors": [""]},
        ]
        for change in weak:
            with self.subTest(change):
                record = {key: contract[key] for key in ("requirement", "result", "observed")}
                record["requirement"] = record["requirement"] | change
                self.unusable("accept", text=json.dumps(record), message="requirement is incomplete")
        self.unusable("accept", text="{}", message="requirement or the observation is not valid")

    def test_only_a_checker_that_matches_the_reference_qualifies(self):
        contract = load("qualification")
        reference = contract["reference"]
        for case in contract["cases"]:
            with self.subTest(case["id"]):
                trial = {key: case[key] for key in ("collector", "observed")}
                text = json.dumps({"reference": reference, "trial": trial})
                expect = case["expect"]
                self.assertEqual(self.answer("qualify", text=text, good=expect["qualified"]), expect)
        trial = {"collector": reference["collector"], "observed": reference["examples"] | {"known-defect": "error"}}
        found = self.answer("qualify", text=json.dumps({"reference": reference, "trial": trial}), good=False)
        self.assertEqual(found["reason"], "unclear-outcome")
        whole = reference["examples"]
        weak = [{key: value for key, value in whole.items() if key != name} for name in whole]
        for examples in [*weak, whole | {"no-work": "pass"}, whole | {"extra": "maybe"}]:
            text = json.dumps({"reference": reference | {"examples": examples}, "trial": trial})
            self.unusable("qualify", text=text, message="a known defect and an empty run")
        self.unusable("qualify", text="[]", message="input is not valid")

    def test_other_commands_explain_the_usage(self):
        for args in ([], ["plan"], ["accept", "now"]):
            self.unusable(*args, message="Usage: tarsci plan")


if __name__ == "__main__":
    unittest.main()
