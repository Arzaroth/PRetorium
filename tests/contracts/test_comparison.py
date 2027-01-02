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
    def affected(self, *changed):
        listing = "".join(name + "\0" for name in changed)
        with (
            mock.patch.dict(os.environ, BASE="base", HEAD="head"),
            mock.patch.object(subprocess, "check_output", return_value=listing),
        ):
            return scenario.affected()

    def test_only_touched_programs_are_measured(self):
        socrates, mergeval = "apps/socrates", "apps/mergeval"
        self.assertEqual(self.affected(f"{socrates}/src/main.blood"), [socrates])
        self.assertEqual(self.affected(f"{mergeval}/engine/main.blood"), [mergeval])
        both = self.affected(f"{mergeval}/mergeval/queue.py", f"{socrates}/package.lock")
        self.assertEqual(both, [socrates, mergeval])

    def test_a_change_to_the_workload_measures_everything(self):
        self.assertEqual(self.affected(".repo/scenario.py"), list(scenario.INPUTS))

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
