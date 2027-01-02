import hashlib
import json
import os
import signal
import sys
from pathlib import Path

from bench import Bench, Refusal
from world import oid, reply

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tests" / "contracts"))
import review as contract  # noqa: E402

LANE = "Arzaroth/Example@master"
VALUES = contract.load("evidence")["values"]
SUBJECT = contract.load("evidence")["subject"]
PUBLISHER = VALUES["$PUBLISHER"]
CONTEXTS = ("OCR / review", "OCR / baseline")
CLEAR = "No findings reported · 3 reviewed · 1 excluded · 0 findings"


def status(creator, state, description, context=CONTEXTS[0]):
    return dict(
        creator=dict(login=creator),
        state=state,
        description=description,
        context=context,
    )


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Gates(Bench):
    def setUp(self):
        super().setUp()
        self.pull = self.repository.pulls[1]

    def refused(self, *reasons):
        for reason in reasons:
            self.refuses(reason, "inspect", 1, self.head)

    def altered(self, pattern, change, times=1):
        """Let one answer of GitHub pass through `change` first."""

        def act(*call):
            code, headers, data = self.world.serve(*call)
            data = json.loads(json.dumps(data))
            change(data)
            return code, headers, data

        self.world.rule(pattern, act, times)

    def test_consent_covers_all_feedback_and_the_policy(self):
        self.pull["comments"] = [dict(body="漢字☀\U0001f600\x7f\n" * 17000)]
        self.start()
        proof = self.call("inspect", 1, self.head)
        query = dict(
            query="", variables=dict(owner="Arzaroth", name="Example", number=1)
        )
        (_, _, data) = self.world.graphql(dict(repositories=[1]), query)
        shown = data["data"]["repository"]["pullRequest"]
        self.assertEqual(
            proof["feedback"], digest([shown, self.pull["comments"], [], []])
        )
        policy = self.lane(method="merge")
        fingerprint = digest(["blood-v1", digest(policy)])
        self.assertEqual(
            proof["review"],
            digest(["root", fingerprint, False, 1, self.head, proof["feedback"]]),
        )

    def test_every_gate_names_what_is_missing(self):
        self.start()
        candidate = self.repository.candidate(1)
        checks = "GET .*/check-runs"
        cases = [
            (checks, lambda x: x.update(total_count=2), "Incomplete checks"),
            (
                checks,
                lambda x: x.update(total_count=2, check_runs=x["check_runs"] * 2),
                "Missing, ambiguous or unsuccessful check: test",
            ),
            (
                checks,
                lambda x: x["check_runs"][0]["app"].update(id=7),
                "Missing, ambiguous or unsuccessful check: test",
            ),
            (
                checks,
                lambda x: x["check_runs"][0].update(name="other"),
                "Missing, ambiguous or unsuccessful check: test",
            ),
            (
                f"GET .*/git/commits/{candidate}",
                lambda x: x["parents"].reverse(),
                "Stale test merge parents",
            ),
            (
                "GET .*/contents/",
                lambda x: x.update(sha="a" * 40),
                "Target workflow changed, audit before enrolling",
            ),
            (
                "GET .*/git/ref/pull/1/merge",
                lambda x: x["object"].update(sha="invalid"),
                "Expected full commit SHA",
            ),
            (
                "GET .*/git/ref/heads/master",
                lambda x: x["object"].update(sha="a" * 40),
                "Target moved, inspect again",
            ),
            (
                "POST /graphql",
                lambda x: x.update(errors=[dict(message="partial")]),
                "Incomplete GraphQL review data",
            ),
        ]
        for pattern, change, reason in cases:
            with self.subTest(reason):
                self.altered(pattern, change)
                self.refused(reason)
        shown = "data.repository.pullRequest".split(".")
        for change, reason in (
            (
                lambda x: x.update(reviewDecision="REVIEW_REQUIRED"),
                "GitHub review requirements outstanding",
            ),
            (lambda x: x.pop("reviewDecision"), "Missing field reviewDecision"),
            (
                lambda x: x["latestReviews"]["pageInfo"].update(hasNextPage=True),
                "Too many review records to verify",
            ),
            (
                lambda x: x["latestReviews"]["nodes"].append(
                    dict(state="CHANGES_REQUESTED")
                ),
                "Changes requested",
            ),
        ):
            with self.subTest(reason):
                self.altered(
                    "POST /graphql",
                    lambda x, change=change: change(x[shown[0]][shown[1]][shown[2]]),
                )
                self.refused(reason)
        self.call("inspect", 1, self.head)

    def test_only_a_person_can_approve_this_head(self):
        self.config["lanes"][0]["approvals"] = 1
        self.start()
        missing = "Missing current human approvals"
        self.refused(missing)
        for login, kind, commit, latest in (
            ("robot", "Bot", self.head, self.head),
            ("person", "User", "a" * 40, self.head),
            ("person", "User", self.head, "a" * 40),
        ):
            with self.subTest((login, commit, latest)):
                self.approval(login, kind, commit, latest)
                self.refused(missing)
        self.approval("person", "User", self.head, self.head)
        self.call("inspect", 1, self.head)

    def approval(self, login, kind, commit, latest):
        self.pull["reviews"] = [
            dict(
                user=dict(login=login, type=kind),
                commit_id=commit,
                state="APPROVED",
                body="",
            )
        ]
        self.pull["latest"] = [
            dict(author=dict(login=login), state="APPROVED", commit=dict(oid=latest))
        ]

    def test_coderabbit_has_to_finish_its_review_of_this_head(self):
        self.config["lanes"][0]["coderabbit"] = True
        self.start()
        posted = "Actionable comments posted: "
        layout = "<!-- actionable-findings-layout:v1 -->"
        cases = {
            f"{posted}2": True,
            "No actionable comments were generated": True,
            f"#### {posted}[18](<https://example.com>)": True,
            f"{layout}\n\n<!-- review-body-findings -->": True,
            f"{posted}pending": False,
            f"{posted}[2 pending](<https://example.com>)": False,
            f"{posted}[2": False,
            layout: False,
        }
        for body, complete in cases.items():
            for author, commit in (
                ("coderabbitai[bot]", self.head),
                ("someone", self.head),
                ("coderabbitai[bot]", "a" * 40),
            ):
                with self.subTest((body, author, commit)):
                    self.pull["reviews"] = [
                        dict(
                            user=dict(login=author, type="Bot"),
                            commit_id=commit,
                            state="COMMENTED",
                            body=body,
                        )
                    ]
                    if complete and (author, commit) == (
                        "coderabbitai[bot]",
                        self.head,
                    ):
                        self.call("inspect", 1, self.head)
                    else:
                        self.refused("Missing CodeRabbit verdict for head")

    def test_statuses_need_the_pinned_creator_and_their_latest_state(self):
        self.config["lanes"][0]["statuses"] = {"deploy": "deployer"}
        self.start()
        path = f"/commits/{self.head}/statuses?per_page=100"
        good = status("deployer", "success", None, "deploy")
        bad = status("deployer", "failure", None, "deploy")
        other = status("deployer", "success", None, "other")
        for rows, accepted in (
            ([], False),
            ([other], False),
            ([bad, good], False),
            ([status("someone", "success", None, "deploy")], False),
            ([other, good, bad], True),
        ):
            with self.subTest(rows):
                self.repository.extra[path] = rows
                if accepted:
                    self.call("inspect", 1, self.head)
                else:
                    self.refused("Missing or unsuccessful status: deploy")


class Merging(Bench):
    def tested(self):
        """A live job whose run has passed."""
        self.queued()
        self.round()
        self.world.finish(101)
        testing = self.world.save()
        self.keep()
        return testing

    def outcome(self):
        return self.jobs("state", "reason")[1]

    def test_a_run_has_to_be_the_dispatched_one(self):
        testing = self.tested()
        wrong = "Wrong CI run, attempt or target"
        for change, reason in (
            (dict(run_attempt=2), wrong),
            (dict(head_sha="a" * 40), wrong),
            (dict(head_branch="other"), wrong),
            (dict(display_title="Mergeval other"), wrong),
            (dict(event="push"), wrong),
        ):
            with self.subTest(change):
                self.rewind(testing)
                self.world.runs[101].update(change)
                self.round()
                self.assertEqual(self.outcome(), ("failed", reason))
        for change in (dict(conclusion="skipped"), dict(name="other")):
            with self.subTest(change):
                self.rewind(testing)
                job = dict(name="validate", run_attempt=1, conclusion="success")
                self.repository = self.world.repositories["Arzaroth/Example"]
                self.repository.extra["/actions/runs/101/jobs?per_page=100"] = dict(
                    total_count=1, jobs=[job | change]
                )
                self.round()
                self.assertEqual(
                    self.outcome(), ("failed", "Missing or skipped validation job")
                )
        self.assertEqual(self.world.merges, [])

    def test_a_target_that_moves_during_the_last_look_stops_the_merge(self):
        self.tested()

        def move(*call):
            self.world.repositories["Arzaroth/Example"].base = oid("moved")

        self.world.rule("GET .*/pulls/1/comments", move)
        self.round()
        self.assertEqual(self.outcome(), ("failed", "Tips changed before merge"))
        self.assertEqual(self.world.merges, [])

    def test_a_different_merge_result_holds_the_lane(self):
        self.mismatch("merge", "squash")

    def test_a_different_squash_result_holds_the_lane(self):
        self.mismatch("squash", "merge")

    def mismatch(self, method, other):
        self.config["lanes"][0]["method"] = method
        self.tested()
        repository = self.world.repositories["Arzaroth/Example"]
        merge = repository.merge
        repository.merge = lambda number, _: merge(number, other)
        self.round()
        reason = "MERGE MISMATCH: inspect actual tree and parents"
        self.assertEqual(
            self.outcome(), ("merging", f"Lane held for reconciliation: {reason}")
        )
        self.assertEqual(len(self.world.merges), 1)

    def test_a_lost_engine_never_repeats_a_merge(self):
        testing = self.tested()
        for pattern, state, merges in (
            ("GET .*/actions/runs/101$", "failed", 0),
            ("PUT ", "merging", 1),
        ):
            with self.subTest(pattern):
                self.rewind(testing)
                self.world.rule(pattern, self.stop_engine)
                self.round()
                found = self.outcome()
                self.assertEqual(found[0], state)
                self.assertIn("Engine interrupted, inspect job", found[1])
                self.assertEqual(len(self.world.merges), merges)
        self.round()
        self.assertEqual(self.outcome()[0], "merged")
        self.assertEqual(len(self.world.merges), 1)

    def stop_engine(self, *call):
        answer = self.world.serve(*call)
        for path in Path("/proc").glob("[0-9]*/cmdline"):
            try:
                if path.read_bytes().strip(b"\0").endswith(b"engine"):
                    os.kill(int(path.parent.name), signal.SIGKILL)
            except (FileNotFoundError, ProcessLookupError):
                pass
        return answer

    def test_only_a_reserved_merge_may_finish_under_the_old_policy_proof(self):
        testing = self.tested()
        policy = self.config["lanes"][0]
        legacy = digest(
            {k: v for k, v in policy.items() if k not in ("live", "verified_run")}
            | dict(method="merge")
        )
        self.sql("UPDATE queue SET policy=? WHERE id=1", legacy)
        self.round()
        self.assertEqual(self.outcome(), ("failed", "No matching successful dry run"))
        for proof, merged, state, reason in (
            (legacy, False, "merging", "Uncertain merge outcome"),
            (legacy, True, "merged", ""),
            ("other", True, "merging", "Restore the reserved policy"),
        ):
            with self.subTest((proof == legacy, merged)):
                self.rewind(testing)
                self.sql("UPDATE queue SET policy=?, state='merging' WHERE id=2", proof)
                if merged:
                    self.world.repositories["Arzaroth/Example"].merge(1, "merge")
                self.round()
                found = self.outcome()
                self.assertEqual(found[0], state)
                self.assertIn(reason, found[1])
                self.assertEqual(self.world.merges, [])


class Hosted(Bench):
    lane_name = f"{SUBJECT['repository']}@master"

    def setUp(self):
        super().setUp()
        self.config["allowed_owners"] = [SUBJECT["repository"].split("/")[0]]
        self.config["lanes"] = [
            self.lane(
                repo=SUBJECT["repository"],
                ocr="hosted",
                statuses=dict.fromkeys(CONTEXTS, PUBLISHER),
            )
        ]
        self.start()

    def publish(self, case):
        """Show the evidence of one contract case on the fake GitHub."""
        head = VALUES["$HEAD"]
        self.world.repositories.clear()
        self.world.rules.clear()
        repository = self.world.repository(SUBJECT["repository"])
        repository.base = VALUES["$BASE"]
        repository.open(1, head=head)
        pages = repository.extra
        for run in case["executions"]:
            if run["commit"] != head:
                done = run["outcome"] == "published"
                found = ("success", CLEAR) if done else ("error", "Failed")
                pages[f"/commits/{run['commit']}/statuses?per_page=100"] = [
                    status(PUBLISHER, *found)
                ]
        pages["/pulls/1/commits?per_page=100"] = [
            dict(sha=sha) for sha in ("9" * 40, VALUES["$PREVIOUS"], head)
        ]
        pages[f"/commits/{head}/statuses?per_page=100"] = [
            status(PUBLISHER, "success", None, CONTEXTS[1]),
            *(
                status(row["creator"], row["state"], row["description"])
                for row in case["statuses"]
                if row["commit"] == head
            ),
        ]
        target = case.get("target", dict(merge_base=VALUES["$BASE"]))
        fork = target["merge_base"]
        pages[f"/compare/{VALUES['$BASE']}...{head}?per_page=1"] = dict(
            merge_base_commit=dict(sha=fork)
        )
        if "relation" in target:
            pages[f"/compare/{VALUES['$BASE']}...{fork}?per_page=1"] = dict(
                status=target["relation"]
            )
        repository.pulls[1]["comments"] = [
            dict(user=dict(login=row["author"]), body=row["body"])
            for row in case["comments"]
        ]
        if "head_after_read" in case:
            pull = dict(headRefOid=case["head_after_read"], baseRefName="master")
            answer = dict(data=dict(repository=dict(pullRequest=pull)))
            self.world.rule("POST /graphql", reply(200, answer))
        return repository

    def verdict(self):
        try:
            self.call("inspect", 1, VALUES["$HEAD"], lane=self.lane_name)
        except Refusal as refused:
            return str(refused)
        return ""

    def test_the_gate_follows_the_review_contract(self):
        for name in contract.load("evidence")["reviewer_names"]:
            for case in contract.evidence(name):
                with self.subTest((case["id"], name)):
                    self.publish(case)
                    rows = [
                        x for x in case["statuses"] if x["commit"] == VALUES["$HEAD"]
                    ]
                    if case["expect"]["eligible"]:
                        expected = ""
                    elif "head_after_read" in case:
                        expected = "PR moved during review"
                    elif rows and (rows[0]["creator"], rows[0]["state"]) == (
                        PUBLISHER,
                        "success",
                    ):
                        expected = f"Hosted review rejected: {case['expect']['reason']}"
                    else:
                        expected = "Missing or unsuccessful status: OCR / review"
                    self.assertEqual(self.verdict(), expected)

    def test_a_delta_from_a_commit_outside_the_pull_request_is_rejected(self):
        case = next(
            c for c in contract.evidence("sOCRates") if c["id"] == "delta-review"
        )
        pages = self.publish(case).extra
        pages["/pulls/1/commits?per_page=100"] = [dict(sha=VALUES["$HEAD"])]
        self.assertEqual(self.verdict(), "Hosted review rejected: uncovered-range")
