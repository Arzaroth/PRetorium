import time

from bench import Bench, until
from world import PREVIEW, reply

OTHER = "Arzaroth/Other@master"
LANE = "Arzaroth/Example@master"


class Capacity(Bench):
    def setUp(self):
        super().setUp()
        self.world.repository("Arzaroth/Other", 7, 2).open(1)
        self.config["lanes"].append(self.lane(repo="Arzaroth/Other", repository_id=7))
        self.config |= dict(slots=1, reserved=1)

    def test_a_cancelled_run_keeps_its_runner_until_it_ends(self):
        self.start()
        self.enqueue()
        run = until(lambda: self.world.dispatches)[0]["run"]
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.assertEqual(self.call("cancel", 1)["state"], "cancelled")
        self.enqueue(lane=OTHER)
        until(lambda: self.call("result", 2, lane=OTHER)["state"] == "queued")
        self.stop()
        self.round()
        self.assertEqual(len(self.world.dispatches), 1)
        self.assertEqual(self.jobs("state"), [("cancelled",), ("queued",)])
        self.world.finish(run)
        self.round()
        self.round()
        self.assertEqual(
            [x["repository"] for x in self.world.dispatches],
            ["Arzaroth/Example", "Arzaroth/Other"],
        )

    def test_an_unclear_answer_about_a_run_keeps_its_runner(self):
        self.start()
        self.enqueue()
        run = until(lambda: self.world.dispatches)[0]["run"]
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.call("cancel", 1)
        self.stop()
        self.world.finish(run)
        self.world.rule(f"GET .*/actions/runs/{run}$", reply(200, dict(id=run)))
        self.round()
        self.assertIn("Invalid detached run response job=1", self.journal())
        self.assertEqual(self.sql("SELECT busy FROM permits"), [{"busy": 1}])
        self.round()
        self.assertEqual(self.sql("SELECT busy FROM permits"), [{"busy": 0}])

    def test_lanes_take_turns(self):
        for number in (2, 3):
            self.repository.open(number)
        self.start()
        self.enqueue(1)
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.enqueue(2)
        self.enqueue(1, lane=OTHER)
        self.stop()
        for _ in range(12):
            for run in self.world.runs:
                self.world.finish(run)
            self.round()
        self.assertEqual(self.jobs("state"), [("verified",)] * 3)
        names = [x["repository"].split("/")[1] for x in self.world.dispatches]
        self.assertEqual(names, ["Example", "Other", "Example"])

    def test_an_unknown_dispatch_blocks_its_runner_for_a_day(self):
        self.start()
        self.world.rule("dispatches", (None, {}, None))
        self.enqueue()
        until(lambda: self.call("result", 1)["state"] == "failed")
        self.enqueue(lane=OTHER)
        self.stop()
        self.round()
        self.assertEqual(self.jobs("state"), [("failed",), ("queued",)])
        self.sql("UPDATE permits SET started=started-86401")
        self.round()
        self.round()
        self.assertEqual(self.jobs("state"), [("failed",), ("testing",)])

    def test_a_rate_limit_stops_the_whole_installation(self):
        self.start()
        self.world.rule("GET ", reply(429, retry_after="600"))
        began = time.time()
        with self.assertRaises(Exception) as refused:
            self.enqueue()
        self.assertIn("returned HTTP 429, GitHub rate limit", str(refused.exception))
        asked = len(self.world.calls)
        for lane in (LANE, OTHER):
            self.refuses(
                "GitHub budget exhausted, wait for reset",
                "inspect",
                1,
                self.head,
                lane=lane,
            )
        self.assertEqual(len(self.world.calls), asked)
        self.assertLess(time.time() - began, 20)

    def test_the_last_twentieth_of_the_budget_is_for_running_jobs(self):
        self.start()
        reset = str(int(time.time()) + 900)
        low = reply(
            200,
            {},
            X_RateLimit_Limit="1000",
            X_RateLimit_Remaining="50",
            X_RateLimit_Reset=reset,
        )
        self.world.rule("GET ", low)
        self.refuses("Missing field base", "inspect", 1, self.head)
        self.refuses("GitHub budget exhausted, wait for reset", "inspect", 1, self.head)


class Deadlines(Bench):
    def test_an_old_job_is_never_started(self):
        saved = self.queued()
        self.sql("UPDATE queue SET created=created-86401")
        self.round()
        self.assertEqual(
            self.jobs("state", "reason")[1],
            ("failed", "Queue wait expired, inspect again"),
        )
        self.assertEqual(self.world.dispatches, [])
        self.rewind(saved)
        self.round()
        self.sql(
            "UPDATE queue SET created=created-7200, started=started-7200 WHERE id=2"
        )
        self.world.finish(101)
        self.round()
        self.assertEqual(
            self.jobs("state", "reason")[1],
            ("failed", "Execution window expired, inspect again"),
        )
        self.assertEqual(self.world.merges, [])

    def test_a_changed_policy_needs_new_consent(self):
        self.queued()
        self.config["lanes"][0]["approvals"] = 1
        self.round()
        self.assertEqual(
            self.jobs("state", "reason")[1], ("failed", "Policy changed, re-enqueue")
        )

    def test_changed_evidence_stops_the_merge(self):
        cases = {
            "Stale integration or feedback, re-review": lambda pull: pull[
                "comments"
            ].append({"body": "Stop"}),
            "Resolve outstanding threads": lambda pull: pull["threads"].append(
                {"id": "x", "isResolved": False}
            ),
            "PR closed, draft or auto-merge enabled": lambda pull: pull.update(
                draft=True
            ),
            "PR blocked or conflicting: dirty": lambda pull: pull.update(
                mergeable_state="dirty"
            ),
            "Repository, branch or reviewed head changed": lambda pull: pull.update(
                head="a" * 40
            ),
            "Missing, ambiguous or unsuccessful check: test": lambda pull: pull.update(
                conclusion="failure"
            ),
        }
        saved = self.queued()
        self.round()
        self.world.finish(101)
        testing = self.world.save()
        self.keep()
        for reason, change in cases.items():
            with self.subTest(reason):
                self.rewind(testing)
                change(self.world.repositories["Arzaroth/Example"].pulls[1])
                self.round()
                self.assertEqual(self.jobs("state", "reason")[1], ("failed", reason))
                self.assertEqual(self.world.merges, [])
        self.rewind(testing)
        self.world.finish(101, "failure")
        self.round()
        reason = "Integration CI failure, inspect run 101"
        self.assertEqual(self.jobs("state", "reason")[1], ("failed", reason))
        self.assertTrue(saved)


class Previews(Bench):
    def prepare(self, slots=2, workflow=PREVIEW):
        self.config |= dict(slots=slots, reserved=1, previews={LANE: workflow})
        self.repository.open(2)
        self.start()
        self.enqueue()
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.enqueue(2)

    def previewed(self):
        return until(lambda: self.world.dispatches[1:])[0]

    def test_a_preview_is_never_evidence_for_a_merge(self):
        for conclusion, expected in (
            ("success", "passed"),
            ("failure", "failed"),
            (None, "unavailable"),
        ):
            with self.subTest(expected):
                if conclusion != "success":
                    self.doCleanups()
                    self.setUp()
                self.prepare()
                sent = self.previewed()
                self.assertEqual(sent["workflow"], "mergeval-preview.yml")
                self.assertEqual(sent["head"], self.repository.pulls[2]["head"])
                self.assertEqual(
                    sent["predecessor"], self.world.dispatches[0]["candidate"]
                )
                until(lambda: self.call("result", 2)["preview"] == "testing")
                self.stop()
                if conclusion is None:
                    self.world.runs[sent["run"]]["head_sha"] = "a" * 40
                self.world.finish(sent["run"], conclusion or "success")
                self.round()
                self.assertEqual(
                    self.jobs("state", "preview"),
                    [("testing", None), ("queued", expected)],
                )
                self.world.finish(self.world.dispatches[0]["run"])
                self.round()
                self.assertEqual(
                    self.jobs("state", "preview"),
                    [("verified", None), ("queued", "invalidated")],
                )
                self.round()
                self.assertEqual(self.world.dispatches[2]["workflow"], "mergeval.yml")

    def test_a_changed_preview_workflow_is_never_started(self):
        self.prepare(workflow="a" * 40)
        self.stop()
        self.round()
        self.assertEqual(len(self.world.dispatches), 1)
        self.assertEqual(self.sql("SELECT 1 FROM permits WHERE preview=1"), [])

    def test_the_reserved_runner_is_not_used_for_previews(self):
        self.prepare(slots=1)
        self.stop()
        self.round()
        self.assertEqual(len(self.world.dispatches), 1)
        self.assertEqual(self.jobs("preview"), [(None,), (None,)])

    def test_a_cancelled_predecessor_invalidates_the_preview(self):
        self.prepare()
        self.previewed()
        until(lambda: self.call("result", 2)["preview"] == "testing")
        self.call("cancel", 1)
        self.assertEqual(self.call("result", 2)["preview"], "invalidated")

    def test_a_refused_or_lost_preview_frees_or_keeps_its_runner(self):
        for fault, busy in ((reply(403), 0), ((None, {}, None), 1)):
            with self.subTest(busy=busy):
                if busy:
                    self.doCleanups()
                    self.setUp()
                self.world.rule("preview.yml/dispatches", fault)
                self.prepare()
                until(lambda: self.call("result", 2)["preview"] == "unavailable")
                self.stop()
                self.assertEqual(
                    self.sql("SELECT busy FROM permits WHERE preview=1"),
                    [{"busy": busy}],
                )
