import json
import subprocess
import sys
import unittest
from pathlib import Path

CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "evaluation"


def load(name):
    return json.loads((CONTRACT / f"{name}.json").read_text())["cases"]


def run(case, variant):
    code = "\n".join(["import os", *case[variant], *case["reproducer"]])
    command = [sys.executable, "-I", *case.get("flags", []), "-c", code]
    return subprocess.run(command, capture_output=True, text=True, timeout=30)


class Evaluation(unittest.TestCase):
    def test_the_reproducer_separates_each_defect_from_its_valid_twin(self):
        for case in load("defects"):
            with self.subTest(case["id"]):
                valid = run(case, "valid")
                self.assertEqual((valid.returncode, valid.stderr), (0, ""))
                defect = run(case, "defect")
                self.assertEqual(defect.returncode, 1)
                self.assertNotIn("Traceback", defect.stderr)
                self.assertTrue(defect.stderr.strip())

    def test_every_case_names_a_reachable_origin(self):
        for case in load("defects"):
            with self.subTest(case["id"]):
                origin = case["origin"]
                if not origin.startswith("https://github.com/Arzaroth/PRetorium/pull/"):
                    self.assertTrue((CONTRACT / origin).is_file())

    def test_friction_points_at_steps_of_the_trace(self):
        cases = load("friction")
        for case in cases:
            with self.subTest(case["id"]):
                self.assertLess(len(case["wasted"]), len(case["trace"]))
                self.assertLessEqual(set(case["wasted"]), set(range(1, len(case["trace"]) + 1)))
        self.assertTrue(any(not case["wasted"] for case in cases))

    def test_identifiers_are_unique(self):
        ids = [case["id"] for name in ("defects", "friction") for case in load(name)]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
