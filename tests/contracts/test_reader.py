import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from review import ROOT, evidence, load

KCOV = shutil.which("kcov")


def status(row):
    return {key: row[key] for key in ("creator", "state", "description")}


def request(case):
    """Give the reader what a forge would return for one labelled case."""
    subject = load("evidence")["subject"]
    publisher = load("evidence")["values"]["$PUBLISHER"]
    head = case.get("head_after_read", subject["head"])
    earlier = [run for run in case["executions"] if run["commit"] != head]
    ancestor = [
        {
            "creator": publisher,
            "state": "success" if run["outcome"] == "published" else "error",
            "description": "No findings reported · 3 reviewed · 1 excluded · 0 findings"
            if run["outcome"] == "published"
            else "Not reviewed · The model backend did not respond",
        }
        for run in earlier
    ]
    return {
        "subject": {
            "forge": subject["forge"],
            "repository_id": subject["repository_id"],
            "repository": subject["repository"].split("/")[1],
            "number": subject["pull_request"],
            "head": head,
            "publisher": publisher,
        },
        "statuses": [status(row) for row in case["statuses"] if row["commit"] == head],
        "comments": case["comments"],
        "ancestor": ancestor,
    }


def label(case):
    expect = case["expect"]
    recorded = " from " + load("evidence")["subject"]["base"] if case["id"].startswith("record-") else ""
    if expect.get("reason") == "uncovered-base":
        return "full 0" + recorded
    if not expect["recognized"]:
        return expect["reason"]
    count = int(case["statuses"][0]["description"].split(" · ")[3].split()[0])
    if expect["scope"] == "delta":
        start = expect["range"][0]
        return f"delta {count} {start if recorded else start[:12]}{recorded}"
    return f"full {count}{recorded}"


class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.program = Path(cls.work.name) / "reader"
        build = ["blood", "build", "reader.main", "--dev", "--symbols", "-o", cls.program]
        subprocess.run(build, cwd=ROOT, check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        report = json.loads((Path(cls.work.name) / "coverage/reader/coverage.json").read_text())
        lines = {Path(row["file"]).name: row["percent_covered"] for row in report["files"]}
        print("Review library line coverage", lines)
        if not lines or min(map(float, lines.values())) < 98:
            raise AssertionError("The review library needs 98% line coverage")

    def read(self, requests):
        lines = "\n".join(json.dumps(row) for row in requests)
        trace = Path(self.work.name) / "coverage"
        command = [KCOV, f"--include-path={ROOT / 'libs/review'}", trace, self.program]
        result = subprocess.run(command, input=lines, capture_output=True, text=True, check=True)
        return result.stdout.splitlines()

    def case(self, name):
        return request(next(c for c in evidence("sOCRates") if c["id"] == name))

    def test_every_case_gets_its_label_under_both_names(self):
        for name in load("evidence")["reviewer_names"]:
            cases = list(evidence(name))
            for case, answer in zip(cases, self.read(map(request, cases)), strict=True):
                with self.subTest(case["id"], reviewer=name):
                    self.assertEqual(answer, label(case))

    def test_a_damaged_report_is_never_accepted(self):
        damaged = []
        for name in ("full-review-findings", "delta-review-findings"):
            original = self.case(name)
            lines = original["comments"][0]["body"].split("\n\n")[:5]
            for number, line in enumerate(lines):
                for changed in ([], [line + "x"], [" " + line], [line.replace("1", "x")]):
                    if changed == [line]:
                        continue
                    body = "\n\n".join(lines[:number] + changed + lines[number + 1 :])
                    comment = original["comments"][0] | {"body": body}
                    damaged.append(original | {"comments": [comment]})
        for row, answer in zip(damaged, self.read(damaged), strict=True):
            with self.subTest(row["comments"][0]["body"]):
                self.assertNotRegex(answer, "^(full|delta) ")

    def test_numbers_and_title_have_to_agree(self):
        original = self.case("full-review-findings")
        body = original["comments"][0]["body"]
        count = int(original["statuses"][0]["description"].split(" · ")[3].split()[0])
        line = next(row for row in body.split("\n\n") if " recurring · " in row)
        rows = []
        for fresh, recurring in ((count, 1), (count - 1, 0), (count + 1, 0)):
            changed = f"{fresh} new · {recurring} recurring · 0 no longer reported"
            rows.append(original | {"comments": [original["comments"][0] | {"body": body.replace(line, changed)}]})
        for name, title in (("full-review-findings", "No findings reported"), ("full-review", "Findings to review")):
            case = self.case(name)
            old = case["statuses"][0]["description"].split(" · ")[0]
            status = case["statuses"][0]
            status = status | {"description": status["description"].replace(old, title)}
            comment = case["comments"][0] | {"body": case["comments"][0]["body"].replace(old, title)}
            rows.append(case | {"statuses": [status], "comments": [comment]})
        self.assertEqual(self.read(rows), ["conflicting"] * len(rows))

    def test_two_ranges_for_one_commit_conflict(self):
        original = self.case("delta-review")
        comment = original["comments"][0]
        start = comment["body"].split("· ")[1].split("..")[0]
        other = comment | {"body": comment["body"].replace(start, "0" * 12, 1)}
        self.assertEqual(self.read([original | {"comments": [comment, other]}]), ["conflicting"])

    def test_a_damaged_record_is_never_accepted(self):
        original = self.case("record-delta")
        body = original["comments"][0]["body"]
        changes = [
            ("[[", "["),
            ('"version":1', '"version":2'),
            ('"files":3', '"files":"3"'),
            (',"findings":0', ""),
            ('"head":"a', '"head":"b'),
            ('"pull":1', '"pull":2'),
            ('"attempt":2', '"attempt":1'),
            ("<!-- ocr-record", " <!-- ocr-record"),
            ("<!-- ocr-record", "    <!-- ocr-record"),
            ("\n\n<!-- ocr-record", "<!-- ocr-record"),
            (f'{"b" * 40}', "b" * 12),
            (f'{"b" * 40}', "B" * 40),
            ("} -->", "}"),
            ("} -->", "} --> "),
            (body[body.index("<!-- ocr-record") :], "<!-- ocr-record-v1 -->"),
            (body[body.index("<!-- ocr-record") :], "<!-- ocr-record-v1 {} -->"),
        ]
        bodies = [body.replace(old, new) for old, new in changes]
        self.assertNotIn(body, bodies)
        rows = [original | {"comments": [original["comments"][0] | {"body": text}]} for text in bodies]
        for (_, change), answer in zip(changes, self.read(rows), strict=True):
            with self.subTest(change):
                self.assertNotRegex(answer, "^(full|delta) ")

    def test_a_finding_can_quote_a_record(self):
        original = self.case("record-full")
        body = original["comments"][0]["body"]
        line = body[body.index("<!-- ocr-record") :]
        quoted = f"<details><summary>Findings outside inline comments</summary>\n\n    {line}\n\n</details>\n\n{line}"
        row = original | {"comments": [original["comments"][0] | {"body": body.replace(line, quoted)}]}
        self.assertEqual(self.read([row]), [f"full 0 from {'b' * 40}"])

    def test_other_comments_change_nothing(self):
        original = self.case("full-review")
        talk = [{"author": "example-contributor", "body": body} for body in ("", "\n", "Thanks!")]
        note = {"author": original["subject"]["publisher"], "body": "<!-- ocr-artifact-v1 example 1 -->"}
        copied = original["comments"][0] | {"author": "example-contributor"}
        rows = [original | {"comments": [*talk, note, copied, *original["comments"], *talk]}]
        self.assertEqual(self.read(rows), ["full 0"])

    def test_an_empty_follow_up_has_to_be_complete_too(self):
        for name in ("follow-up-without-supported-files", "follow-up-without-supported-files-unspent"):
            original = self.case(name)
            lines = original["comments"][0]["body"].split("\n\n")[:5]
            damaged = [lines[:number] + [line + "x"] + lines[number + 1 :] for number, line in enumerate(lines)]
            bodies = ["\n\n".join(rows) for rows in [*damaged, lines[:4], lines[:1]]]
            rows = [original | {"comments": [original["comments"][0] | {"body": body}]} for body in bodies]
            for number, answer in enumerate(self.read(rows)):
                with self.subTest(name, number=number):
                    self.assertNotRegex(answer, "^(full|delta) ")

    def test_a_delta_needs_a_full_review_of_its_first_commit(self):
        original = self.case("delta-review")
        genuine = original["ancestor"][0]
        weak = [
            [],
            [genuine | {"creator": "example-contributor"}],
            [genuine | {"state": "pending"}, genuine],
            [genuine | {"description": "Skipped by the PR description"}],
            [genuine | {"description": "No supported files · 0 reviewed · 4 excluded · 0 findings"}],
            [genuine | {"description": "No new blockers in follow-up · 3 reviewed · 1 excluded · 0 findings"}],
        ]
        answers = self.read([original | {"ancestor": rows} for rows in weak])
        self.assertEqual(answers, ["uncovered-range"] * len(weak))

    def test_a_status_has_to_state_its_counts(self):
        original = self.case("full-review")
        newest = original["statuses"][0]
        rows = [
            original | {"statuses": [newest | {"description": text}]}
            for text in (
                "No findings reported",
                "No findings reported · many reviewed · 1 excluded · 0 findings",
                "No findings reported · 03 reviewed · 1 excluded · 0 findings",
                "No findings reported · 3 reviewed · 1 · 0 findings",
                "No findings reported · 3 reviewed · 1 excluded · none",
                "No findings reported · 3 reviewed · 1 excluded · 99999999999999999999 findings",
            )
        ]
        self.assertEqual(self.read(rows), ["incomplete"] * len(rows))

    def test_a_refusal_before_the_review_is_not_a_failure(self):
        original = self.case("execution-failed")
        rows = [
            original | {"statuses": [original["statuses"][0] | {"description": f"Not reviewed · {text}"}]}
            for text in (
                "About 847k tokens to review, limit 750k",
                "The branch was rebased or merged since the last review",
            )
        ]
        self.assertEqual(self.read(rows), ["refused"] * len(rows))


if __name__ == "__main__":
    unittest.main()
