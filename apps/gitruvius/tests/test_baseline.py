import base64
import hashlib
import json
import os
import re
import shutil
import sys

from test_gitruvius import ROOT, Parity

SOURCE = ROOT / "assets/baseline"
MANIFEST = ".repo/baseline.json"
ACTION = ".github/actions/pr-test/action.yml"
CHECKS, EVIDENCE = ".github/workflows/baseline.yml", ".github/workflows/evidence.yml"


class Managed(Parity):
    def setUp(self):
        super().setUp()
        self.names = sorted(str(path.relative_to(SOURCE)).removesuffix(".in") for path in SOURCE.rglob("*") if path.is_file())

    def sync(self, *args, code=0, error="", source=SOURCE):
        result = self.ours("baseline", "sync", "--from", str(source), *args)
        self.assertEqual((result.returncode, result.stderr), (code, error), result.stdout)
        return result.stdout.splitlines()

    def tree(self):
        files = (path for path in self.repo.rglob("*") if path.is_file() and ".git" not in path.relative_to(self.repo).parts)
        return {str(path.relative_to(self.repo)): (path.read_bytes(), os.access(path, os.X_OK)) for path in files}


class Sync(Managed):
    def setUp(self):
        super().setUp()
        shutil.rmtree(self.repo)
        self.repo.mkdir()

    def test_a_new_repository(self):
        listed = self.sync(code=1)
        self.assertEqual(self.tree(), {})
        self.assertEqual(sorted(listed), sorted([*self.names, MANIFEST]))
        self.assertEqual(self.sync("--apply"), listed)
        self.assertEqual(self.sync(), [])
        tree = self.tree()
        self.assertEqual(sorted(tree), sorted([*self.names, MANIFEST]))
        manifest = json.loads(tree[MANIFEST][0])
        self.assertEqual(tree[MANIFEST][0].decode(), json.dumps(manifest, indent=2) + "\n")
        self.assertEqual(list(manifest), ["version", "files", "executable"])
        self.assertEqual(manifest["files"], {name: hashlib.sha256(tree[name][0]).hexdigest() for name in self.names})
        self.assertEqual(manifest["executable"], [name for name in manifest["files"] if tree[name][1]])
        self.assertIn("mise-tasks/gate", manifest["executable"])
        self.assertEqual(self.ours("baseline", "check").returncode, 0)

    def test_this_repository_matches_its_templates(self):
        for name in json.loads((ROOT / MANIFEST).read_text())["files"]:
            self.write(name, (ROOT / name).read_bytes()).chmod((ROOT / name).stat().st_mode)
        for name in (MANIFEST, ACTION):
            self.write(name, (ROOT / name).read_bytes())
        self.assertEqual(self.sync(), [])

    def test_grouped_checks(self):
        self.sync("--apply")
        before = self.tree()
        self.sync("--group-pr-checks", code=1, error=f"Provide a project test action at {ACTION} before grouping PR checks\n")
        self.write(ACTION, "project owned")
        self.assertEqual(self.sync("--group-pr-checks", code=1), [CHECKS, EVIDENCE, MANIFEST])
        self.sync("--apply", "--group-pr-checks")
        self.assertEqual(self.sync(), [])
        checks, evidence = ((self.repo / name).read_text() for name in (CHECKS, EVIDENCE))
        self.assertEqual(checks, before[CHECKS][0].decode().replace("  pull_request:\n", ""))
        self.assertIn(checks.split("\njobs:\n")[1], evidence)
        self.assertEqual(evidence.count("  pull_request:\n"), 1)
        for job in ("baseline", "compare", "test"):
            self.assertEqual(evidence.count(f"\n  {job}:\n"), 1)
        self.sync("--apply", "--no-group-pr-checks")
        self.assertEqual(self.tree(), {**before, ACTION: (b"project owned", False)})

    def test_local_work_is_never_overwritten(self):
        self.sync("--apply")
        self.write("AGENTS.md", "contracts")
        self.write("CLAUDE.md", "mine")
        (self.repo / ".repo/scan").unlink()
        (self.repo / "mise-tasks/gate").chmod(0o644)
        before = self.tree()
        self.sync("--apply", code=1, error="Local edits or unmanaged files: CLAUDE.md\n")
        self.assertEqual(self.tree(), before)
        self.assertEqual(sorted(self.sync("--apply", "--adopt")), [".repo/scan", "CLAUDE.md", "mise-tasks/gate"])
        self.assertEqual(self.sync(), [])
        self.assertEqual((self.repo / "AGENTS.md").read_text(), "contracts")
        self.assertTrue(os.access(self.repo / "mise-tasks/gate", os.X_OK))

    def test_modes_and_line_endings_are_part_of_a_file(self):
        self.sync("--apply")
        before = self.tree()
        self.write(MANIFEST, before[MANIFEST][0].replace(b"\n", b"\r\n"))
        self.assertEqual(self.sync("--apply"), [MANIFEST])
        (self.repo / MANIFEST).chmod(0o755)
        (self.repo / "CLAUDE.md").chmod(0o654)
        self.assertEqual(self.sync("--apply"), ["CLAUDE.md", MANIFEST])
        self.assertEqual(self.tree(), before)
        self.assertEqual(self.ours("baseline", "check").returncode, 0)

    def test_an_upgrade_replaces_untouched_copies_only(self):
        self.sync("--apply")
        manifest = json.loads((self.repo / MANIFEST).read_text())
        self.write("CLAUDE.md", "last version")
        manifest["files"] |= {"CLAUDE.md": hashlib.sha256(b"last version").hexdigest(), "old/b": "0", "old/a": "0", "old/gone": "0"}
        self.write(MANIFEST, json.dumps(manifest))
        self.write("old/a", "")
        self.write("old/b", "")
        self.sync("--apply", code=1, error="Review retired baseline files and move or remove them: old/a, old/b\n")
        shutil.rmtree(self.repo / "old")
        self.assertEqual(self.sync("--apply"), ["CLAUDE.md", MANIFEST])
        self.assertEqual(self.sync(), [])

    def test_unsafe_places(self):
        self.sync("--apply")
        clean = self.root / "clean"
        shutil.copytree(self.repo, clean)
        for change, says in (
            (lambda: ((self.repo / ".repo").rename(self.repo / "moved"), (self.repo / ".repo").symlink_to("moved")), "Unsafe baseline manifest"),
            (lambda: ((self.repo / "mise-tasks").rename(self.repo / "moved"), (self.repo / "mise-tasks").symlink_to("moved")), "Unsafe destination mise-tasks/audit"),
            (lambda: ((self.repo / "CLAUDE.md").unlink(), (self.repo / "CLAUDE.md").mkdir()), "Unsafe destination CLAUDE.md"),
            (lambda: (shutil.rmtree(self.repo / "mise-tasks"), self.write("mise-tasks", "")), "Unsafe destination mise-tasks/audit"),
            (lambda: self.write(MANIFEST, '{"version": 2, "files": {"../x": "0"}}'), "Unsafe retired path ../x"),
            (lambda: self.write(MANIFEST, '{"version": 9}'), "This repository has a newer baseline. Update Gitruvius first"),
            (lambda: self.write(MANIFEST, '{"version": "x"}'), "Unreadable baseline manifest"), (lambda: self.write(MANIFEST, "{"), "Unreadable baseline manifest"),
            (lambda: self.write(MANIFEST, '{"group_pr_checks": 1}'), "Invalid group_pr_checks setting"),
        ):
            with self.subTest(says=says):
                change()
                before = self.tree()
                self.sync("--apply", "--adopt", code=1, error=says + "\n")
                self.assertEqual(self.tree(), before)
                shutil.rmtree(self.repo)
                shutil.copytree(clean, self.repo)

    def test_a_closed_folder_stops_the_sync_before_it_writes(self):
        self.sync("--apply")
        self.write("CLAUDE.md", "mine")
        (self.repo / "mise-tasks").chmod(0o600)
        self.addCleanup((self.repo / "mise-tasks").chmod, 0o755)
        self.sync("--apply", "--adopt", code=1, error="Unsafe destination mise-tasks/audit\n")
        self.assertEqual((self.repo / "CLAUDE.md").read_text(), "mine")

    def test_a_manifest_that_is_not_a_file(self):
        (self.repo / ".repo").mkdir()
        os.mkfifo(self.repo / MANIFEST)
        self.sync("--apply", code=1, error="Unsafe baseline manifest\n")

    def test_a_failed_write_keeps_the_original(self):
        self.sync("--apply")
        self.write("brain/decisions/README.md", "mine")
        (self.repo / "brain/decisions").chmod(0o555)
        self.addCleanup((self.repo / "brain/decisions").chmod, 0o755)
        before = self.tree()
        result = self.ours("baseline", "sync", "--from", str(SOURCE), "--apply", "--adopt")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot write brain/decisions/README.md", result.stderr)
        self.assertEqual(self.tree(), before)

    def test_templates(self):
        for args in ([], ["--apply", "extra"], ["--from"], ["--group-pr-checks", "--no-group-pr-checks"]):
            self.assertIn(self.ours("baseline", "sync", *args).returncode, (1, 2))
        self.assertEqual(self.ours("baseline", "sync").stderr, "Name the templates with --from DIRECTORY\n")
        source = self.root / "templates"
        self.sync(source=source, code=1, error=f"Cannot read the templates in {source}\n")
        (source / "__pycache__").mkdir(parents=True)
        (source / "__pycache__/x").touch()
        self.sync(source=source, code=1, error=f"There are no templates in {source}\n")
        (source / "a").write_text("a")
        self.assertEqual(self.sync(source=source, code=1), ["a", MANIFEST])
        self.write(ACTION, "")
        self.sync("--group-pr-checks", source=source, code=1, error="The templates have no workflows to group\n")
        for name in (CHECKS, EVIDENCE):
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            (source / name).write_text("on:\n")
        self.sync("--group-pr-checks", source=source, code=1, error="Unexpected baseline workflow layout\n")
        (source / "b").write_bytes(b"\xff")
        self.sync(source=source, code=1, error="Cannot read the template b\n")
        (source / "b").unlink()
        (source / "b").symlink_to("a")
        self.assertEqual(self.sync(source=source, code=1)[:2], [".github/workflows/baseline.yml", ".github/workflows/evidence.yml"])
        self.assertIn("b", self.sync(source=source, code=1))
        (source / "b").unlink()
        (source / "b").symlink_to("missing")
        self.sync(source=source, code=1, error="Unsafe template b\n")


class Audit(Managed):
    def setUp(self):
        super().setUp()
        self.fleet = self.root / "fleet"
        self.home = self.repo
        self.library = self.checkout("library")
        self.public = self.inventory("public", {"owner/library": {"node": "22"}})
        self.repo = self.home

    def checkout(self, name):
        self.repo = self.fleet / name
        self.repo.mkdir(parents=True)
        self.git("init", "-q")
        self.sync("--apply")
        self.write(".mise.toml", '[tools]\nnode = "22"\n')
        files = ", ".join(f"`{name}`" for name in sorted(self.tree()) if not name.endswith(".md"))
        found = self.ours("decisions", "new", "sample").stdout.strip()
        self.write(found, "\n\n".join(
            f"**{name}** {text}" for name, text in (
                ("Kind", "Rule"), ("Status", "active"), ("Who", "Ada"), ("When", "2027-01-02"), ("What", "Keep it."), ("Why", "It works."),
                ("Where", f"{files}."), ("Tests", "`.mise.toml`."), ("Evidence", "Seen."), ("Revisit", "Later."),
            )).join((f"# {re.search(r'DEC-[0-9]+-[0-9a-f]+', found).group()} Sample\n\n", "\n")))
        self.git("add", "-A")
        return self.repo

    def inventory(self, name, content):
        path = self.root / f"{name}.json"
        path.write_text(content if isinstance(content, str) else json.dumps(content))
        return str(path)

    def audit(self, *args, code=0, error=""):
        result = self.ours("audit", *args, "--from", str(SOURCE))
        self.assertEqual((result.returncode, result.stderr), (code, error), result.stdout)
        return result.stdout

    def local(self, *args, **options):
        return self.audit(self.public, *args, "--root", str(self.fleet), **options)

    def test_local_checkouts(self):
        self.assertEqual(self.local(), "owner/library OK\n")
        private = self.inventory("private", {"private": {"team/service": {"uv": "1", "node": "22"}, "team/absent": {}}})
        self.repo = self.checkout("service")
        self.write("CLAUDE.md", "mine")
        (self.repo / "mise-tasks/gate").chmod(0o644)
        self.write("source.py", "")
        self.git("add", "-A")
        out = self.local(private, code=1)
        self.assertEqual(out.splitlines()[0], "owner/library OK")
        self.assertEqual(out.splitlines()[1], "team/service CLAUDE.md, mise-tasks/gate, decision audit: 1 tracked files without a decision; source.py; Decision audit failed, uv expected 1, found None")
        self.assertRegex(out.splitlines()[2], "^team/absent unverified There is no checkout in ")
        (self.repo / "CLAUDE.md").unlink()
        (self.repo / "CLAUDE.md").symlink_to("AGENTS.md")
        self.write("AGENTS.md", "")
        self.assertIn("team/service unverified Unsafe path CLAUDE.md", self.local(private, code=1))

    def test_a_grouped_layout_needs_its_action(self):
        self.repo = self.library
        self.write(ACTION, "x")
        self.sync("--apply", "--group-pr-checks")
        self.git("add", "-A")
        record = next(self.repo.glob("brain/decisions/DEC-*.md"))
        record.write_text(record.read_text().replace("**Where** ", f"**Where** `{ACTION}`, "))
        self.assertEqual(self.local(), "owner/library OK\n")
        record.write_text(record.read_text().replace(f"`{ACTION}`, ", ""))
        self.git("rm", "-qf", ACTION)
        self.write(EVIDENCE, "modified")
        self.assertEqual(self.local(code=1), f"owner/library {EVIDENCE}, {ACTION}\n")
        self.write(MANIFEST, (self.repo / MANIFEST).read_text() + "\n")
        self.assertEqual(self.local(code=1), f"owner/library {EVIDENCE}, {MANIFEST}, {ACTION}\n")

    def test_templates_that_cannot_be_grouped(self):
        source = self.root / "templates"
        source.mkdir()
        (source / "a").write_text("a")
        for group, says in ((False, r"owner/library \.repo/baseline\.json, a\n"), (True, "owner/library unverified The templates have no workflows to group\n")):
            with self.subTest(group=group):
                self.repo = self.library
                self.write(MANIFEST, json.dumps({"group_pr_checks": group}))
                result = self.ours("audit", self.public, "--root", str(self.fleet), "--from", str(source))
                self.assertEqual(result.returncode, 1)
                self.assertRegex(result.stdout, says[:-2])

    def test_tool_pins(self):
        config = '[tools]\nnode = "22"\nrust = { version = "1.9", components = "x" }\n'
        for name, text, toolchain, says in (
            ("rust", config, None, "rust expected None, found 1.9, rust-toolchain expected None, found missing"),
            ("rust", config, '[toolchain]\nchannel = "1.8"\n', "rust expected None, found 1.9, rust-toolchain expected None, found 1.8"),
            ("list", '[tools]\nnode = ["22", "24"]\n', None, 'node expected 22, found ["22","24"]'),
            ("extra", '[tools]\nnode = "22"\nuv = "None"\n', None, "uv expected None, found None"),
            ("none", None, None, "missing .mise.toml"), ("empty", "", None, "unverified There are no tools in .mise.toml"),
            ("bad", "[", None, "unverified Unreadable tool versions"),
        ):
            with self.subTest(name=name, toolchain=toolchain):
                self.repo = self.library
                for path, content in ((".mise.toml", text), ("rust-toolchain.toml", toolchain)):
                    (self.repo / path).unlink(missing_ok=True)
                    if content is not None:
                        self.write(path, content)
                self.assertIn(says, self.local(code=1))

    def test_worktrees(self):
        shutil.copytree(self.library, self.fleet / "library.worktrees/feature/x")
        shutil.rmtree(self.library)
        self.assertEqual(self.local("--worktree", "feature/x"), "owner/library OK\n")
        for name in ("/x", "../x"):
            self.local("--worktree", name, code=1, error="--worktree needs a relative branch path\n")

    def test_inventories(self):
        remote = self.inventory("private", {"private": {"team/service": {}}})
        self.audit(self.public, remote, "--remote", code=1, error="Private inventories require --root\n")
        mapping, empty = "Expected owner/repository mapped to tool pins\n", "Expected a non-empty fleet inventory\n"
        for content, says in (
            ({"private": {}}, empty), ({}, empty), ([], empty), ({"private": {"other/library": {}}}, "Duplicate repository or local checkout in fleet inventories\n"),
            ({"owner/..": {}}, mapping), ({"owner": {}}, mapping), ({"owner/service": []}, mapping),
            ({"private": {"owner/service": {}}, "owner/project": {}}, "Keep private projects in a separate inventory\n"),
            ("{", f"{self.root}/other.json is not valid JSON\n"),
        ):
            with self.subTest(content=content):
                self.local(self.inventory("other", content), code=1, error=says)
        self.audit(self.public, code=1, error="Choose the checkouts with --root DIRECTORY or use --remote\n")
        self.assertEqual(self.ours("audit", self.public, "--remote").stderr, "Name the templates with --from DIRECTORY\n")
        for args in (["audit"], ["audit", self.public, "--remote", "--root", "x"]):
            self.assertEqual(self.ours(*args).returncode, 2)

    def test_remote(self):
        tools = self.root / "bin"
        tools.mkdir()
        for name in ("git", "kcov"):
            (tools / name).symlink_to(shutil.which(name))
        self.env["PATH"] = str(tools)
        (tools / "gh").write_text(f"""#!{sys.executable}
import json, pathlib, sys
if "missing" in sys.argv[2]:
    sys.exit("gh: Not Found (HTTP 404)")
print(json.dumps(json.loads(pathlib.Path({str(self.root / 'answers')!r}).read_text())[sys.argv[2]]))
""")
        (tools / "gh").chmod(0o755)
        self.repo = self.library
        tree = [dict(zip(("mode", "sha", "path"), (row.split()[0], row.split()[1], row.split("\t")[1]))) for row in self.git("ls-files", "-s").splitlines()]
        pins = self.git("rev-parse", ":.mise.toml")
        self.repo = self.home
        listing, blob = "repos/owner/library/git/trees/HEAD?recursive=1", f"repos/owner/library/git/blobs/{pins}"
        content = {"content": "W3Rvb2xzXQpub2Rl\nID0gIjIyIgo=\n"}

        manifest = self.library / MANIFEST
        recorded = f"repos/owner/library/git/blobs/{next(row['sha'] for row in tree if row['path'] == MANIFEST)}"

        def answers(rows, file=content, **extra):
            (self.root / "answers").write_text(json.dumps({
                listing: {"truncated": False, "tree": rows} | extra, blob: file, recorded: {"content": base64.b64encode(manifest.read_bytes()).decode()},
            }))

        answers(tree)
        self.assertEqual(self.audit(self.public, "--remote"), "owner/library OK\n")
        answers([{**row, "mode": "120000"} if row["path"] == "CLAUDE.md" else row for row in tree])
        self.assertEqual(self.audit(self.public, "--remote", code=1), "owner/library CLAUDE.md\n")
        answers([row for row in tree if row["path"] != ".mise.toml"])
        self.assertEqual(self.audit(self.public, "--remote", code=1), "owner/library missing .mise.toml\n")
        for rows, file, extra, says in ((tree, content, {"truncated": True}, "Incomplete default branch tree"),
                                        (tree, content, {"truncated": None}, "Incomplete default branch tree"), (None, content, {}, "gh gave an unreadable answer"),
                                        (tree, {"content": "*"}, {}, "gh gave an unreadable answer")):
            answers(rows, file, **extra)
            self.assertEqual(self.audit(self.public, "--remote", code=1), f"owner/library unverified {says}\n")
        both = self.inventory("both", {"a/same": {}, "b/missing": {}})
        self.assertIn("b/missing unverified gh failed: gh: Not Found", self.audit(both, "--remote", code=1))
