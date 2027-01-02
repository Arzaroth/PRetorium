import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import rollout


class Rewriting(unittest.TestCase):
    def test_pages_name_what_runs_in_place_of_a_script(self):
        for before, after in {
            "Run `python3 -B .repo/evidence.py compare`.": "Run `gitruvius evidence compare`.",
            "Run `python3 .repo/brain.py --base X` and `.repo/scan`.": "Run `gitruvius brain check --base X` and `mise-tasks/scan`.",
            "See [checks](../../.repo/stack.py).": "See [checks](../../mise-tasks/check).",
            "`.repo/reviewers.py` validates the file from `mise-tasks/check` and compares the branch from `mise-tasks/gate`. Done.": "`mise-tasks/check` validates the file and `mise-tasks/gate` compares the branch. Done.",
            "`.repo/reviewers.json`, `.repo/scanner`, `.repo/scan.md` and my/.repo/other.py stay.": None,
        }.items():
            with self.subTest(before):
                self.assertEqual(rollout.rewrite(before), after or before)

    def test_a_record_names_each_file_once(self):
        for before, after in {
            "**Where** `.repo/brain.py#check` `.repo/stack.py` `AGENTS.md`": "**Where** `mise-tasks/check`, `AGENTS.md`",
            "**Where** `.repo/brain.py`, `.repo/stack.py` and `AGENTS.md`.": "**Where** `mise-tasks/check`, `AGENTS.md`",
            "**Where** `.repo/brain.py` holds the rule.": "**Where** `mise-tasks/check` holds the rule.",
            "**Where** `b` `a` `b`": None,
        }.items():
            with self.subTest(before):
                self.assertEqual(rollout.rewrite(before), after or before)

    def test_shell_lists_lose_the_scripts(self):
        for before, after in {
            "shellcheck .repo/{lint,scan,test} mise-tasks/{audit,gate}": "shellcheck .repo/{lint,test} mise-tasks/{audit,gate,scan}",
            "shellcheck .repo/{lint,scan} x": "shellcheck .repo/lint x",
            "ruff .repo/{scenario,stack}.py": "ruff .repo/scenario.py",
            "ruff .repo/{brain,stack}.py tests": "ruff tests",
            ".repo/{lint,test} mise-tasks/{audit}": None,
        }.items():
            with self.subTest(before):
                self.assertEqual(rollout.relist(before), after or before)

    def test_only_active_records_change(self):
        self.assertTrue(rollout.active("**Status** active") and rollout.active("no status"))
        self.assertFalse(rollout.active("**Status** superseded"))


class Mentions(unittest.TestCase):
    def test_reviewed_files_are_set_aside_and_come_back(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (root / "kit/releases/gitruvius-v0.1.0").mkdir(parents=True)
        (root / "kit/releases/gitruvius-v0.1.0/gitruvius").touch()
        project = rollout.Project("owner/name", root / "source", root / "out", root / "kit", root / "adaptations", os.environ)
        for name in ("docs/old/a.txt", "docs/b.txt", "src/c.txt"):
            (project.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (project.repo / name).write_text(name)
        project.git("init", "-q")
        project.git("add", "-A")
        self.assertEqual(project.mentions(), [])
        (root / "adaptations").mkdir()
        (root / "adaptations/owner-name.mentions").write_text("docs\n")
        names = project.mentions()
        self.assertEqual(names, ["docs/b.txt", "docs/old/a.txt"])
        with self.assertRaises(rollout.Refused), project.without(names):
            self.assertEqual(project.git("status", "--short", "--porcelain").count("AD "), 2)
            raise rollout.Refused
        self.assertEqual([(project.repo / name).read_text() for name in names], names)
        (project.repo / names[0]).unlink()
        self.assertEqual(project.mentions(), names[1:])


class Refusals(unittest.TestCase):
    def test_a_project_without_the_scripts_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "kit/releases/gitruvius-v0.1.0").mkdir(parents=True)
            (root / "kit/releases/gitruvius-v0.1.0/gitruvius").touch()
            checkout = root / "work/plain"
            checkout.mkdir(parents=True)
            git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]
            subprocess.run([*git, "init", "-q", "-b", "main"], cwd=checkout, check=True)
            subprocess.run([*git, "remote", "add", "origin", "git@example.invalid:Owner/plain.git"], cwd=checkout, check=True)
            subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "one"], cwd=checkout, check=True)
            subprocess.run([*git, "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=checkout, check=True)
            subprocess.run([*git, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"], cwd=checkout, check=True)
            (root / "list.json").write_text(json.dumps({"private": {"owner/plain": {}, "owner/gone": {}, "other/plain": {}}}))
            plain, gone, other = rollout.rollout(root / "kit", root / "out", root / "work", [root / "list.json"])
            self.assertEqual((plain["result"], plain["why"]), ("refused", "This project does not have the copied scripts"))
            self.assertEqual(gone["result"], "refused")
            self.assertIn("another project", other["why"])
            self.assertEqual(json.loads((root / "out/report.json").read_text()), [plain, gone, other])
            self.assertEqual(os.listdir(root / "out"), ["report.json"])
            with self.assertRaisesRegex(SystemExit, "empty or name a project twice"):
                rollout.rollout(root / "kit", root / "twice", root / "work", [root / "list.json"] * 2)


if __name__ == "__main__":
    unittest.main()
