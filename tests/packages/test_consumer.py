import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_packages import package

SCENARIO = """
PATHS, NODE, WORKLOAD, SCENE = ("app",), False, "read a file", None
def prepare(root):
    return ["cat", "app"]
"""
SCANNERS = {"betterleaks": "[]", "semgrep": '{"results": []}', "actionlint": "[]", "zizmor": "[]", "trivy": "{}"}


class Consumer(unittest.TestCase):
    """A new project with both packages installed and no network."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.tools, self.repo = self.root / "bin", self.root / "consumer"
        for path in (self.tools, self.repo / ".repo"):
            path.mkdir(parents=True)
        made = {name: package.package(name, self.root / "packages") for name in ("gitruvius", "tarsci")}
        for name, built in made.items():
            shutil.copy(built["artifact"], self.tools / name)
        pins = {name: {"version": built["version"], "digest": f"sha256:{built['sha256']}"} for name, built in made.items()}
        for name, answer in SCANNERS.items():
            (self.tools / name).write_text(f"#!/bin/sh\necho '{answer}'\n")
            (self.tools / name).chmod(0o755)
        self.git("init", "-q")
        (self.repo / ".repo/baseline.json").write_text(json.dumps({"version": 3, "tools": pins, "files": {}}))
        (self.repo / ".repo/scenario.py").write_text(SCENARIO)
        self.commits = [self.commit(text) for text in ("one", "two")]

    def git(self, *args):
        identity = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false")
        return subprocess.check_output(["git", *identity, *args], cwd=self.repo, text=True).strip()

    def commit(self, text):
        (self.repo / "app").write_text(text)
        self.git("add", "-A")
        self.git("commit", "-qm", text)
        return self.git("rev-parse", "HEAD")

    def gitruvius(self, *args):
        sandbox = ["bwrap", "--unshare-net", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--bind", self.root, self.root]
        env = {"PATH": f"{self.tools}:{Path(sys.executable).parent}:{os.environ['PATH']}", "HOME": str(self.root)}
        return subprocess.run([*sandbox, "--chdir", self.repo, "gitruvius", *args], env=env, capture_output=True, text=True)

    def test_the_pinned_programs_work_together_offline(self):
        base, head = self.commits
        result = self.gitruvius("security", "scan", "--base", base)
        self.assertEqual((result.returncode, result.stdout), (0, "0 existing workflow or dependency findings\n"), result.stderr)
        span = ("--base", base, "--head", head)
        result = self.gitruvius("evidence", "scope", *span)
        self.assertEqual((result.returncode, result.stdout), (0, "run=yes\n"), result.stderr)
        result = self.gitruvius("evidence", "compare", *span)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((self.repo / "comparison.json").read_text())
        self.assertEqual((report["base"], report["head"], report["samples"], len(report["metrics"])), (base, head, 11, 2))
        (self.repo / "comparison.json").unlink()
        with (self.tools / "tarsci").open("ab") as program:
            program.write(b"changed")
        result = self.gitruvius("security", "scan")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("is not the reviewed build", result.stderr)
        (self.tools / "tarsci").unlink()
        self.assertIn("is not installed", self.gitruvius("security", "scan").stderr)


if __name__ == "__main__":
    unittest.main()
