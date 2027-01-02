import json
import shutil
from hashlib import sha256
from pathlib import Path

from test_baseline import ACTION, MANIFEST, SOURCE, Managed
from test_gitruvius import PROGRAM, RECORDS, ROOT, record

RETIRED = [".repo/brain.py", ".repo/decisions.py", ".repo/evidence.py", ".repo/reviewers.py", ".repo/scan", ".repo/security.py", ".repo/stack.py"]
CASES = {case["id"]: case["expect"] for case in json.loads((ROOT / "contracts/operations/baseline.json").read_text())["cases"]}


def digest(path):
    return "sha256:" + sha256(Path(path).read_bytes()).hexdigest()


class Manifest(Managed):
    """A project on version 2 and templates that pin tools instead of copying scripts."""

    def setUp(self):
        super().setUp()
        self.next = self.root / "next/baseline"
        shutil.copytree(SOURCE, self.next)
        for name in RETIRED:
            (self.next / name).unlink()
        (self.next / "mise-tasks/check").write_text("#!/bin/sh\ngitruvius baseline check\n")
        shutil.copy(SOURCE.parent / "pr-test.yml.in", self.next.parent)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        (self.bin / "tarsci").write_text("#!/bin/sh\nexit 9\n")
        (self.bin / "tarsci").chmod(0o755)
        self.env["PATH"] = f"{self.bin}:{self.env['PATH']}"
        self.pins = {"gitruvius": {"version": "0.1.0", "digest": digest(PROGRAM)}, "tarsci": {"version": "0.1.0", "digest": digest(self.bin / "tarsci")}}
        (self.next.parent / "tools.json").write_text(json.dumps(self.pins))
        shutil.rmtree(self.repo / "brain")
        self.sync("--apply")
        self.commit("version 2")
        self.before = self.tree()

    def upgrade(self, *args, **options):
        return self.sync(*args, source=self.next, **options)

    def expect(self, case, result):
        """The recorded case asks for this result, and only a case that writes may change the project."""
        self.assertEqual(CASES[case]["result"], result)
        self.assertEqual(CASES[case]["writes"], self.tree() != self.before)

    def checked(self, error=""):
        result = self.ours("baseline", "check")
        self.assertEqual((result.returncode, result.stderr), (1 if error else 0, error))

    def test_an_upgrade_and_the_way_back(self):
        changes = ["mise-tasks/check", *(f"removed {name}" for name in RETIRED), MANIFEST]
        self.assertEqual(self.upgrade(code=1), changes)
        self.assertEqual(self.tree(), self.before)
        self.assertEqual(self.upgrade("--apply"), changes)
        self.expect("upgrade-clean-copy", "upgraded")
        manifest = json.loads((self.repo / MANIFEST).read_text())
        self.assertEqual(list(manifest), ["version", "tools", "files", "executable", "retired"])
        self.assertEqual((manifest["version"], manifest["tools"]), (3, self.pins))
        self.assertEqual(manifest["files"], {name: digest(self.repo / name) for name in manifest["files"]})
        self.assertEqual(manifest["retired"], {name: digest(SOURCE / name) for name in RETIRED})
        self.assertEqual(manifest["executable"][-1], ".repo/scan")
        self.assertEqual(self.upgrade(), [])
        self.checked()
        self.sync(code=1, error="These templates go back to manifest version 2. Add --rollback\n")
        self.upgrade("--rollback", code=1, error="There is nothing to roll back\n")
        self.assertEqual(self.sync("--rollback", code=1)[-1], MANIFEST)
        self.sync("--rollback", "--apply")
        self.assertEqual(self.tree(), self.before)
        self.assertEqual(CASES["rollback"], {"result": "restored", "writes": True, "detail": "Recreate the retired copies with the recorded digests and modes."})

    def test_an_exact_copy_of_a_replaced_script_is_no_guidance(self):
        self.upgrade("--apply")
        script = (SOURCE / ".repo/decisions.py").read_text()
        self.write(RECORDS / "DEC-20261218-abcdef-sample.md", record("20261218-abcdef"))
        for name, text, outdated in (("old/.repo/decisions.py", script, False), ("old/.repo/decisions.py", script + "#\n", True), ("old/.repo/brain.py", script, True)):
            with self.subTest(name, outdated=outdated):
                self.write(name, text)
                self.commit(name)
                result = self.ours("decisions", "audit")
                self.assertEqual(f"{name}:" in result.stdout + result.stderr, outdated, result.stdout + result.stderr)
                (self.repo / name).unlink()
        manifest = json.loads((self.repo / MANIFEST).read_text())
        self.write(MANIFEST, json.dumps(manifest | {"files": {}}))
        self.write("old/.repo/decisions.py", script)
        self.write("edited/.repo/decisions.py", script + "#\n")
        self.commit("no managed files")
        result = self.ours("decisions", "audit")
        self.assertIn("edited/.repo/decisions.py:", result.stdout + result.stderr)
        self.assertNotIn("old/.repo/decisions.py:", result.stdout + result.stderr)

    def test_a_rollback_needs_the_same_templates(self):
        self.upgrade("--apply")
        after = self.tree()
        older = self.root / "older/baseline"
        shutil.copytree(SOURCE, older)
        (older / ".repo/brain.py").write_text("another version")
        self.sync("--rollback", "--apply", source=older, code=1, error="The templates hold another version of .repo/brain.py\n")
        shutil.copy(SOURCE / ".repo/brain.py", older / ".repo/brain.py")
        (older / ".repo/scan").chmod(0o644)
        self.sync("--rollback", "--apply", source=older, code=1, error="The templates hold another version of .repo/scan\n")
        (older / ".repo/scan").chmod(0o755)
        (older / ".repo/brain.py").unlink()
        self.sync("--rollback", "--apply", source=older, code=1, error="The templates lack .repo/brain.py\n")
        self.write(".repo/scan", "mine")
        self.sync("--rollback", "--apply", code=1, error="Local edits or unmanaged files: .repo/scan\n")
        (self.repo / ".repo/scan").unlink()
        self.assertEqual(self.tree(), after)

    def test_an_edited_copy_stays(self):
        for name, change in ((".repo/scan", lambda path: path.write_text("mine")), (".repo/stack.py", lambda path: path.chmod(0o755))):
            change(self.repo / name)
        self.before = self.tree()
        self.upgrade("--apply", "--adopt", code=1, error="Local edits in retired files. Move them first: .repo/scan, .repo/stack.py\n")
        self.expect("upgrade-edited-copy", "refused")

    def test_a_copy_in_use_stays(self):
        self.write(".repo/scenario.py", "from evidence import run\n")
        self.write("README.md", "Run .repo/security.py\n")
        self.write("notes.py", "import security\n")
        self.write("tools/security.py", "x = 1\n")
        self.write("docs/stack/README.md", "x\n")
        self.write("old/stack.py", "x = 1\n")
        self.git("add", "-A")
        (self.repo / "old/stack.py").unlink()
        users = {
            ".repo/helper.py": ("import json, decisions as records\n", ".repo/decisions.py"),
            ".repo/lint": ("echo .repo/{}\nshellcheck .repo/{test,scan} mise-tasks/{audit,gate}\n", ".repo/scan"),
            ".repo/pages": ("python3 -m py_compile .repo/{scenario,stack}.py. Done.\n", ".repo/stack.py"),
            ".repo/test": ("python3 .repo/stack.py\n", ".repo/stack.py"),
            "tests/a_workload.py": ("from stack import run\n", ".repo/stack.py"),
            "tests/test_it.py": ('sys.path.insert(0, ".repo")\nfrom evidence import run\n', ".repo/evidence.py"),
        }
        for name, (text, _) in users.items():
            self.write(name, text)
        self.before = self.tree()
        self.upgrade("--apply", code=1, error=f"Retired files are still in use: {', '.join(f'{name} uses {old}' for name, (_, old) in users.items())}\n")
        self.expect("upgrade-imported-copy", "refused")
        for name in users:
            self.write(name, "import decisions_of_mine, brains\nfrom os import path\nx = '.repo/{scanner,test} .repo/{scan,stack}.sh .repo/{brain,stack}.py3 scan .repo/{scan'\n")
        self.upgrade("--apply")

    def test_an_interrupted_upgrade_runs_again(self):
        done = self.root / "done"
        shutil.copytree(self.repo, done)
        self.upgrade("--apply")
        whole = self.tree()
        for missing in range(len(RETIRED) + 1):
            with self.subTest(removed=missing):
                shutil.rmtree(self.repo)
                shutil.copytree(done, self.repo)
                shutil.copy(self.next / "mise-tasks/check", self.repo / "mise-tasks/check")
                for name in RETIRED[:missing]:
                    (self.repo / name).unlink()
                self.upgrade("--apply")
                self.assertEqual(self.tree(), whole)
        self.expect("upgrade-interrupted", "upgraded")
        shutil.rmtree(self.repo)
        shutil.copytree(done, self.repo)
        (self.repo / ".repo").chmod(0o555)
        self.addCleanup((self.repo / ".repo").chmod, 0o755)
        result = self.ours("baseline", "sync", "--from", str(self.next), "--apply")
        self.assertEqual((result.returncode, result.stderr), (1, "Cannot remove .repo/brain.py\n"))
        (self.repo / ".repo").chmod(0o755)
        self.upgrade("--apply")
        self.assertEqual(self.tree(), whole)

    def test_a_check_needs_the_pinned_tools(self):
        self.upgrade("--apply")
        self.before = self.tree()
        self.checked()
        self.expect("offline-with-tools", "checked")
        program = (self.bin / "tarsci").read_bytes()
        (self.bin / "tarsci").write_bytes(b"#!/bin/sh\n")
        self.checked("The installed tarsci is not the reviewed build of tarsci 0.1.0\n")
        self.expect("wrong-digest", "failed")
        (self.bin / "tarsci").unlink()
        self.checked("tarsci 0.1.0 is not installed\n")
        self.expect("offline-without-tools", "failed")
        (self.bin / "tarsci").write_bytes(program)
        (self.bin / "tarsci").chmod(0o755)
        self.write(".repo/scan", "back")
        self.checked("Retired file is back: .repo/scan\n")
        (self.repo / ".repo/scan").unlink()
        manifest = json.loads((self.repo / MANIFEST).read_text())
        for change, says in (
            ({"version": 4}, "This repository has a newer baseline. Update Gitruvius first"), ({"version": 1}, "Refresh the baseline using new-repo"),
            ({"tools": {"tarsci": self.pins["tarsci"]}}, "Refresh the baseline using new-repo"),
            ({"tools": self.pins | {"gitruvius": self.pins["tarsci"]}}, "This Gitruvius is not the reviewed build of gitruvius 0.1.0"),
        ):
            self.write(MANIFEST, json.dumps(manifest | change))
            self.checked(says + "\n")
        self.write(MANIFEST, json.dumps(manifest | {"version": 4}))
        self.before = self.tree()
        self.upgrade("--apply", code=1, error="This repository has a newer baseline. Update Gitruvius first\n")
        self.expect("newer-manifest", "refused")

    def test_templates_with_broken_pins(self):
        pins = self.next.parent / "tools.json"
        for text in ("{", '{"tarsci": {"version": "1"}}', "[]"):
            pins.write_text(text)
            self.upgrade("--apply", code=1, error=f"Unreadable tool pins in {self.next}/../tools.json\n")
        for name in self.pins:
            pins.write_text(json.dumps({other: pin for other, pin in self.pins.items() if other != name}))
            self.upgrade("--apply", code=1, error=f"There is no pin for {name} in {self.next}/../tools.json\n")
        self.assertEqual(self.tree(), self.before)

    def test_a_later_sync_keeps_the_record(self):
        self.write(ACTION, "project owned")
        self.upgrade("--apply", "--group-pr-checks")
        first = json.loads((self.repo / MANIFEST).read_text())
        self.assertEqual(list(first)[-1], "group_pr_checks")
        (self.next / "mise-tasks/why").unlink()
        shutil.copy(SOURCE / ".repo/scan", self.next / ".repo/scan")
        self.assertEqual(self.upgrade("--apply"), [".repo/scan", "removed mise-tasks/why", MANIFEST])
        second = json.loads((self.repo / MANIFEST).read_text())
        self.assertEqual(sorted(second["retired"]), sorted({*RETIRED, "mise-tasks/why"} - {".repo/scan"}))
        self.checked()

    def test_the_fleet_audit_reads_both_versions(self):
        self.write(".mise.toml", "[tools]\n")
        self.upgrade("--apply")
        self.commit("version 3")
        inventory = self.root / "fleet.json"
        inventory.write_text('{"owner/repo": {}}')

        def audit(source, says):
            result = self.ours("audit", str(inventory), "--from", str(source), "--root", str(self.root))
            self.assertIn(says, result.stdout + result.stderr)
            return result.stdout

        drift = audit(self.next, "owner/repo ")
        self.assertNotIn(".repo", drift)
        self.write(".repo/scan", "back")
        self.assertIn("owner/repo .repo/scan", audit(self.next, "owner/repo "))
        (self.repo / ".repo/scan").unlink()
        (self.repo / ".repo/scan").mkdir()
        self.assertIn("owner/repo .repo/scan", audit(self.next, "owner/repo "))
        self.assertIn(MANIFEST, audit(SOURCE, "owner/repo "))
        manifest = json.loads((self.repo / MANIFEST).read_text())
        for name in ("../outside", "/etc/passwd", "a//b"):
            self.write(MANIFEST, json.dumps(manifest | {"retired": {name: ""}}))
            audit(self.next, f"Unsafe path {name}")
