import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".repo"))
import scenario


class Comparison(unittest.TestCase):
    def affected(self, change):
        """Apply a change to a small repository and ask which programs it touches."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            git = ["git", "-C", temp, "-c", "user.name=T", "-c", "user.email=t@example.invalid"]
            subprocess.run([*git, "init", "--quiet"], check=True)
            for name in ("socrates/src/a.blood", "mergeval/engine/b.blood", "other/c.md"):
                path = root / "apps" / name
                path.parent.mkdir(parents=True)
                path.write_text(f"{name}\n" * 20)
            for step in (lambda: None, lambda: change(root / "apps")):
                step()
                subprocess.run([*git, "add", "-A"], check=True)
                subprocess.run([*git, "commit", "--quiet", "--no-gpg-sign", "-m", "step"], check=True)
            here = os.getcwd()
            os.chdir(temp)
            try:
                with mock.patch.dict(os.environ, BASE="HEAD~1", HEAD="HEAD"):
                    return scenario.affected()
            finally:
                os.chdir(here)

    def test_only_touched_programs_are_measured(self):
        for app, name in (("socrates", "src/a.blood"), ("mergeval", "engine/b.blood")):
            with self.subTest(app):
                found = self.affected(lambda apps: (apps / app / name).write_text("new\n"))
                self.assertEqual(found, [f"apps/{app}"])

    def test_a_shared_library_measures_the_programs_that_use_it(self):
        def change(apps):
            (apps.parent / "libs/review").mkdir(parents=True)
            (apps.parent / "libs/review/reader.blood").write_text("new\n")

        self.assertEqual(self.affected(change), ["apps/mergeval"])

    def test_a_file_moved_out_of_a_program_still_counts(self):
        def change(apps):
            (apps / "mergeval/engine/b.blood").rename(apps / "other/b.blood")
            (apps / "socrates/src/a.blood").write_text("new\n")

        self.assertEqual(self.affected(change), ["apps/socrates", "apps/mergeval"])

    def test_a_change_elsewhere_measures_everything(self):
        self.assertEqual(self.affected(lambda apps: (apps / "other/c.md").write_text("new\n")), list(scenario.INPUTS))

    def test_a_missing_program_is_reported_whichever_side_lacks_it(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            mock.patch.object(scenario, "affected", return_value=["apps/mergeval"]),
            mock.patch.object(scenario, "mergeval", return_value="true"),
            mock.patch.object(scenario, "ABSENT", []),
            mock.patch.object(scenario, "WORKLOAD", ""),
        ):
            base, head = Path(temp, "base"), Path(temp, "head")
            base.mkdir()
            (head / "apps/mergeval").mkdir(parents=True)
            scenario.prepare(base)
            command = scenario.prepare(head)
            self.assertIn("missing from base", scenario.WORKLOAD)
            self.assertEqual(subprocess.run(command, cwd=head).returncode, 0)


if __name__ == "__main__":
    unittest.main()
