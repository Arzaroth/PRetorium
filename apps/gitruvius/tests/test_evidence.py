import importlib.util

from test_gitruvius import ROOT
from test_forge import Forge

SPEC = importlib.util.spec_from_file_location("contract", ROOT / "tests/contracts/review.py")
contract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(contract)
FIXTURES = contract.load("evidence")
VALUES, NAMES = FIXTURES["values"], FIXTURES["reviewer_names"]
HEAD, PREVIOUS, PUBLISHER = (VALUES[key] for key in ("$HEAD", "$PREVIOUS", "$PUBLISHER"))
REPO = "repos/example-owner/example"
TIP = "d" * 40


def rest(row):
    return {"context": "OCR / review", "state": row["state"], "description": row["description"], "creator": {"login": row["creator"]}}


class Prepared(Forge):
    """Answers what GitHub would for a shared review case."""

    def prepare(self, case):
        head = case.get("head_after_read", HEAD)
        target = case.get("target", {"merge_base": VALUES["$BASE"]})
        self.request = {"head": {"sha": head}, "base": {"sha": TIP, "repo": {"id": 1, "name": "example"}}}
        self.answers = {
            f"{REPO}/pulls/1": self.request,
            f"{REPO}/pulls/1/commits?per_page=100": [{"sha": sha} for sha in ("9" * 40, PREVIOUS, head)],
            f"{REPO}/commits/{head}/statuses?per_page=100": [{"context": "OCR / baseline"}, *(rest(row) for row in case["statuses"] if row["commit"] == head)],
            f"{REPO}/commits/{PREVIOUS}/statuses?per_page=100": [
                rest({"creator": PUBLISHER, "state": "success", "description": "No findings reported · 3 reviewed · 1 excluded · 0 findings"}
                     if run["outcome"] == "published" else {"creator": PUBLISHER, "state": "error", "description": "Failed"})
                for run in case["executions"] if run["commit"] == PREVIOUS
            ],
            f"{REPO}/issues/1/comments?per_page=100": [{"user": {"login": row["author"]}, "body": row["body"]} for row in case["comments"]],
            f"{REPO}/compare/{TIP}...{head}?per_page=1": {"merge_base_commit": {"sha": target["merge_base"]}},
            f"{REPO}/compare/{VALUES['$BASE']}...{target['merge_base']}?per_page=1": {"status": target.get("relation")},
        }
        return head


class Evidence(Prepared):
    def evidence(self, *args, **options):
        return self.ask("review", "evidence", "1", "--repo", "github.com/example-owner/example", "--publisher", PUBLISHER, *args, **options)

    def check(self, part):
        for case in list(contract.evidence(NAMES[part % 2]))[part::4]:
            with self.subTest(case["id"]):
                head, expect = self.prepare(case), case["expect"]
                if not expect["recognized"]:
                    skipped = expect["reason"] == "skipped"
                    said = "skipped" if skipped else f"incomplete\nreason={expect['reason']}"
                    self.assertEqual(self.evidence(code=3 if skipped else 2), f"head={head}\nresult={said}\n")
                    continue
                found = expect["outcome"] == "findings"
                out = self.evidence(code=int(found))
                start = f"\nfrom={PREVIOUS[:12]}" if expect["scope"] == "delta" else ""
                self.assertTrue(out.startswith(f"head={head}\nresult={'findings' if found else 'clear'}\nscope={expect['scope']}{start}"), out)

    def test_fixtures_one(self):
        self.check(0)

    def test_fixtures_two(self):
        self.check(1)

    def test_fixtures_three(self):
        self.check(2)

    def test_fixtures_four(self):
        self.check(3)

    def test_both_published_names(self):
        for name in NAMES:
            self.prepare(next(contract.evidence(name)))
            self.answers |= {key.replace("example-owner/example", "Example-Owner/Example"): value for key, value in self.answers.items()}
            self.assertIn("result=clear", self.ask("review", "evidence", "1", "--repo", "github.com/Example-Owner/Example", "--publisher", PUBLISHER))
            self.assertEqual(self.evidence(), f"head={HEAD}\nresult=clear\nscope=full\nfiles=3\nfindings=0\n")

    def test_what_changes_under_the_reader(self):
        cases = {case["id"]: case for case in contract.evidence(NAMES[0])}
        self.prepare(cases["full-review"])
        for change in ({"head": {"sha": TIP}}, {"base": self.request["base"] | {"sha": PREVIOUS}}):
            self.answers[f"{REPO}/pulls/1"] = {"turns": [{"ok": self.request}, {"ok": self.request | change}]}
            self.assertEqual(self.evidence(code=2), f"head={HEAD}\nresult=incomplete\nreason=moved\n")
        self.prepare(cases["delta-review"])
        self.answers[f"{REPO}/pulls/1/commits?per_page=100"] = [{"sha": HEAD}]
        self.assertEqual(self.evidence(code=2), f"head={HEAD}\nresult=incomplete\nreason=uncovered-range\n")

    def test_refusals(self):
        self.answers = {f"{REPO}/pulls/1": {}}
        self.evidence(code=1, error="gh gave an unreadable answer")
        args = ["--repo", "github.com/example-owner/example"]
        for number in ("x", "0"):
            self.ask("review", "evidence", number, *args, "--publisher", "x", code=64, error=f"{number} is not a PR number")
        self.ask("review", "evidence", "1", *args, code=64, error="Name the account that posts the reviews with --publisher")
        self.ask("review", "evidence", "1", "--repo", "gitlab.com/a/b", "--publisher", "x", code=1, error="Hosted reviews exist on GitHub only")

    def test_the_reader_is_the_shared_one(self):
        self.assertEqual((ROOT / "apps/gitruvius/src/reader.blood").read_bytes(), (ROOT / "libs/review/reader.blood").read_bytes())
