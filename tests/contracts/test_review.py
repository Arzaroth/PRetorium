import unittest

from review import ROOT, attempts, disagreements, evidence, load

NAMES = load("evidence")["reviewer_names"]


class Labels(unittest.TestCase):
    def test_labels_follow_the_execution_record(self):
        limit = load("attempts")["limit"]
        for case in evidence(NAMES[0]):
            with self.subTest(case["id"]):
                expect = case["expect"]
                runs = {run["id"]: run for run in case["executions"]}
                self.assertEqual(expect["attempts_used"], len(runs))
                self.assertEqual(expect["attempts_left"], limit - len(runs))
                self.assertEqual(expect["eligible"], expect["recognized"])
                if not expect["recognized"]:
                    self.assertTrue(expect["reason"])
                    continue
                published = [r for r in runs.values() if r["outcome"] == "published"]
                start, head = expect["range"]
                if expect["outcome"] == "empty":
                    self.assertEqual([(r["scope"], r["commit"]) for r in published], [("full", start)])
                    continue
                self.assertIn(
                    (expect["scope"], start, head),
                    [(r["scope"], r.get("start"), r["commit"]) for r in published],
                )
                if expect["scope"] == "delta":
                    full = [r["commit"] for r in published if r["scope"] == "full"]
                    self.assertIn(start, full)

    def test_attempts_stay_within_the_limit(self):
        for case in attempts():
            with self.subTest(case["id"]):
                expect = case["expect"]
                used = expect["attempts_used"]
                self.assertEqual(used + expect["attempts_left"], load("attempts")["limit"])
                if used == load("attempts")["limit"]:
                    self.assertEqual(expect["next"], "none")
                self.assertEqual("start" in expect, expect["next"] == "delta")


class Observations(unittest.TestCase):
    def test_every_case_was_replayed(self):
        observed = load("observed")
        self.assertEqual(list(observed["evidence"]), NAMES)
        for name in NAMES:
            ids = [case["id"] for case in evidence(name)]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual(list(observed["evidence"][name]), ids)
        self.assertEqual(list(observed["attempts"]), [c["id"] for c in attempts()])

    def test_every_difference_is_explained(self):
        explained = [
            (entry["program"], case, name)
            for entry in load("differences")
            for case in entry["cases"]
            for name in entry["reviewer_names"]
        ]
        self.assertEqual(len(explained), len(set(explained)))
        self.assertEqual(set(explained), disagreements(load("observed")))

    def test_pins_match_the_source_ledger(self):
        ledger = (ROOT / "brain/migration.md").read_text()
        for source in load("sources").values():
            self.assertIn(f"{source['url']}/tree/{source['commit']}", ledger)


if __name__ == "__main__":
    unittest.main()
