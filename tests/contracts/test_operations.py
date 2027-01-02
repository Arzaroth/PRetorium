import unittest

from operations import load

AUTHORITY = {"read", "local", "execute", "forge", "admin"}


class Commands(unittest.TestCase):
    def test_every_frozen_command_has_one_destination(self):
        surface = load("observed")["surface"]
        commands = load("commands")
        manual = {"evidence.py": ["scope", "compare"]}
        frozen = set()
        for name, found in surface.items():
            if name in commands["libraries"]:
                self.assertIsNone(found)
                continue
            choices = next(
                (o["choices"] for o in (found or {}).get("options", []) if o["name"] == "action"),
                None,
            )
            subcommands = (
                (found or {}).get("commands")
                or choices
                or manual.get(name.rsplit("/", 1)[-1])
                or [None]
            )
            frozen |= {(name, sub) for sub in subcommands}
        rows = commands["commands"]
        self.assertEqual({(r["helper"], r.get("subcommand")) for r in rows}, frozen)
        self.assertEqual(len(rows), len(frozen))
        self.assertEqual(len({r["command"] for r in rows}), len(rows))
        self.assertEqual(len(surface), 18)

    def test_every_command_states_its_authority_and_failures(self):
        for row in load("commands")["commands"]:
            with self.subTest(row["command"]):
                self.assertIn(row["authority"], AUTHORITY)
                self.assertTrue(row["exits"])
                self.assertEqual(row["authority"] == "execute", row["command"] in {"evidence compare", "security scan"})


class Cases(unittest.TestCase):
    def test_frozen_behaviour_matches_the_recorded_steps(self):
        contract = load("cases")["cases"]
        observed = load("observed")["cases"]
        self.assertEqual([case["id"] for case in contract], list(observed))
        commands = load("commands")["commands"]
        allowed = {}
        for row in commands:
            allowed.setdefault(row["helper"], set()).add(row["authority"])
        for case in contract:
            with self.subTest(case["id"]):
                for step, seen in zip(case["steps"], observed[case["id"]], strict=True):
                    self.assertEqual(step["exit"], seen["exit"])
                    self.assertEqual(step["writes"], seen["writes"])
                    self.assertEqual(step.get("changes", False), seen["changes"])
                    if step["writes"]:
                        self.assertTrue(allowed[step["helper"]] & {"forge", "admin"})
                self.assertEqual("expect" in case, "difference" in case)
                if "expect" in case:
                    frozen = [
                        {key: seen[key] for key in expect}
                        for expect, seen in zip(case["expect"], observed[case["id"]], strict=True)
                    ]
                    self.assertNotEqual(case["expect"], frozen)


class Baseline(unittest.TestCase):
    def test_the_manifest_draft_is_coherent(self):
        manifest = load("baseline")["manifest"]
        self.assertEqual(set(manifest["tools"]), {"gitruvius", "tarsci"})
        self.assertLessEqual(set(manifest["executable"]), set(manifest["files"]) | set(manifest["retired"]))
        self.assertFalse(set(manifest["retired"]) & set(manifest["files"]))

    def test_refusals_and_failures_write_nothing(self):
        for case in load("baseline")["cases"]:
            with self.subTest(case["id"]):
                expect = case["expect"]
                if expect["result"] in {"refused", "failed", "checked", "reported"}:
                    self.assertFalse(expect["writes"])
                else:
                    self.assertTrue(expect["writes"])


if __name__ == "__main__":
    unittest.main()
