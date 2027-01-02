import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOWS = ".github/workflows"
STUB = """#!{python}
import json, os, pathlib, sys
root = pathlib.Path({root!r})
name = pathlib.Path(sys.argv[0]).name
side = "new" if pathlib.Path("new/action.yml").exists() else "old"
with (root / "calls").open("a") as log:
    log.write(json.dumps([name, sys.argv[1:], sorted(str(p) for p in pathlib.Path().rglob("*") if name == "actionlint")]) + "\\n")
answers = json.loads((root / "answers").read_text())
answer = answers.get(name + " " + side, answers.get(name))
print("::warning::raw scanner output", file=sys.stderr)
if answer == "lines":
    answer, sizes = [], answers["sizes"]
    for path in sorted(pathlib.Path(".github/workflows").iterdir()):
        for line in range(1, len(path.read_text().splitlines()) + 1):
            for old in range(1, sizes[path.name] + 1) if side == "new" else [line]:
                answer.append(dict(filepath=str(path), line=line, column=0, kind="line", message=str(old)))
if isinstance(answer, dict) and "code" in answer:
    print(answer["out"] if isinstance(answer["out"], str) else json.dumps(answer["out"]).replace("$CWD", os.getcwd()))
    sys.exit(answer["code"])
print(json.dumps(answer).replace("$CWD", os.getcwd()))
"""
CLEAN = {"betterleaks": [], "semgrep": {"results": []}, "actionlint": [], "zizmor": [], "trivy": {"Results": []}}
STEPS = "jobs:\n  test:\n    steps:\n"


def lint(line, column=5, path=f"{FLOWS}/ci.yml", message="bad"):
    return {"filepath": path, "line": line, "column": column, "kind": "syntax", "message": message}


def unsafe(row, route=({"Key": "jobs"}, {"Key": "test"}, {"Key": "steps"}, {"Index": 0}), path=f"{FLOWS}/ci.yml", feature="run: bad"):
    primary = {
        "symbolic": {"kind": "Primary", "key": {"Local": {"verbatim_path": path}}, "route": {"route": list(route)}},
        "concrete": {"feature": feature, "location": {"start_point": {"row": row, "column": 4}}},
    }
    return {"ident": "unsafe", "locations": [{"symbolic": {"kind": "Related"}}, primary]}


def vulnerable(target, version="1"):
    return {"Target": target, "Vulnerabilities": [{"VulnerabilityID": "CVE-fixture", "PkgName": "demo", "InstalledVersion": version}]}


class Repository:
    def __init__(self, test):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.test, self.outer = test, Path(folder.name)
        self.root, tools, temp = (self.outer / name for name in ("repository", "bin", "temp"))
        for path in (self.root, tools, temp):
            path.mkdir()
        for name in ("git", "sh", "mktemp"):
            (tools / name).symlink_to(shutil.which(name))
        for name in CLEAN:
            (tools / name).write_text(STUB.format(python=sys.executable, root=str(self.outer)))
            (tools / name).chmod(0o755)
        self.env = {"PATH": str(tools), "HOME": str(self.outer), "TMPDIR": str(temp)}
        self.git("init", "--quiet", "-b", "main")
        self.answers = dict(CLEAN)

    def git(self, *args):
        command = ["git", "-c", "user.name=test", "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false", *args]
        return subprocess.run(command, cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, files=(), message="change"):
        for path, text in dict(files).items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_bytes(text if isinstance(text, bytes) else text.encode())
        self.git("add", "-A")
        self.git("commit", "--quiet", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def scan(self, *args, code=0, problems=()):
        (self.outer / "answers").write_text(json.dumps(self.answers))
        (self.outer / "calls").write_text("")
        result = self.test.run_program("scan", *args, cwd=self.root, env=self.env)
        self.test.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.test.assertNotIn("raw scanner output", result.stdout + result.stderr)
        self.test.assertEqual(list((self.outer / "temp").iterdir()), [])
        found = json.loads(result.stdout)
        self.test.assertEqual(found["problems"], list(problems))
        self.test.assertEqual(found["scan"], ["clean", "findings", "incomplete"][code])
        self.raw = result.stdout
        return found

    def calls(self, name):
        rows = [json.loads(line) for line in (self.outer / "calls").read_text().splitlines()]
        return [(args, files) for tool, args, files in rows if tool == name]


def places(found):
    return [f"{row['tool']} {row['path']}:{row['line']}:{row['column']} {row['rule']} {row['detail']}".rstrip() for row in found["findings"]]


class Scan:
    def before_and_after(self, before, after, **more):
        repo = Repository(self)
        repo.commit({f"{FLOWS}/ci.yml": before, **more})
        repo.commit({f"{FLOWS}/ci.yml": after, "new/action.yml": "name: local"})
        return repo

    def test_a_line_keeps_its_identity_through_edits(self):
        cases = json.loads((HERE / "workflows.json").read_text())
        repo = Repository(self)
        names = [f"{i:03}.yml" for i in range(len(cases))]
        repo.commit({f"{FLOWS}/{name}": case["before"] for name, case in zip(names, cases)})
        repo.commit({"new/action.yml": "", **{f"{FLOWS}/{name}": case["after"] for name, case in zip(names, cases)}})
        sizes = {name: len(case["before"].splitlines()) for name, case in zip(names, cases)}
        repo.answers |= {"actionlint": "lines", "sizes": sizes}
        found = repo.scan("HEAD^", code=1)
        new = {(row["path"].rpartition("/")[2], row["detail"], row["line"]) for row in found["findings"]}
        for name, case in zip(names, cases):
            with self.subTest(case["test"], name=name):
                after = range(1, len(case["after"].splitlines()) + 1)
                lines = {str(i): j for i in range(1, sizes[name] + 1) for j in after if (name, str(i), j) not in new}
                self.assertEqual(lines, case["lines"])
        self.assertEqual(found["existing"], sum(len(case["lines"]) for case in cases))

    def test_actionlint_reads_copies_and_follows_a_moved_line(self):
        step = "      - name: Example\n        run: bad\n"
        moved = STEPS + "".join("  " + line for line in step.splitlines(True))
        extra = {".github/actionlint.yaml": "invalid", "tools/two/action.yaml": "name: local", f"{FLOWS}/old.yml/README.md": "text", f"{FLOWS}/.yml": "x"}
        repo = self.before_and_after(STEPS + step, moved, **extra)
        repo.answers |= {"actionlint old": {"code": 1, "out": [lint(5, 14), lint(9), lint(0), lint(1, path="gone.yml")]}}
        repo.answers |= {"actionlint new": {"code": 1, "out": [lint(5, 16), lint(5, 16), lint(1, 0, message="open $CWD/x.yml")]}}
        found = repo.scan("main^", code=1)
        self.assertEqual(found["existing"], 1)
        self.assertEqual(places(found), [f"actionlint {FLOWS}/ci.yml:5:16 actionlint/syntax bad", f"actionlint {FLOWS}/ci.yml:1:0 actionlint/syntax open x.yml"])
        (args, files), _ = repo.calls("actionlint")
        self.assertEqual(args, ["-shellcheck=", "-format", "{{json .}}", f"{FLOWS}/ci.yml"])
        self.assertEqual([name for name in files if "." in name.rpartition("/")[2]], [".git", ".github", f"{FLOWS}/ci.yml", "tools/two/action.yaml"])
        repo.answers["actionlint old"]["out"] = [lint(5, 1)]
        repo.answers["actionlint new"] = []
        self.assertEqual(repo.scan("HEAD^")["existing"], 0)

    def test_a_message_that_may_quote_a_secret_is_withheld(self):
        repo = self.before_and_after(STEPS, STEPS)
        repo.answers["actionlint new"] = [lint(2, message="PRIVATE")]
        self.assertIn("PRIVATE", places(repo.scan("HEAD^", code=1))[0])
        leak = {"Commit": "a" * 40, "File": f"{FLOWS}/old-name.yml", "StartLine": 2, "RuleID": "key"}
        for answer, code, problems in (([leak], 1, []), ("bad", 2, ["Betterleaks failed (exit 0). Check the scanner and the Git history"])):
            repo.answers["betterleaks"] = {"code": 0, "out": answer}
            self.assertEqual(repo.scan("HEAD^", code=code, problems=problems)["findings"][-1]["detail"], "Message withheld. The branch may hold a secret")
            self.assertNotIn("PRIVATE", repo.raw)

    def test_a_long_script_is_compared(self):
        script = STEPS + "      - run: |\n" + "".join(f"          echo {i} {'x' * 50}\n" for i in range(4000))
        repo = self.before_and_after(script, script + "          echo more\n")
        repo.answers |= {"actionlint old": [lint(5)], "actionlint new": [lint(5)]}
        self.assertEqual(repo.scan("HEAD^")["existing"], 1)

    def test_zizmor_follows_a_step(self):
        before = STEPS + "      - name: Build\n        run: bad\n"
        repo = self.before_and_after(before, before.replace("Build", "Compile").replace("steps:\n", "steps:\n      - run: clean\n"))
        repo.answers |= {"zizmor old": [unsafe(4)], "zizmor new": [unsafe(5)]}
        self.assertEqual(repo.scan("HEAD^")["existing"], 1)
        for args, _ in repo.calls("zizmor"):
            self.assertIn("--no-config", args)
        repo.answers["zizmor new"] = [unsafe(5), unsafe(5), unsafe(3)]
        self.assertEqual(places(repo.scan("HEAD^", code=1)), [f"zizmor {FLOWS}/ci.yml:6:5 unsafe", f"zizmor {FLOWS}/ci.yml:4:5 unsafe"])
        other = [{"Key": "jobs"}, {"Key": "deploy"}]
        repo.answers |= {"zizmor old": [unsafe(1, other[:1])], "zizmor new": [unsafe(1, other[:1]), unsafe(1, other)]}
        found = repo.scan("HEAD^", code=1)
        self.assertEqual((len(found["findings"]), found["existing"]), (1, 1))
        repo.answers |= {"zizmor old": [unsafe(3)], "zizmor new": []}
        self.assertEqual(repo.scan("HEAD^")["existing"], 0)
        repo.answers["zizmor new"] = [unsafe(1, path="other.yml")]
        repo.scan("HEAD^", code=2, problems=["zizmor named an unexpected file"])

    def test_a_renamed_workflow_keeps_its_findings(self):
        repo = Repository(self)
        step = "      - run: build\n"
        repo.commit({f"{FLOWS}/check.yml": STEPS + step, f"{FLOWS}/gone.yml": STEPS + step})
        (repo.root / FLOWS / "check.yml").rename(repo.root / FLOWS / "renamed check.yaml")
        (repo.root / FLOWS / "gone.yml").unlink()
        repo.commit({"new/action.yml": ""})
        old, new = f"{FLOWS}/check.yml", f"{FLOWS}/renamed check.yaml"
        repo.answers |= {"actionlint old": [lint(4, path=old), lint(4, path=f"{FLOWS}/gone.yml")], "actionlint new": [lint(4, path=new)]}
        repo.answers |= {"zizmor old": [unsafe(3, path=old), unsafe(3, path=f"{FLOWS}/gone.yml")], "zizmor new": [unsafe(3, path=new)]}
        self.assertEqual(repo.scan("HEAD^")["existing"], 2)

    def test_dependencies_follow_a_moved_lockfile_and_count_copies(self):
        repo = Repository(self)
        repo.commit({"Cargo.lock": "package"})
        (repo.root / "app").mkdir()
        (repo.root / "Cargo.lock").rename(repo.root / "app/Cargo.lock")
        repo.commit({"new/action.yml": ""})
        repo.answers |= {"trivy old": {"Results": [vulnerable("Cargo.lock"), {"Target": "x"}]}, "trivy new": {"Results": [vulnerable("app/Cargo.lock")]}}
        self.assertEqual(repo.scan("HEAD^")["existing"], 1)
        for args, _ in repo.calls("trivy"):
            self.assertEqual([args[args.index(flag) + 1] for flag in ("--config", "--ignorefile")], ["", ""])
        self.assertEqual(repo.calls("actionlint") + repo.calls("zizmor"), [])
        repo.answers["trivy new"]["Results"] += [vulnerable("Cargo.lock"), vulnerable("app/Cargo.lock", "2")]
        found = repo.scan("HEAD^", code=1)
        self.assertEqual(places(found), ["trivy Cargo.lock:0:0 CVE-fixture demo@1", "trivy app/Cargo.lock:0:0 CVE-fixture demo@2"])
        self.assertEqual(len(repo.scan(code=1)["findings"]), 3)

    def test_trees_hold_the_original_regular_files(self):
        repo = Repository(self)
        repo.commit({".gitattributes": "*.lock export-ignore\n*.yml export-subst eol=crlf\n", "a.lock": b"lock\0", f"{FLOWS}/job.yml": "$Format:%H$"})
        (repo.root / "outside").symlink_to("/etc")
        repo.commit({"big": b"x" * 40_000_000, "other": b"y" * 40_000_000, "new/action.yml": ""})
        seen = repo.outer / "seen"
        (Path(repo.env["PATH"]) / "trivy").write_text(f"#!/bin/sh\n{shutil.which('cp')} -R . {seen}\necho '{{}}'\n")
        repo.scan()
        self.assertEqual((seen / "a.lock").read_bytes(), b"lock\0")
        self.assertEqual((seen / FLOWS / "job.yml").read_text(), "$Format:%H$")
        self.assertEqual([(seen / name).stat().st_size for name in ("big", "other")], [40_000_000] * 2)
        self.assertFalse((seen / "outside").is_symlink())

    def test_leaks_are_reported_without_their_text(self):
        repo = Repository(self)
        base, head = repo.commit({"a": "1"}), repo.commit({"b": "2"})
        item = {"Commit": head, "File": "b\n##[x", "StartLine": 1, "RuleID": "key", "Secret": "PRIVATE"}
        repo.answers["betterleaks"] = {"code": 1, "out": [item]}
        found = repo.scan("HEAD^", code=1)
        self.assertEqual(found["findings"], [{"tool": "betterleaks", "path": "b\n##[x", "line": 1, "column": 0, "rule": "key", "detail": f"commit {head[:10]}"}])
        self.assertNotIn("PRIVATE", repo.raw)
        self.assertNotIn("##[", repo.raw)
        (args, _), = repo.calls("betterleaks")
        self.assertIn(f"--log-opts=--diff-merges=remerge {base}..HEAD", args)
        self.assertEqual(args[args.index("--config") + 1], ".repo/betterleaks.toml")
        repo.answers["betterleaks"] = []
        repo.scan()
        self.assertIn("--log-opts=--diff-merges=first-parent --all", repo.calls("betterleaks")[0][0])
        for code, out in ((0, "bad"), (1, ""), (1, []), (2, []), (0, {})):
            with self.subTest(code=code, out=out):
                repo.answers["betterleaks"] = {"code": code, "out": out}
                repo.scan(code=2, problems=[f"Betterleaks failed (exit {code}). Check the scanner and the Git history"])
        repo.answers["betterleaks"] = {"code": 1, "out": [{"Commit": head}]}
        repo.scan(code=2, problems=["An answer has no File"])

    def test_an_octopus_merge_reports_only_what_it_wrote(self):
        repo = Repository(self)
        start = repo.commit({"root": ""})
        for branch in ("base", "side"):
            repo.git("switch", "--quiet", "-c", branch, start)
            files = {branch: "inherited\n"}
            if branch == "base":
                files |= {"notes!.txt": "inherited", "notes/index.md": "", "surrounded": "before\ninherited\nafter\n", "old name": "identical inherited line\n" * 5}
            repo.commit(files)
        repo.git("switch", "--quiet", "main")
        repo.commit()
        repo.git("merge", "--quiet", "--no-ff", "--no-commit", "base", "side")
        repo.git("mv", "old name", "new\rname")
        (repo.root / "side").chmod(0o755)
        head = repo.commit({"base": "inherited\nresolution\n", "surrounded": "new before\ninherited\nnew after\n", "new\rname": "identical inherited line\n" * 5 + "new line\n"})
        repo.git("config", "diff.interHunkContext", "1")
        cases = [
            ("bundle.zip!file.txt", 1, True), ("notes/index.md!x", 1, True), ("unmapped", 1, True), ("notes!.txt", 1, False), ("base", 1, False), ("base", 2, True),
            ("side", 1, False), ("new\rname", 1, False), ("new\rname", 6, True), ("surrounded", 2, False), ("surrounded", 3, True),
        ]
        rows = [{"Commit": head, "File": path, "StartLine": line, "EndLine": line, "RuleID": "key"} for path, line, _ in cases]
        repo.answers["betterleaks"] = {"code": 1, "out": [*rows, {"Commit": "odd", "File": "x", "StartLine": 1, "RuleID": "key"}]}
        found = repo.scan(start, code=1)["findings"]
        count = len(rows) + 1
        self.assertEqual(len(found) - count, sum(new for *_, new in cases) + 1)
        self.assertEqual([(row["path"], row["line"]) for row in found[count:-1]], [(path, line) for path, line, new in cases if new])
        self.assertIn(f"--log-opts=--diff-merges=first-parent --min-parents=3 {start}..HEAD", repo.calls("betterleaks")[1][0])

    def test_semgrep_warnings_and_failures(self):
        repo = Repository(self)
        base = repo.commit({"a": "1"})
        timeout = {"type": "Timeout", "level": "warn", "code": 2, "path": "big.rs", "rule_id": "shell", "message": "PRIVATE"}
        partial = timeout | {"type": ["PartialParsing", [{"text": "PRIVATE"}]], "code": 3}
        fatal = timeout | {"type": "RuleParseError", "level": "error"}
        finding = {"check_id": "tls", "path": "lib.rs", "start": {"line": 2, "col": 9}, "extra": {"lines": "PRIVATE"}}
        failed, reported = "Semgrep failed (exit {})", "Semgrep reported {}"
        cases = [
            (0, [], [], 0, []), (2, [timeout], [], 0, []), (3, [partial], [], 0, []), (3, [partial | {"type": "ParseError", "spans": [{}]}], [], 0, []),
            (2, [timeout, partial], [], 0, []), (2, [timeout], [finding], 1, []), (1, [], [finding], 1, []), (0, [], [finding], 1, []),
            (1, [timeout], [], 2, [failed.format(1)]), (2, [], [], 2, [failed.format(2)]), (7, [timeout], [], 2, [failed.format(7)]),
            (2, [timeout, fatal], [], 2, [reported.format("RuleParseError")]), (0, [fatal], [], 2, [reported.format("RuleParseError")]),
            (2, [timeout | {"level": "error"}], [], 2, [reported.format("Timeout"), failed.format(2)]),
            (3, [partial | {"type": "ParseError"}], [], 2, [reported.format("ParseError"), failed.format(3)]),
            (0, [fatal | {"type": []}], [], 2, [reported.format("unknown")]),
        ]
        for status, errors, results, code, problems in cases:
            with self.subTest(status=status, errors=errors):
                repo.answers["semgrep"] = {"code": status, "out": {"errors": errors, "results": results}}
                found = repo.scan(base, code=code, problems=problems)
                self.assertNotIn("PRIVATE", repo.raw)
                self.assertEqual(places(found), ["semgrep lib.rs:2:9 tls"] if results else [])
                if code == 0 and errors:
                    self.assertIn("Semgrep did not finish big.rs", found["warnings"][0])
        nameless = [{k: v for k, v in partial.items() if k != "rule_id"}, partial | {"rule_id": None}]
        repo.answers["semgrep"] = {"code": 0, "out": {"results": [], "errors": nameless}}
        self.assertEqual(repo.scan(base)["warnings"], ["Semgrep did not finish big.rs (PartialParsing, parser)"] * 2)
        (args, _), = repo.calls("semgrep")
        for flag in ("--strict", "--error", "--x-ignore-semgrepignore-files"):
            self.assertIn(flag, args)
        self.assertEqual([args[args.index(flag) + 1] for flag in ("--timeout", "--timeout-threshold", "--baseline-commit")], ["10", "0", base])
        for out in ("bad", {}, {"results": {}}, {"results": [], "errors": 1}):
            repo.answers["semgrep"] = {"code": 0, "out": out}
            repo.scan(code=2, problems=["Semgrep gave an unreadable answer (exit 0)"])
        repo.answers["semgrep"] = {"code": 0, "out": {"results": [{"path": "x", "start": {"line": "2", "col": 1}}]}}
        repo.scan(code=2, problems=["line is not a number"])

    def test_a_failed_scanner_leaves_the_scan_incomplete(self):
        repo = self.before_and_after(STEPS, STEPS)
        unreadable, failed = "{} gave an unreadable answer", "{} failed (exit {})"
        cases = [
            ("actionlint", 3, [], failed), ("actionlint", 1, [], "actionlint failed without a finding"), ("actionlint", 0, "bad", unreadable), ("zizmor", 1, [], failed),
            ("zizmor", 0, "bad", unreadable), ("trivy", 1, {}, failed), ("trivy", 0, "bad", unreadable), ("trivy", 0, [], unreadable), ("trivy", 0, {"Results": [{}]}, "An answer has no Target"),
            ("actionlint", 0, {}, unreadable), ("zizmor", 0, {}, unreadable), ("zizmor", 0, "null", unreadable), ("zizmor", 0, [{"ident": "x", "locations": {}}], unreadable),
            *(("zizmor", 0, [{"ident": "x", "locations": places}], unreadable) for places in (None, [], [{"symbolic": {"kind": "Related"}}])),
            ("trivy", 0, {"Results": {}}, unreadable), ("trivy", 0, {"Results": [{"Target": "x", "Vulnerabilities": 1}]}, unreadable),
            ("actionlint", 0, [{"filepath": 1}], "filepath is not text"),
        ]
        for name, code, out, problem in cases:
            with self.subTest(name, code=code, out=out):
                repo.answers = CLEAN | {name: {"code": code, "out": out}, "betterleaks": {"code": 1, "out": [{"Commit": "a", "File": "x", "StartLine": 1, "RuleID": "key"}]}}
                found = repo.scan("HEAD^", code=2, problems=[problem.format(name, code)])
                self.assertEqual(len(found["findings"]), 1)
        repo.answers = dict(CLEAN)
        trivy = Path(repo.env["PATH"]) / "trivy"
        trivy.write_text("#!/bin/sh\nprintf '\\377'\n")
        repo.scan(code=2, problems=["trivy did not answer in UTF-8"])
        trivy.write_text("#!/bin/sh\nkill -9 $$\n")
        repo.scan(code=2, problems=["trivy failed (exit 255)"])
        trivy.unlink()
        repo.scan(code=2, problems=["trivy is unavailable"])

    def test_what_a_scan_needs(self):
        repo = Repository(self)
        repo.commit({"a": "1", f"{FLOWS}/ci.yml": b"name: \xff"})
        repo.scan(code=2, problems=[f"{FLOWS}/ci.yml is not UTF-8"])
        repo.commit({f"{FLOWS}/ci.yml": STEPS})
        entry = repo.git("ls-tree", "HEAD", "a").replace("\ta", "\t..")
        tree = subprocess.run(["git", "mktree"], cwd=repo.root, input=entry + "\n", capture_output=True, text=True, check=True).stdout.strip()
        odd = repo.git("commit-tree", tree, "-p", "HEAD", "-m", "odd")
        repo.git("reset", "--quiet", "--soft", repo.git("commit-tree", "HEAD^{tree}", "-p", odd, "-m", "after"))
        repo.scan("HEAD^", code=2, problems=["Unexpected path in Git"])

        def refused(*args, message, cwd=repo.root):
            self.unusable("scan", *args, message=message, cwd=cwd, env=repo.env)

        refused("none", message="git merge-base failed")
        refused("--all", message="Usage: tarsci plan")
        refused("a", "b", message="Usage: tarsci plan")
        repo.git("switch", "--quiet", "--orphan", "other")
        repo.commit({"b": "1"})
        refused("main", message="main and HEAD share no history")
        repo.git("switch", "--quiet", "main")
        (repo.root / "loose").write_text("")
        refused(message="Commit the changes before the scan")
        (repo.root / "loose").unlink()
        refused(message="git status failed", cwd=repo.outer)
        shallow = repo.outer / "shallow"
        repo.git("clone", "--quiet", "--depth=1", "--branch=main", repo.root.as_uri(), str(shallow))
        refused(message="git fetch --unshallow", cwd=shallow)
        mktemp = Path(repo.env["PATH"]) / "mktemp"
        mktemp.unlink()
        mktemp.write_text("#!/bin/sh\nexit 1\n")
        mktemp.chmod(0o755)
        refused(message="Cannot create a temporary folder")


if __name__ == "__main__":
    unittest.main()
