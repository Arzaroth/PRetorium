import json
from hashlib import sha256
from pathlib import Path

from test_evidence import HEAD as REVIEWED
from test_evidence import NAMES, PUBLISHER, Prepared, contract
from test_forge import HEAD, HUB, LAB, PROJECT, TIP, Forge, page, pull, run, thread
from test_gitruvius import PROGRAM
from test_tools import MEASURED, Installed

PR = f"7 --repo {HUB}"
MERGE = f"gitruvius pr merge {PR} --head {HEAD}"


class Standing(Forge):
    def standing(self, code=1, **options):
        found = json.loads(self.pr("status", code=code, **options))
        steps = {step["step"]: step for step in found["steps"]}
        self.assertEqual(found["ready"], code == 0 and found["state"] == "open")
        return found, {name: step for name, step in steps.items() if step["state"] != "met"}

    def test_a_pr_with_nothing_missing(self):
        self.answers["graphql"] = pull(page([thread(1, isResolved=True)]), page([run("SUCCESS")]))
        found, left = self.standing(code=0)
        self.assertEqual({key: found[key] for key in found if key != "steps"}, {"version": 1, "subject": f"{HUB}#7", "head": HEAD, "base": TIP, "state": "open", "ready": True, "next": "merge"})
        self.assertEqual(left, {"merge": {"step": "merge", "state": "decision", "reason": "Nothing else is missing. Merging this head needs explicit consent", "who": "operator", "command": MERGE}})
        self.assertEqual([step["step"] for step in found["steps"]], ["draft", "conflicts", "checks", "threads", "rules", "merge"])

    def test_what_is_missing_and_who_can_act(self):
        rules = "The forge refuses the merge until the steps above are done: "
        cases = (
            ({"isDraft": True}, "draft", "draft", "decision", "author", ""),
            ({"mergeable": "CONFLICTING", "mergeStateStatus": "DIRTY"}, "conflicts", "conflicts", "defect", "author", ""),
            ({"checks": page([run("FAILURE")]), "mergeStateStatus": "BLOCKED"}, "checks", "checks", "defect", "author", ""),
            ({"checks": page([run(None, "IN_PROGRESS")]), "mergeStateStatus": "BLOCKED"}, "checks", "checks", "waiting", "forge", f"gitruvius pr status {PR}"),
            ({"rollup": None}, "checks", "checks", "unknown", "operator", ""),
            ({"threads": page([thread(1), thread(2)])}, "threads", "threads", "defect", "author", f"gitruvius pr threads {PR} --unresolved"),
            ({"mergeStateStatus": "BEHIND"}, "rules", "rules", "defect", "author", f"gitruvius pr rebase {PR}"),
            ({"mergeStateStatus": "BLOCKED"}, "rules", "rules", "decision", "operator", f"gitruvius pr approvals {PR}"),
            ({"mergeStateStatus": "UNKNOWN", "mergeable": "UNKNOWN"}, "conflicts", "rules", "waiting", "forge", f"gitruvius pr show {PR}"),
        )
        for change, following, name, state, who, command in cases:
            with self.subTest(change):
                self.answers["graphql"] = pull(**change)
                found, left = self.standing()
                self.assertEqual((found["next"], left[name]["state"], left[name]["who"], left[name]["command"]), (following, state, who, command))
                self.assertTrue(left[name]["reason"])
                self.assertEqual(left.get("rules", {}).get("reason", "").startswith(rules), name != "rules" and "mergeStateStatus" in change)
                self.assertNotIn("merge", left)

    def test_the_next_command_keeps_the_options(self):
        self.answers["graphql"] = pull(mergeStateStatus="BEHIND")
        credentials = self.root / "credentials"
        credentials.write_text("it's github.com secret\n")
        credentials.chmod(0o600)
        self.env["GITRUVIUS_CREDENTIALS"] = str(credentials)
        found = json.loads(self.pr("status", "--forge", "github", "--as", "it's", code=1))
        self.assertEqual(found["steps"][-1]["command"], f"gitruvius pr rebase {PR} --forge github --as 'it'\\''s'")

    def test_what_somebody_can_do_goes_first(self):
        self.answers["graphql"] = pull(page([thread(1)]), page([run(None, "QUEUED")]), mergeStateStatus="BLOCKED")
        found, left = self.standing()
        self.assertEqual((found["next"], sorted(left)), ("threads", ["checks", "rules", "threads"]))

    def test_a_pr_that_is_over(self):
        self.answers["graphql"] = pull(state="MERGED", merged=True)
        found, left = self.standing(code=0)
        self.assertEqual((found["state"], found["next"], left), ("merged", "", {}))
        self.answers["graphql"] = pull(state="CLOSED")
        found, left = self.standing()
        self.assertEqual((found["next"], left["open"]["who"]), ("open", "operator"))
        self.answers = {}
        self.pr("status", code=1, error="gh failed: HTTP 404")

    def test_gitlab(self):
        request = {"iid": 7, "sha": HEAD, "target_branch": "main", "state": "opened", "head_pipeline": {"status": "success"}}
        for word, pipeline, expect in (("mergeable", "success", {"merge": "decision"}), ("not_approved", "success", {"rules": "decision"}),
                                       ("need_rebase", "success", {"rules": "defect"}), ("ci_must_pass", "manual", {"checks": "decision", "rules": "waiting"})):
            self.answers = {
                f"{PROJECT}/merge_requests/7?include_rebase_in_progress=true": request | {"detailed_merge_status": word, "head_pipeline": {"status": pipeline}},
                f"{PROJECT}/merge_requests/7/discussions?per_page=100": [], f"{PROJECT}/repository/branches/main": {"commit": {"id": TIP}},
            }
            found = json.loads(self.ask("pr", "status", "7", "--repo", LAB, "--forge", "gitlab", code=int("merge" not in expect)))
            self.assertEqual({step["step"]: step["state"] for step in found["steps"] if step["state"] != "met"}, expect)

    def test_it_sends_no_write(self):
        self.answers["graphql"] = pull()
        self.standing(code=0)
        for _, args, _ in self.calls():
            self.assertNotIn("mutation", " ".join(args))
            self.assertNotIn("--method", args)


class Reviewed(Prepared):
    def test_the_hosted_review(self):
        cases = {}
        for case in contract.evidence(NAMES[0]):
            expect = case["expect"]
            cases.setdefault("moved" if "head_after_read" in case else expect["outcome"] if expect["recognized"] else expect["reason"], case)
        expected = {"clear": ("met", ""), "findings": ("defect", "author"), "incomplete": ("waiting", "reviewer")}
        for kind, case in cases.items():
            with self.subTest(kind):
                self.prepare(case)
                self.answers["graphql"] = pull(headRefOid=REVIEWED)
                out = self.ask("pr", "status", "1", "--repo", "github.com/example-owner/example", "--publisher", PUBLISHER, code=None, error=None)
                if kind == "moved":
                    self.assertEqual(out, "")
                    continue
                (step,) = (step for step in json.loads(out)["steps"] if step["step"] == "review")
                self.assertEqual((step["state"], step["who"]), expected.get(kind, ("decision", "operator")))
        self.prepare(cases["clear"])
        for change in ({"baseRefName": "other"}, {"isDraft": True}):
            self.answers["graphql"] = {"turns": [{"ok": pull(headRefOid=REVIEWED)}, {"ok": pull(headRefOid=REVIEWED, **change)}]}
            self.ask("pr", "status", "1", "--repo", "github.com/example-owner/example", "--publisher", PUBLISHER, code=1, error="The PR changed while it was read. Try again")
        self.assertLessEqual({*expected, "moved", "skipped"}, set(cases))


class Local(Installed):
    def local(self, *args):
        result = self.ours("status", *args)
        self.assertEqual((result.returncode, result.stderr), (0, ""), result.stdout)
        found = json.loads(result.stdout)
        return found, {step["step"]: step for step in found["steps"]}

    def test_what_a_revision_has_to_prove(self):
        found, steps = self.local()
        self.assertEqual({key: found[key] for key in found if key != "steps"}, {"version": 1, "subject": str(self.repo), "head": self.git("rev-parse", "HEAD"), "base": "", "state": "local", "ready": False, "next": "commit"})
        self.assertEqual({name: step["state"] for name, step in steps.items()},
                         {"commit": "defect", "baseline": "defect", "decisions": "defect", "handbook": "defect", "security": "required", "comparison": "unknown"})
        self.assertEqual(steps["baseline"]["reason"], "Refresh the baseline using new-repo")
        self.commit("tools")
        base = self.git("rev-parse", "HEAD~1")
        found, steps = self.local("--base", "HEAD~1")
        self.assertEqual((found["base"], found["next"], steps["commit"]["state"], steps["comparison"]["state"]), (base, "baseline", "met", "met"))
        self.assertEqual(steps["security"]["command"], f"gitruvius security scan --base {base}")

    def test_the_comparison_of_a_change(self):
        self.write(".repo/scenario.py", "")
        scope = {"version": 1, "base": MEASURED["base"], "head": MEASURED["head"], "node_version": ""}
        for answer, state in ((scope | {"run": True}, "required"), (scope | {"run": False}, "met"), ({"version": 1}, "unknown"), ({"version": 2}, "unknown")):
            self.install(answer)
            _, steps = self.local_quiet("--base", "HEAD")
            self.assertEqual(steps["comparison"]["state"], state, steps["comparison"])

    def local_quiet(self, *args):
        found = json.loads(self.ours("status", *args).stdout)
        return found, {step["step"]: step for step in found["steps"]}

    def test_a_revision_that_passes_its_checks(self):
        self.write("brain/impact.json", '{"brain/BRAIN.md": ["AGENTS.md"]}')
        self.write("brain/BRAIN.md", "[records](decisions/README.md) [one](decisions/DEC-0101-sample.md)\n")
        self.write("AGENTS.md", "")
        self.doc.write_text(self.doc.read_text().replace("`test.py`", "`test.py` and `brain/impact.json` and `.repo/baseline.json`"))
        self.pin({name: {"version": "1", "digest": "sha256:" + sha256(Path(path).read_bytes()).hexdigest()} for name, path in (("gitruvius", PROGRAM), ("tarsci", self.bin / "tarsci"))})
        self.commit("whole")
        found, steps = self.local()
        self.assertEqual({name: step["state"] for name, step in steps.items()},
                         {"commit": "met", "baseline": "met", "decisions": "met", "handbook": "met", "security": "required", "comparison": "unknown"}, steps)
        self.assertEqual(found["next"], "security")

    def test_an_unknown_base(self):
        result = self.ours("status", "--base", "nowhere")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("git rev-parse failed", result.stderr)
