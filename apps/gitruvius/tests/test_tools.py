import json
import re
from hashlib import sha256

from test_gitruvius import ROOT, Parity

FAKE = """#!/bin/sh
echo "$@" >> {calls}
echo "from the project" >&2
cat {answer}
exit {code}
"""
CLEAN = {"version": 1, "scan": "clean", "existing": 2, "findings": [], "warnings": [], "problems": []}
LEAK = {"tool": "betterleaks", "path": "a\n##[x", "line": 3, "column": 0, "rule": "key", "detail": "commit abc"}
MEASURED = {"version": 1, "base": "b" * 40, "head": "a" * 40, "measured_base": "c" * 40, "workload": "sample", "samples": 11, "metrics": [[1.5, 2, 3], [2, 3.25, 4]]}


class Installed(Parity):
    """A project that pins a stand-in for TarsCI."""

    def setUp(self):
        super().setUp()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.env["PATH"] = f"{self.bin}:{self.env['PATH']}"
        for name in ("BASE", "HEAD", "GITHUB_STEP_SUMMARY"):
            self.env.pop(name, None)
        self.calls = self.root / "calls"
        self.install(CLEAN)

    def install(self, answer, code=0, pin=True, version="0.1.0"):
        path = self.root / "answer"
        path.write_text(answer if isinstance(answer, str) else json.dumps(answer))
        program = self.bin / "tarsci"
        program.write_text(FAKE.format(calls=self.calls, answer=path, code=code))
        program.chmod(0o755)
        self.calls.write_text("")
        if pin:
            self.pin({"tarsci": {"version": version, "digest": "sha256:" + sha256(program.read_bytes()).hexdigest()}})

    def pin(self, tools, version=3):
        self.write(".repo/baseline.json", json.dumps({"version": version, "tools": tools, "files": {}, "executable": []}))


class Tools(Installed):
    def refuse(self, says, *args, ran=False):
        result = self.ours(*(args or ("security", "scan")))
        self.assertEqual((result.returncode, result.stdout), (1, ""), result.stderr)
        self.assertIn(says, result.stderr)
        self.assertEqual(bool(self.calls.read_text()), ran)

    def test_only_the_reviewed_build_runs(self):
        self.assertEqual(self.ours("security", "scan").stdout, "2 existing workflow or dependency findings\n")
        program = self.bin / "tarsci"
        reviewed = program.read_bytes()
        self.calls.write_text("")
        program.write_bytes(reviewed + b"# changed\n")
        self.refuse("The installed tarsci is not the reviewed build of tarsci 0.1.0")
        second = self.root / "second"
        second.mkdir()
        (second / "tarsci").write_bytes(reviewed)
        self.env["PATH"] += f":{second}"
        self.refuse("is not the reviewed build")
        (second / "tarsci").chmod(0o755)
        self.assertEqual(self.ours("security", "scan").returncode, 0)
        self.calls.write_text("")
        self.env["PATH"] = self.env["PATH"].removesuffix(f":{second}")
        program.unlink()
        (self.repo / "tarsci").write_bytes(reviewed)
        (self.repo / "tarsci").chmod(0o755)
        self.env["PATH"] = f".::{self.env['PATH']}"
        self.refuse("tarsci 0.1.0 is not installed")

    def test_the_pin_is_required(self):
        self.pin({})
        self.refuse("pins no tarsci")
        self.pin({"tarsci": {"version": "0.1.0"}})
        self.refuse("Unreadable baseline manifest")
        self.pin({}, version=4)
        self.refuse("newer baseline. Update Gitruvius first")
        manifest = self.repo / ".repo/baseline.json"
        manifest.rename(self.root / "manifest")
        self.refuse("No reviewed tarsci")
        manifest.symlink_to(self.root / "manifest")
        self.refuse("No reviewed tarsci")

    def test_an_unreadable_answer_is_never_used(self):
        cases = [
            ("", 2, "tarsci 0.9.0 gave no answer"), ("[", 0, "cannot read the answer of tarsci 0.9.0"), ("{}", 0, "cannot read the answer"), ({"version": 1, "scan": "clean"}, 0, "cannot read the answer"),
            (CLEAN | {"version": 2}, 0, "tarsci 0.9.0 answers in version 2. Gitruvius 0.1.0 reads version 1"), (CLEAN, 1, "contradicts itself"), (CLEAN | {"findings": [LEAK]}, 0, "contradicts itself"),
            (CLEAN | {"scan": "findings"}, 0, "contradicts itself"),
        ]
        for answer, code, says in cases:
            with self.subTest(answer=answer, code=code):
                self.install(answer, code, version="0.9.0")
                self.refuse(says, ran=True)
        for action in ("scope", "compare"):
            self.install(CLEAN)
            self.refuse("cannot read the answer", "evidence", action, "--base", "a", "--head", "b", ran=True)
        for change in ({"metrics": [[1, 2, 3]]}, {"head": "a"}):
            self.install(MEASURED | change)
            self.refuse("contradicts itself", "evidence", "compare", "--base", "a", "--head", "b", ran=True)
        for action, answer in (("scope", {"version": 1, "run": True}), ("compare", MEASURED)):
            self.install(answer, 1)
            self.refuse("tarsci 0.1.0 failed", "evidence", action, "--base", "a", "--head", "b", ran=True)
        self.assertFalse((self.repo / "comparison.json").exists())
        self.install(CLEAN)
        (self.bin / "tarsci").write_text("#!/missing/program\n")
        self.pin({"tarsci": {"version": "0.1.0", "digest": "sha256:" + sha256((self.bin / "tarsci").read_bytes()).hexdigest()}})
        self.refuse("tarsci 0.1.0 does not start")
        source = (ROOT / "apps/gitruvius/src/tools.blood").read_text()
        self.assertIn(f'OWN_VERSION: str = "{re.search(r"version: .([0-9.]+)", (ROOT / "apps/gitruvius/package.blood").read_text())[1]}"', source)

    def test_scan_findings(self):
        rows = [LEAK, LEAK | {"tool": "actionlint", "path": "ci.yml", "column": 4, "rule": "actionlint/syntax", "detail": ""}, LEAK | {"tool": "trivy", "path": "Cargo.lock", "line": 0, "rule": "CVE-1", "detail": "demo@1"}]
        self.install(CLEAN | {"scan": "findings", "findings": rows, "warnings": ["Semgrep did not finish big.rs"]}, 1)
        result = self.ours("security", "scan", "--base", "main")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.splitlines(), [
            r'Finding: "a\n\u0023#[x:3: betterleaks key (commit abc)"', 'Finding: "ci.yml:3:4: actionlint/syntax"', 'Finding: "Cargo.lock: trivy CVE-1 (demo@1)"',
            'Warning: "Semgrep did not finish big.rs"', "2 existing workflow or dependency findings",
        ])
        self.assertEqual(result.stderr, "from the project\n")
        self.assertEqual(self.calls.read_text(), "scan main\n")
        self.install(CLEAN | {"scan": "incomplete", "problems": ["trivy is unavailable", "zizmor failed"]}, 2)
        result = self.ours("security", "scan")
        self.assertEqual((result.returncode, result.stderr), (1, 'from the project\n"trivy is unavailable"\n"zizmor failed"\n'))
        self.assertEqual(self.calls.read_text(), "scan\n")

    def test_scope_answers_for_a_workflow(self):
        for answer, says in (({"run": False}, "run=no\n"), ({"run": True}, "run=yes\n"), ({"run": True, "node_version": "24.1"}, "run=yes\nnode_version=24.1\n")):
            self.install({"version": 1, **answer})
            result = self.ours("evidence", "scope", "--base", "one", "--head=two")
            self.assertEqual((result.returncode, result.stdout), (0, says))
            self.assertEqual(self.calls.read_text(), "scope one two\n")
        self.install({"version": 1, "run": True})
        self.refuse("Name both commits with --base and --head", "evidence", "scope", "--base", "one")
        self.env |= {"BASE": "three", "HEAD": "four"}
        self.ours("evidence", "scope", "--head", "two")
        self.assertEqual(self.calls.read_text(), "scope three two\n")

    def test_a_comparison_is_saved_as_it_came(self):
        summary = self.root / "summary"
        summary.write_text("before\n")
        self.env |= {"BASE": "one", "HEAD": "two", "GITHUB_STEP_SUMMARY": str(summary)}
        self.install(MEASURED | {"scene": "Window", "pixels": 9, "changed": 0, "images": ["x"]})
        result = self.ours("evidence", "compare")
        self.assertEqual((result.returncode, result.stdout), (0, '"sample" median ms, p95 ms, peak MiB [[1.5,2.0,3.0],[2.0,3.25,4.0]]\n'))
        self.assertEqual((self.repo / "comparison.json").read_text(), (self.root / "answer").read_text())
        self.assertEqual(summary.read_text(), f"before\nAdvisory measurements (median ms, p95 ms, peak MiB)\n\n- `{'c' * 12}` [1.5,2.0,3.0]\n\n- `{'a' * 12}` [2.0,3.25,4.0]\n\n0 of 9 pixels differ.\n")
        self.install(MEASURED)
        del self.env["GITHUB_STEP_SUMMARY"]
        self.assertEqual(self.ours("evidence", "compare").returncode, 0)
        self.assertEqual(json.loads((self.repo / "comparison.json").read_text()), MEASURED)
        self.env["GITHUB_STEP_SUMMARY"] = str(self.root / "missing/summary")
        self.calls.write_text("")
        self.refuse("Cannot open", "evidence", "compare", ran=True)
        (self.repo / "comparison.json").unlink()
        (self.repo / "comparison.json").symlink_to(summary)
        self.calls.write_text("")
        self.refuse("Unsafe destination comparison.json", "evidence", "compare", ran=True)
