import fcntl
import json
import re
import threading

from test_gitruvius import ROOT
from test_forge import HEAD, HUB, LAB, LAYOUT, PROJECT, TIP, Forge, page, pull, thread

BASE = "repos/owner/name"
REVIEWS, COMMENTS = f"{BASE}/pulls/7/reviews?per_page=100", f"{BASE}/issues/7/comments?per_page=100"
URL = "repo=github.com/owner/name url=https://github.com/owner/name/pull/7\n"
OTHER = "c" * 40
BOT = "coderabbitai[bot]"

LIMIT = "Review limit reached. Next review available in 1 hour and 5 minutes. Or comment @coderabbitai review --use-credits"
SKIPPED = "<!-- This is an auto-generated comment: skip review by coderabbit.ai -->"
DONE = "Actionable comments posted: 2"
ENDS = f"unresolved=0 ci=success merge_state=clean head={HEAD}"
WAITING = "verdict=still_waiting elapsed=0s bot="


def remark(number, body, author=BOT, at="2027-01-01T10:00:00Z", edited=None):
    return {"id": number, "user": {"login": author}, "created_at": at, "updated_at": edited or at, "body": body}


class State(Forge):
    def setUp(self):
        super().setUp()
        self.state = self.root / "state"
        self.env["GITRUVIUS_STATE"] = str(self.state)


class Claim(State):
    def claim(self, *args, **options):
        return self.ask("pr", "claim", *args, **options)

    def test_one_session_per_head(self):
        args = ["7", "--repo", "github.com/Owner/Name", "--goal", "Fix the finding"]
        self.assertEqual(self.claim(*args, "--head", HEAD), f"claimed github.com/owner/name#7 at {HEAD[:12]}\n")
        again = f"Another session already works on github.com/owner/name#7 at {HEAD[:12]}: Fix the finding"
        self.claim("7", "--repo", "git@github.com:owner/name.git", "--goal", "Other", "--head", HEAD, code=1, error=again)
        self.claim(*args, "--head", OTHER)
        self.claim("8", *args[1:], "--head", HEAD)
        self.assertEqual(len(list((self.state / "claims").iterdir())), 3)
        self.assertEqual(self.calls(), [])

    def test_refusals(self):
        args = ["--repo", HUB, "--goal", "Fix"]
        for number in ("x", "07", "0"):
            self.claim(number, *args, "--head", HEAD, code=64, error=f"{number} is not a PR number")
        self.claim("7", *args, "--head", "abc", code=64, error="Name the head to fix with --head and its full ID")
        self.claim("7", "--repo", HUB, "--head", HEAD, code=64, error="Say what the work is for with --goal")
        self.claim("7", "--repo", "owner/name", "--goal", "Fix", "--head", HEAD, code=64, error="Name the whole repository with --repo HOST/OWNER/NAME")
        self.claim("7", "--repo", "github.com/owner/..", "--goal", "Fix", "--head", HEAD, code=64, error="owner/.. is not a repository on a forge")
        self.state.write_text("")
        self.assertIn("Cannot create ", self.refusal(*args, "--head", HEAD))
        self.state.unlink()
        (self.state / "claims").mkdir(parents=True)
        (self.state / "claims").chmod(0o500)
        self.assertIn("Cannot write ", self.refusal(*args, "--head", HEAD))
        (self.state / "claims").chmod(0o600)
        self.assertIn("Cannot read ", self.refusal(*args, "--head", HEAD))
        (self.state / ".claims.lock").chmod(0)
        self.assertIn("Cannot lock ", self.refusal(*args, "--head", HEAD))

    def refusal(self, *args):
        result = self.ours("pr", "claim", "7", *args)
        self.assertEqual(result.returncode, 1)
        return result.stderr

    def test_where_the_state_lives(self):
        del self.env["GITRUVIUS_STATE"]
        args = ["7", "--repo", HUB, "--goal", "Fix", "--head", HEAD]
        self.claim(*args)
        self.assertTrue(list((self.root / ".local/state/gitruvius/claims").iterdir()))
        self.env["XDG_STATE_HOME"] = str(self.root / "xdg")
        self.claim(*args)
        self.assertTrue(list((self.root / "xdg/gitruvius/claims").iterdir()))
        del self.env["XDG_STATE_HOME"], self.env["HOME"]
        self.claim(*args, code=1, error="There is no home directory to keep the state in. Set GITRUVIUS_STATE")


class Squash(State):
    def setUp(self):
        super().setUp()
        self.change = f"{PROJECT}?squash_option="
        self.setting("default_off")
        self.answers |= {self.change + value: {} for value in ("never", "always", "default_on", "default_off")}

    def setting(self, *values):
        found = [{"ok": {"squash_option": value, "merge_method": "ff", "default_branch": "main"}} for value in values]
        self.answers[PROJECT] = {"turns": found}

    def squash(self, action, *args, **options):
        return self.ask("forge", "squash", action, *args, **options)

    def put(self, *args, **options):
        return self.squash("set", "--repo", LAB, "--forge", "gitlab", "--value", *args, **options)

    def writes(self):
        return [args[-1].rpartition("=")[2] for _, args, _ in self.calls() if "--method" in args]

    def test_show(self):
        self.assertEqual(self.squash("show", "--repo", LAB, "--forge", "gitlab"), f"repo={LAB}\nsquash=default_off\nmerge_method=ff\ndefault_branch=main\n")
        self.squash("show", "--repo", HUB, code=1, error="GitHub has no such setting. Each merge names its method")
        self.squash("show", "--repo", "group/name", code=64, error="Name the whole repository with --repo HOST/OWNER/NAME")
        self.put("sometimes", code=64, error="--value must be never, always, default_on or default_off")

    def test_the_first_original_value_returns(self):
        self.assertEqual(self.squash("pending"), "")
        self.assertEqual(self.squash("restore"), "nothing to restore\n")
        self.setting("default_off", "never")
        self.assertEqual(self.put("never"), f"repo={LAB}\nsquash=never\nwas=default_off\nchanged=true\n")
        self.setting("never", "always")
        self.put("always")
        self.assertEqual(self.squash("pending", code=1), f"pending {LAB} original=default_off set_to=never\n")
        self.setting("always")
        self.assertEqual(self.put("always"), f"repo={LAB}\nsquash=always\nwas=always\nchanged=false\n")
        self.assertEqual(self.writes(), [])
        self.assertEqual(self.squash("restore", "--repo", "git.example.org/group/other"), "nothing to restore\n")
        self.setting("always")
        self.assertEqual(self.squash("restore", code=1), f"failed {LAB}: group/sub/name is set to always, not to default_off\n")
        self.setting("default_off")
        self.assertEqual(self.squash("restore", "--repo", LAB.replace("group", "Group")), f"restored {LAB} to default_off\n")
        self.assertEqual(self.writes(), ["default_off"])
        self.assertEqual(self.squash("pending"), "")

    def test_setting_the_original_value_settles_it(self):
        self.setting("default_off", "never")
        self.put("never")
        self.setting("never", "default_off")
        self.put("default_off")
        self.assertEqual(self.squash("pending"), "")
        self.setting("default_off", "never")
        self.put("never")
        self.setting("default_off")
        self.put("default_off")
        self.assertEqual(self.writes(), [])
        self.assertEqual(self.squash("pending"), "")

    def test_one_change_at_a_time(self):
        self.setting("default_off", "never")
        self.state.mkdir()
        with (self.state / ".squash.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            other = threading.Thread(target=self.put, args=("never",))
            other.start()
            other.join(2)
            self.assertTrue(other.is_alive())
            self.assertEqual(self.writes(), [])
        other.join()
        self.assertEqual(self.writes(), ["never"])
        with (self.state / ".squash.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            other = threading.Thread(target=self.squash, args=("pending",), kwargs={"code": 1})
            other.start()
            other.join(2)
            self.assertTrue(other.is_alive())
        other.join()

    def test_a_refused_change_leaves_nothing_to_restore(self):
        self.answers[self.change + "never"] = {"fail": "HTTP 403"}
        self.put("never", code=1, error="glab failed: HTTP 403")
        self.assertEqual(self.squash("pending"), "")

    def test_a_lost_reply(self):
        self.answers[self.change + "never"] = {"fail": "EOF"}
        self.setting("default_off", "never")
        self.put("never")
        self.setting("never", "always")
        self.answers[self.change + "always"] = {"fail": "EOF"}
        self.put("always")
        self.answers[PROJECT] = {"turns": [{"ok": {"squash_option": "always"}}, {"fail": "HTTP 500"}]}
        self.put("never", code=1, error="glab lost the reply, so the change may have happened. Look before you send it again. EOF")
        self.answers[PROJECT] = {}
        self.put("never", code=1, error="GitLab did not say how group/sub/name squashes")

    def test_a_record_that_cannot_be_read(self):
        folder = self.state / "squash"
        folder.mkdir(parents=True)
        error = f"{folder}/x does not say what to restore. Set the project by hand and delete the file"
        for text in ("{}", json.dumps({"host": "git.example.org", "path": "a/b", "original": "never&issues_enabled=false"})):
            (folder / "x").write_text(text)
            for args in (["pending"], ["restore"]):
                self.squash(*args, code=1, error=error)
        self.put("never", code=1, error=error)
        self.assertEqual(self.writes(), [])
        (folder / "x").unlink()
        folder.chmod(0)
        self.addCleanup(folder.chmod, 0o700)
        self.squash("pending", code=1, error=f"Cannot list {folder}")

    def test_the_operator_contract(self):
        cases = {case["id"]: case for case in json.loads((ROOT / "contracts/operations/cases.json").read_text())["cases"]}
        project = "projects/example-group%2Fexample"
        for step in cases["interrupted-setting-change"]["steps"]:
            self.answers = {project: {"squash_option": "default_off"}, f"{project}?squash_option=never": {"fail": "connection reset"}, f"{project}?squash_option=default_off": {}}
            args = [f"gitlab.com/{arg}" if arg.startswith("example") else arg for arg in step["args"]]
            self.squash(*args, code=step["exit"], error=None)
            self.assertEqual([f"PUT {args[-1]}" for _, args, _ in self.calls() if "--method" in args], step["writes"])
        for step in cases["second-claim"]["steps"]:
            repo, number, head, goal = step["args"]
            self.ask("pr", "claim", number, "--repo", repo, "--head", head, "--goal", goal, code=step["exit"], error=None)


class Watch(State):
    def setUp(self):
        super().setUp()
        self.remarks()
        self.answers["graphql"] = pull()

    def remarks(self, *found):
        self.answers |= {REVIEWS: [], COMMENTS: list(found)}

    def watch(self, *args, code=0, repo=HUB, **options):
        return re.sub(r"elapsed=\d+s", "elapsed=0s", self.ask("pr", "watch", "7", "--repo", repo, *args, code=code, error=None, **options))

    def once(self, *found, code=0, after=None):
        self.remarks(*found)
        return self.watch("--timeout", "0", *(["--after", after] if after else []), code=code).replace(" " + URL, "")

    def test_what_ends_it_at_once(self):
        place = f"{BASE}/compare/{TIP}...{OTHER}"
        for extra, said in (
            ({"merged": True, "state": "MERGED"}, f"merged head={HEAD} already=1"), ({"state": "CLOSED"}, "closed already=1"),
            ({"mergeable": "CONFLICTING"}, f"conflict head={HEAD} base=main"), ({"rollup": "FAILURE"}, f"ci_failed ci=failure head={HEAD}"),
        ):
            with self.subTest(said=said):
                self.answers["graphql"] = pull(**extra)
                self.assertEqual(self.once(), f"verdict={said}")
        self.assertIn("still_waiting", self.once(code=3))
        self.assertEqual(self.watch("--timeout", "0", "--expect-branch", "other", code=2), f"verdict=giveup reason=wrong_pr expected=other actual=topic {URL}")
        self.answers["graphql"] = pull(baseRef={"target": {"oid": OTHER}})
        self.answers |= {place: {"files": [{"filename": name} for name in "dcbax"]}, f"{BASE}/pulls/7/files?per_page=100": [{"filename": name} for name in "abcde"]}
        self.assertEqual(self.once(), f"verdict=base_moved base=main moved_to={OTHER} files=4 sample=a,b,c head={HEAD}")
        self.assertIn("still_waiting", self.once(code=3))
        self.answers["graphql"] = pull()
        self.assertIn("still_waiting", self.once(code=3))

    def test_a_failed_comparison_is_made_again(self):
        place = f"{BASE}/compare/{TIP}...{OTHER}"
        self.assertIn("still_waiting", self.once(code=3))
        self.answers["graphql"] = pull(baseRef={"target": {"oid": OTHER}})
        self.answers |= {place: {"fail": "HTTP 502"}, f"{BASE}/pulls/7/files?per_page=100": [{"filename": "a\nb"}]}
        self.assertIn("still_waiting", self.once(code=3))
        self.answers[place] = {"turns": [{"fail": "HTTP 502"}, {"ok": {"files": [{"filename": "a\nb"}]}}]}
        self.assertIn("files=1 sample='a\\nb' ", self.watch("--timeout", "60", "--interval", "0"))
        self.answers["graphql"] = pull()
        self.assertIn("still_waiting", self.once(code=3))

    def test_two_watches_report_a_change_once(self):
        place = f"{BASE}/compare/{TIP}...{OTHER}"
        self.assertIn("still_waiting", self.once(code=3))
        self.answers["graphql"] = pull(baseRef={"target": {"oid": OTHER}})
        self.answers |= {place: {"ok": {"files": [{"filename": "a"}]}, "meanwhile": OTHER}, f"{BASE}/pulls/7/files?per_page=100": [{"filename": "a"}]}
        self.assertIn("still_waiting", self.once(code=3))

    def read(self, *cases):
        for found, said, code in cases:
            with self.subTest(found=found):
                self.assertEqual(self.once(*(remark(i, body) for i, body in enumerate(found)), code=code).strip(), said)

    def test_answers_of_a_review(self):
        self.read(
            ([DONE], f"verdict=review_done actionable=2 {ENDS} stale_risk=1", 0),
            ([f"No actionable comments were generated {HEAD}"], f"verdict=review_done actionable=0 {ENDS} stale_risk=0", 0),
            (["Actionable comments posted: 0\nOutside diff range comments (3)"], f"verdict=review_done actionable=3 outside=3 {ENDS} stale_risk=1", 0),
            (["Outside diff range comments (1)"], f"verdict=review_done actionable=1 outside=1 {ENDS} stale_risk=1", 0),
            (["#### Actionable comments posted: [18](<https://x/y>)"], f"verdict=review_done actionable=18 {ENDS} stale_risk=1", 0),
            ([LAYOUT], f"verdict=review_done actionable=2 outside=2 {ENDS} stale_risk=1", 0),
            ([LAYOUT.replace("Outside diff", "Additional comments")], f"verdict=review_done actionable=0 {ENDS} stale_risk=1", 0),
            ([f"{SKIPPED}\n## Draft PR not reviewed"], f"verdict=review_skipped reason=not_automatic head={HEAD}", 0),
            ([f"{SKIPPED}\nAuto reviews are disabled"], f"verdict=review_skipped reason=auto_reviews_disabled head={HEAD}", 0),
            ([f"{SKIPPED}\nToo many files"], f"verdict=review_skipped reason=too_many_files head={HEAD}", 0),
            (["Too many files"], f"verdict=review_skipped reason=too_many_files head={HEAD}", 0),
            (["Already reviewed the last commit"], f"verdict=review_unread unparsed_bot_comments=0 head={HEAD}", 0),
            (["<!-- x -->\n\nA new wording", "Already reviewed the last commit"], f"verdict=review_unread unparsed_bot_comments=1 unparsed_sample='A new wording' head={HEAD}", 0),
        )

    def test_the_newest_answer_counts(self):
        self.read(
            (["Action failed\n\nReview failed"], f"verdict=review_failed head={HEAD}", 5),
            ([f"{DONE}\nAdd rate limiting"], f"verdict=review_done actionable=2 {ENDS} stale_risk=1", 0),
            ([DONE, "Auto reviews are disabled"], f"verdict=review_done actionable=2 {ENDS} stale_risk=1", 0),
            ([DONE, "Already reviewed the last commit"], f"verdict=review_done actionable=2 {ENDS} stale_risk=0", 0),
            ([f"{DONE} {HEAD}\nToo many files"], f"verdict=review_done actionable=2 {ENDS} stale_risk=1", 0),
            ([DONE, "Currently processing new changes"], f"{WAITING}inprogress", 3),
            ([DONE, "Review triggered"], f"{WAITING}inprogress", 3),
        )

    def test_what_keeps_it_waiting(self):
        self.read(
            (["Hello there"], f"{WAITING}none unparsed_bot_comments=1 unparsed_sample='Hello there'", 3),
            (["<!-- only -->"], f"{WAITING}none unparsed_bot_comments=1", 3),
            ([LIMIT], f"{WAITING}none blocked=ratelimit retry_at=2027-01-01T11:05:00Z credits_offered=1", 3),
            (["This reply is rate limited"], f"verdict=rate_limited head={HEAD}", 4),
            ([f"{SKIPPED}\nThis reply is rate limited."], f"verdict=rate_limited head={HEAD}", 4),
            (["Review limit reached"], f"verdict=rate_limited head={HEAD}", 4),
            (["Review limit reached. Wait 9999999999 days"], f"verdict=rate_limited head={HEAD}", 4),
            (["Review limit reached. Wait 9999999999999999999999 days"], f"verdict=rate_limited head={HEAD}", 4),
        )
        out = self.once(remark(1, LIMIT, at="2199-01-01T00:00:00Z"), code=4)
        self.assertRegex(out, rf"^verdict=rate_limited head={HEAD} retry_in=\d+s retry_at=2199-01-01T01:05:00Z credits_offered=1$")

    def test_what_is_older_than_the_push(self):
        done, noon = "No actionable comments were generated", "2027-01-01T12:00:00Z"
        self.assertEqual(self.once(remark(1, done), code=3, after=noon), "verdict=still_waiting elapsed=0s bot=stale")
        self.assertIn("review_done actionable=0", self.once(remark(1, done, edited="2027-01-01T13:00:00Z"), after=noon))
        self.assertIn("stale_risk=0", self.once(remark(1, done, at="2027-01-01T13:00:00Z"), after=noon))
        edited = remark(1, "Currently reviewing", edited="2027-01-01T11:00:00Z")
        self.assertIn("bot=inprogress", self.once(edited, remark(2, done, at="2027-01-01T10:30:00Z"), code=3))
        limits = remark(1, LIMIT, at="2027-01-01T08:00:00Z"), remark(2, "Review limit reached", at="2027-01-01T10:00:00Z")
        self.assertEqual(self.once(*limits, code=4), f"verdict=rate_limited head={HEAD} credits_offered=1")
        self.assertIn("bot=none", self.once(remark(1, "This job hit a rate limit", "ci[bot]"), code=3))
        self.assertIn("bot=none", self.once(remark(1, done, "not-coderabbit"), code=3))
        failed = remark(1, "Review failed.")
        self.assertIn("review_failed", self.once(failed, remark(2, "@coderabbitai review", "ada", "2027-01-01T09:00:00Z"), code=5))
        self.assertIn("still_waiting elapsed=0s bot=none", self.once(failed, remark(2, "@coderabbitai full review", "ada", noon), code=3))
        self.ask("pr", "watch", "7", "--repo", HUB, "--after", "noon", code=1, error="--after needs a time such as 2027-01-02T10:00:00Z")

    def test_people(self):
        quick = ["--timeout", "3", "--interval", "0", "--ignore", "Helper, other"]
        known = [remark(1, "Earlier", "ada"), remark(2, "x", "helper"), remark(3, "@coderabbitai pause", "bob")]
        self.answers |= {REVIEWS: [], COMMENTS: {"turns": [{"ok": known}, {"ok": [*known, remark(4, "Stop", "eve")]}]}}
        self.assertEqual(self.watch(*quick), f"verdict=human_activity author=eve unresolved=0 {URL}")
        self.remarks()
        self.answers["graphql"] = {"turns": [{"ok": pull()}, {"ok": pull(page([thread(1)]))}]}
        self.assertEqual(self.watch(*quick), f"verdict=new_threads unresolved=1 was=0 {URL}")
        self.answers["graphql"] = pull()
        for states, code in ((["APPROVED"], 0), (["CHANGES_REQUESTED", "APPROVED"], 0), (["APPROVED", "CHANGES_REQUESTED"], 3), (["CHANGES_REQUESTED"], 3), ([], 3)):
            with self.subTest(states=states):
                self.answers[REVIEWS] = [{"user": {"login": "helper[bot]"}, "state": "APPROVED", "submitted_at": "2027-01-01T10:00:00Z", "body": ""}]
                self.answers[REVIEWS] += [{"user": {"login": "ada"}, "state": state, "submitted_at": "2027-01-01T10:00:00Z", "body": ""} for state in states]
                out = self.watch("--timeout", "0", "--reviewers", "human", code=code)
                if not code:
                    self.assertEqual(out, f"verdict=approved unresolved=0 merge_state=clean {URL}")

    def test_a_forge_that_does_not_answer(self):
        self.answers["graphql"] = {"fail": "HTTP 401"}
        self.assertEqual(self.watch("--interval", "0", code=2), "verdict=giveup reason=forge_error error='gh failed: HTTP 401' repo=github.com/owner/name\n")
        self.assertEqual(self.watch("--timeout", "0", code=3), "verdict=still_waiting elapsed=0s repo=github.com/owner/name\n")
        self.answers["graphql"] = {"turns": [{"ok": pull(baseRef={"target": {"oid": tip}})} for tip in (TIP, OTHER, TIP)]}
        self.assertIn("still_waiting", self.watch("--timeout", "1", "--interval", "0", code=3))

    def test_refusals(self):
        self.ask("pr", "watch", "x", "--repo", HUB, code=64, error="x is not a PR number")
        self.ask("pr", "watch", "7", "--repo", "owner/name", code=64, error="Name the whole repository with --repo HOST/OWNER/NAME")
        self.ask("pr", "watch", "7", "--repo", HUB, "--reviewers", "ada", code=64, error="--reviewers takes coderabbit, human or none")
        self.assertEqual(self.ours("forge", "squash", "other").returncode, 2)

    def test_gitlab(self):
        place = f"{PROJECT}/merge_requests/7"
        request = {"iid": 7, "web_url": "u", "sha": HEAD, "source_branch": "topic", "target_branch": "main", "state": "opened", "detailed_merge_status": "mergeable"}
        branch = f"{PROJECT}/repository/branches/main"
        self.answers = {
            f"{place}?include_rebase_in_progress=true": request, f"{place}/discussions?per_page=100": [], branch: {"commit": {"id": TIP}},
            f"{place}/notes?per_page=100&sort=asc&order_by=created_at": [], f"{place}/approvals": {"approved_by": []},
            f"{PROJECT}/repository/compare?from={TIP}&to={OTHER}&straight=true": {"diffs": [{"new_path": "b", "old_path": "a"}]},
            f"{place}/diffs?per_page=100": [{"new_path": "a", "old_path": "a"}],
        }
        args = ["--forge", "gitlab", "--timeout", "0", "--reviewers", "none"]
        self.assertEqual(self.watch(*args, repo=LAB, code=3), f"verdict=still_waiting elapsed=0s bot=none repo={LAB} url=u\n")
        self.answers[branch] = {"commit": {"id": OTHER}}
        self.assertEqual(self.watch(*args, repo=LAB), f"verdict=base_moved base=main moved_to={OTHER} files=1 sample=a head={HEAD} repo={LAB} url=u\n")
