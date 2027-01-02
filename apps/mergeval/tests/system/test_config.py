import json

from bench import Bench
from world import WORK

LANE = "Arzaroth/Example@master"


class Config(Bench):
    def check(self, **changes):
        path = WORK / "checked.json"
        path.write_text(json.dumps(self.config | changes))
        done = self.program("check", path)
        self.assertEqual(done.stdout, "")
        return done.returncode, done.stderr

    def test_a_valid_policy_is_silent(self):
        self.assertEqual(self.check(), (0, ""))
        dotted = self.lane(repo="Arzaroth/demo.repo")
        other = self.lane(repo="Other/Example", repository_id=3, installation=4)
        self.assertEqual(self.check(lanes=[dotted]), (0, ""))
        self.assertEqual(
            self.check(
                lanes=[self.lane(), other], allowed_owners=["Arzaroth", "Other"]
            ),
            (0, ""),
        )
        hosted = self.lane(
            ocr="hosted", statuses={"OCR / review": "x", "OCR / baseline": "x"}
        )
        self.assertEqual(
            self.check(lanes=[hosted], previews={LANE: "a" * 40}, journal_mib=65536),
            (0, ""),
        )

    def test_a_wrong_command_is_explained(self):
        for line in (
            [],
            ["unknown"],
            ["queue"],
            ["queue", LANE, "more"],
            ["cancel", LANE, "x"],
            ["inspect", LANE, 1],
            ["enqueue", LANE, 1, "a" * 40],
            ["enqueue", LANE, 1, "a" * 40, "--review", "x", "--attempts", "x"],
            ["queue", LANE, "--review", "x"],
            ["--review", "x", "queue", LANE],
            ["replay"],
            ["replay", "--engine"],
            ["replay", "--engine", "--help"],
            ["health"],
            ["compare", "x", "--engine", "x"],
            ["backup", "x"],
            ["compare", "x"],
            ["check"],
            ["serve", "x", "y"],
            ["enqueue", LANE, 1, "a" * 40]
            + ["--review", "x", "--attempts", 1, "--attest", "--socket"],
        ):
            with self.subTest(line):
                done = self.program(*line)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertIn("usage: mergeval", done.stderr)

    def test_help_is_an_answer(self):
        for line in (["--help"], ["queue", "-h"]):
            with self.subTest(line):
                done = self.program(*line)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertIn("usage: mergeval", done.stdout)

    def test_missing_files_and_services_are_reported(self):
        broken = WORK / "broken.json"
        broken.write_text("{")
        for line in (
            ["check", WORK / "missing.json"],
            ["check", broken],
            ["serve", WORK / "missing.json"],
            ["queue", LANE],
            ["health", WORK / "missing"],
            ["backup", WORK / "missing", WORK / "copy"],
        ):
            with self.subTest(line):
                done = self.program(*line)
                self.assertEqual((done.returncode, done.stdout), (1, ""))
                self.assertNotEqual(done.stderr, "")

    def test_every_unsafe_policy_is_refused(self):
        lanes = {
            "Invalid repository": [
                dict(repo="../Example"),
                dict(repo="/Example"),
                dict(repo="Arzaroth/demo/other"),
                dict(repo="Arzaroth/.."),
                dict(repo="not.a.user/demo"),
            ],
            "Invalid target": [
                dict(branch=""),
                dict(branch="-x"),
                dict(branch="a..b"),
                dict(branch="a b"),
            ],
            "Expected full commit SHA": [
                dict(workflow_blob="short"),
                dict(workflow_blob="F" * 40),
            ],
            "Missing operators": [dict(operators=[]), dict(operators=[""])],
            "Malformed integration data": [
                dict(operators="root"),
                dict(live="false"),
                dict(approvals=-1),
            ],
            "Pin repository, installation and check App IDs": [
                dict(checks={}),
                dict(repository_id=0),
            ],
            "Invalid check": [dict(checks={"test": 0})],
            "Invalid status": [dict(statuses={"x": ""})],
            "Invalid merge policy": [dict(method="rebase")],
            "Invalid OCR policy": [dict(ocr="none")],
            "Pin both hosted OCR checks": [dict(ocr="hosted")],
            "Live policy requires a verified dry run": [
                dict(live=True),
                dict(verified_run=5),
            ],
            "Owner outside rollout": [dict(repo="Somewhere/Else")],
            "Owners must be set globally": [dict(allowed_owners=["Arzaroth"])],
        }
        for reason, changes in lanes.items():
            for change in changes:
                with self.subTest(change):
                    code, error = self.check(lanes=[self.lane(**change)])
                    self.assertEqual(code, 1)
                    self.assertIn(reason, error)
        tops = {
            "Duplicate lane": [dict(lanes=[self.lane(), self.lane()])],
            "Missing lanes or App ID": [dict(lanes=[]), dict(app=0)],
            "Invalid runner limits": [
                dict(slots=0),
                dict(slots=65),
                dict(slots=1, reserved=2),
                dict(slots="4"),
                dict(slots=True),
            ],
            "Invalid webhook port": [
                dict(webhook_port=80),
                dict(webhook_port=65536),
                dict(webhook_port="x"),
            ],
            "Invalid journal size": [
                dict(journal_mib=-1),
                dict(journal_mib=65537),
                dict(journal_mib=True),
            ],
            "Invalid preview pin": [
                dict(previews={"Arzaroth/Other@master": "a" * 40}),
                dict(previews=[]),
                dict(previews=None),
            ],
            "Expected full commit SHA": [dict(previews={LANE: "x"})],
            "Owner outside rollout": [
                dict(allowed_owners=owners)
                for owners in ([], ["Other"], ["Arzaroth", ""], ["*"])
            ],
        }
        for reason, changes in tops.items():
            for change in changes:
                with self.subTest(change):
                    code, error = self.check(**change)
                    self.assertEqual(code, 1)
                    self.assertIn(reason, error)
        for change in (
            dict(allowed_owners="Arzaroth"),
            dict(allowed_owners=[1]),
            dict(allowed_owners=None),
            dict(lanes=7),
        ):
            with self.subTest(change):
                self.assertEqual(self.check(**change)[0], 1)
