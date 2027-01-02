import json

from test_gitruvius import ROOT
from test_forge import HEAD, HUB, LAB, PROJECT, TIP, Forge, page, pull, note, thread

BASE = "repos/owner/name"
LOST = "{} lost the reply, so the change may have happened. Look before you send it again."
SUMMARY = "## Summary by CodeRabbit\n\n* **New**: more\n"
WALK = f"<!-- This is an auto-generated comment: summarize by coderabbit.ai -->\n\n{SUMMARY}\n<!-- end of auto-generated comment: summarize by coderabbit.ai -->"


class Change(Forge):
    def setUp(self):
        super().setUp()
        self.answers = {"graphql": pull(page([thread(1)])), f"{PROJECT}/merge_requests/7/discussions?per_page=100": [{"id": "d1", "notes": [note("ada", "x")]}]}

    def lab(self, action, *args, **options):
        return self.pr(action, "--forge", "gitlab", *args, repo=LAB, **options)

    def sent(self):
        """Every request that changes something: method, place and fields."""
        out = []
        for _, args, _ in self.calls():
            fields = [args[i + 1] for i, arg in enumerate(args) if arg in ("-f", "-F")]
            if "--method" in args:
                out.append((args[args.index("--method") + 1], args[-1], dict(field.split("=", 1) for field in fields)))
            elif any("mutation" in field for field in fields):
                out.append(("MUTATION", fields[0].split("{")[1].split("(")[0], dict(field.split("=", 1) for field in fields[1:])))
        return out


class Refusals(Change):
    def test_nothing_is_sent_without_a_whole_address(self):
        for args in (["merge", "7", "--head", HEAD], ["comment", "7", "Done"], ["create", "--head", "a", "--base", "b", "--title", "c"], ["rebase", "7"]):
            for repo in ([], ["--repo", "owner/name"]):
                self.ask("pr", *args, *repo, code=64, error="Name the whole repository with --repo HOST/OWNER/NAME")
        for args in (["resolve", "7"], ["reply", "7", "--body-file", "x"]):
            self.assertEqual(self.ours("pr", *args, "--repo", HUB).returncode, 2)
        self.ask("pr", "rebase", "x", "--repo", HUB, code=64, error="x is not a PR number")
        for head in ([], ["--head", "abc"], ["--head", "main"]):
            self.pr("merge", *head, code=64, error="Name the reviewed commit with --head and its full ID")
        self.assertEqual(self.calls(), [])

    def test_text_that_is_never_posted(self):
        for text, code, says in (
            ("@coderabbitai review --use-credits", 3, "--use-credits"), ("x --PAID", 3, "--paid"), ("--creditsx and --credits.", 3, "--credits"),
        ):
            error = f"Refusing to post {says} because it spends credits. Only the owner can do that, on the forge"
            self.ask("pr", "comment", "7", "--repo", HUB, "--", text, code=code, error=error)
        for action in (["set-body", "7"], ["create", "--head", "a", "--base", "b", "--title", "c"]):
            self.write("text", "Pay with --paid\n\n@CodeRabbitAI review --paid\n")
            self.ask("pr", *action, "--repo", HUB, "--body-file", "text", code=3, error="Refusing to post --paid because it spends credits. Only the owner can do that, on the forge")
        for text in ("/tmp/reply.md", " ~/reply.md\n", "./x", "../x/y"):
            self.pr("comment", text, code=1, error="Refusing to post a path as the text. Use --body-file to post what the file holds")
        empty = "There is no text to post. Give it after the number, as - for the standard input, or with --body-file"
        for args in ([], [" \n"], ["-"]):
            self.pr("comment", *args, code=1, error=empty)
        self.pr("comment", "--body-file", "none", code=1, error="Cannot read none")
        self.write("long", "x" * 120000)
        self.pr("comment", "--body-file", "long", code=1, error="The text is too long")
        self.pr("comment", "text", "--body-file", "long", code=1, error="Give the text or --body-file, not both")
        self.write("raw", b"\xff")
        self.pr("comment", "--body-file", "raw", code=1, error="Cannot read raw")
        self.assertEqual(self.calls(), [])

    def test_a_refusal_is_final_and_a_lost_reply_is_not(self):
        place = f"{BASE}/issues/7/comments"
        for answer, code, says in (
            ({"fail": "gh: Forbidden (HTTP 403)"}, 1, "gh failed: gh: Forbidden (HTTP 403)"), ({"fail": "dial tcp: lookup github.com"}, 1, "gh failed: dial tcp: lookup github.com"),
            ({"fail": "gh: Bad Gateway (HTTP 502)"}, 4, f"{LOST.format('gh')} gh: Bad Gateway (HTTP 502)"), ({"fail": "HTTP 408"}, 4, f"{LOST.format('gh')} HTTP 408"),
            ({"fail": "connection reset"}, 4, f"{LOST.format('gh')} connection reset"), ({"text": "{"}, 4, f"{LOST.format('gh')} {{"),
        ):
            with self.subTest(answer=answer):
                self.answers[place] = answer
                self.pr("comment", "Done", code=code, error=says)
                self.assertEqual(self.sent(), [("POST", place, {"body": "Done"})])

    def test_the_operator_contract(self):
        cases = json.loads((ROOT / "contracts/operations/cases.json").read_text())["cases"]
        cases = [case for case in cases if case["steps"][0]["helper"].endswith("prctl.py")]
        self.assertEqual(len(cases), 6)
        for case in cases:
            with self.subTest(case["id"]):
                (step,), wanted = case["steps"], case.get("expect", case["steps"])[0]
                repo = step["args"][:2] if step["args"][0] == "--repo" else []
                action = step["args"][len(repo):]
                head = ["--head", HEAD] if case["id"] == "merge-reply-lost" else []
                self.answers = {place.split(" ")[1]: reply for place in wanted["writes"] for reply in step["replies"] if "fail" in reply}
                self.answers["repos/example-owner/example/pulls/1"] = {"merged": False, "head": {"sha": HEAD, "ref": "topic", "repo": {"id": 5}}, "base": {"repo": {"id": 5}}}
                result = self.ask("pr", *action, *repo, *head, code=wanted["exit"], error=None)
                self.assertEqual([f"{method} {place}" for method, place, _ in self.sent()], wanted["writes"], result)
                self.assertEqual(len(self.calls()) > len(wanted["writes"]) + 1, "reads_back" in wanted)


class Conversations(Change):
    def test_comment(self):
        self.answers |= {f"{BASE}/issues/7/comments": {"id": 1}, f"{PROJECT}/merge_requests/7/notes": {"id": 1}}
        self.write("text", "# Title\n@file and a=b\n")
        self.assertEqual(self.pr("comment", "--body-file", "text"), "posted\n")
        self.assertEqual(self.sent(), [("POST", f"{BASE}/issues/7/comments", {"body": "# Title\n@file and a=b\n"})])
        self.typed = "- typed\n"
        self.assertEqual(self.pr("comment", "-"), "posted\n")
        self.assertEqual(self.sent()[0][2], {"body": "- typed\n"})
        self.assertEqual(self.lab("comment", "See /tmp/x"), "posted\n")
        self.assertEqual(self.sent(), [("POST", f"{PROJECT}/merge_requests/7/notes", {"body": "See /tmp/x"})])

    def test_reply_and_resolve(self):
        self.answers["graphql t=T1"] = {"data": {}}
        for args, done, change in ((["reply", "T1", "Done"], "replied\n", ("MUTATION", "addPullRequestReviewThreadReply", {"t": "T1", "b": "Done"})),
                                   (["resolve", "T1"], "resolved\n", ("MUTATION", "resolveReviewThread", {"t": "T1"}))):
            self.assertEqual(self.pr(*args), done)
            self.assertEqual(self.sent(), [change])
        self.pr("reply", "T9", "Done", code=1, error="There is no thread T9 in 7")
        self.assertEqual(self.sent(), [])
        place = f"{PROJECT}/merge_requests/7/discussions/d1"
        self.answers |= {f"{place}/notes": {}, place: {}}
        self.assertEqual(self.lab("reply", "d1", "Done"), "replied\n")
        self.assertEqual(self.sent(), [("POST", f"{place}/notes", {"body": "Done"})])
        self.assertEqual(self.lab("resolve", "d1"), "resolved\n")
        self.assertEqual(self.sent(), [("PUT", place, {"resolved": "true"})])
        self.answers[place] = {"fail": "EOF"}
        self.lab("resolve", "d1", code=4, error=f"{LOST.format('glab')} EOF")
        self.answers[f"{PROJECT}/merge_requests/7/discussions?per_page=100"] = [{"id": "d1", "notes": [note("ada", "x", resolved=True)]}]
        self.assertEqual(self.lab("resolve", "d1"), "resolved\n")

    def test_review_comment(self):
        self.answers |= {f"{BASE}/pulls/7/comments": {}, f"{PROJECT}/merge_requests/7/discussions": {},
                         f"{PROJECT}/merge_requests/7": {"diff_refs": {"base_sha": "1", "start_sha": "2", "head_sha": "3"}}}
        args = ["review-comment", "Why?", "--file", "a.py", "--line", "3"]
        self.assertEqual(self.pr(*args), "posted\n")
        self.assertEqual(self.sent(), [("POST", f"{BASE}/pulls/7/comments", {"commit_id": HEAD, "path": "a.py", "line": "3", "side": "RIGHT", "body": "Why?"})])
        self.assertEqual(self.lab(*args), "posted\n")
        self.assertEqual(self.sent(), [("POST", f"{PROJECT}/merge_requests/7/discussions", {
            "body": "Why?", "position[position_type]": "text", "position[base_sha]": "1", "position[start_sha]": "2", "position[head_sha]": "3",
            "position[new_path]": "a.py", "position[old_path]": "a.py", "position[new_line]": "3"})])
        self.answers[f"{PROJECT}/merge_requests/7"] = {"diff_refs": None}
        self.lab(*args, code=1, error="GitLab has no diff for 7. Try pr refresh-diff")
        self.pr("review-comment", "Why?", "--file", "a.py", code=1, error="A review comment needs --file and --line")

    def test_trigger(self):
        statuses, place = f"{BASE}/commits/{HEAD}/statuses?per_page=100", f"{BASE}/issues/7/comments"
        self.answers |= {statuses: [], place: {}}
        for args, name, text in (([], "coderabbit", "@coderabbitai review"), (["coderabbit-full"], "coderabbit-full", "@coderabbitai full review")):
            self.assertEqual(self.pr("trigger", *args), f"triggered {name}\n")
            self.assertEqual(self.sent(), [("POST", place, {"body": text})])
        self.answers[statuses] = [{"context": "CodeRabbit", "state": "pending", "created_at": "2999-01-01T00:00:00Z"}]
        self.assertEqual(self.pr("trigger"), f"skipped: CodeRabbit is already reviewing {HEAD[:12]} since 2999-01-01T00:00:00Z\n")
        self.assertEqual(self.sent(), [])
        self.assertEqual(self.pr("trigger", "--force"), "triggered coderabbit\n")
        self.pr("trigger", "other", code=1, error="There is no request for other. Use coderabbit or coderabbit-full")


class Requests(Change):
    def test_create(self):
        self.write("text", "Why\n")
        args = ["create", "--head", "topic", "--base", "main", "--title", "A = b"]
        self.answers |= {f"{BASE}/pulls": {"number": 12}, f"{PROJECT}/merge_requests": {"iid": 13}}
        self.assertEqual(self.ask("pr", *args, "--repo", HUB, "--body-file", "text"), "12\n")
        fields = {"title": "A = b", "head": "topic", "base": "main", "body": "Why\n", "draft": "false"}
        self.assertEqual(self.sent(), [("POST", f"{BASE}/pulls", fields)])
        self.assertEqual(self.ask("pr", *args, "--repo", LAB, "--forge", "gitlab", "--draft"), "13\n")
        self.assertEqual(self.sent(), [("POST", f"{PROJECT}/merge_requests", {
            "source_branch": "topic", "target_branch": "main", "title": "Draft: A = b", "description": "", "remove_source_branch": "true"})])
        self.ask("pr", *args[:-2], "--repo", HUB, code=1, error="A new PR needs --head, --base and --title")
        self.answers[f"{BASE}/pulls"] = {"ok": {}}["ok"]
        self.ask("pr", *args, "--repo", HUB, code=1, error="gh gave an unreadable answer")
        query = f"{BASE}/pulls?state=open&head=owner%3Atopic&base=main"
        for answer, listing, code, out in (("HTTP 422", [], 1, ""), ("EOF", [{"number": 12}], 0, "12\n"), ("EOF", [], 4, ""), ("EOF", None, 4, "")):
            with self.subTest(answer=answer, listing=listing):
                self.answers |= {f"{BASE}/pulls": {"fail": answer}, query: listing}
                error = "gh failed: HTTP 422" if code == 1 else f"{LOST.format('gh')} EOF" if code else ""
                self.assertEqual(self.ask("pr", *args, "--repo", HUB, code=code, error=error), out)

    def test_set_body_keeps_what_the_reviewer_wrote(self):
        place = f"{BASE}/pulls/7"
        for old, kept in (("Old", []), (None, []), (f"Old\n{WALK}", [WALK]), (f"Old\r\n\r\n{SUMMARY}\n## Mine\ntext", [SUMMARY.strip()]), (f"{SUMMARY}#### Next", [SUMMARY.strip()]),
                          (SUMMARY, [SUMMARY.strip()]), (WALK.split("<!-- end")[0], [SUMMARY.strip()])):
            with self.subTest(old=old):
                self.answers[place] = {"body": old}
                self.assertEqual(self.pr("set-body", "New  \n"), f"updated, kept {len(kept)} sections of the reviewer\n" if kept else "updated\n")
                self.assertEqual(self.sent(), [("PATCH", place, {"body": "\n\n".join(["New", *kept]) + "\n" if kept else "New  \n"})])
        self.answers[place] = {"body": f"{SUMMARY}@coderabbitai review --use-credits"}
        self.pr("set-body", "New", code=3, error="Refusing to post --use-credits because it spends credits. Only the owner can do that, on the forge")
        self.assertEqual(self.sent(), [])
        self.answers[place] = {"body": WALK}
        self.assertEqual(self.pr("set-body", "New", "--drop-bot-sections"), "updated\n")
        self.assertEqual(self.pr("set-body", f"New {WALK}"), "updated\n")
        self.answers[f"{PROJECT}/merge_requests/7"] = {"description": "Old"}
        self.assertEqual(self.lab("set-body", "See --paid"), "updated\n")
        self.assertEqual(self.sent(), [("PUT", f"{PROJECT}/merge_requests/7", {"description": "See --paid"})])

    def test_rebase(self):
        self.answers |= {f"{BASE}/pulls/7/update-branch": {}, f"{PROJECT}/merge_requests/7/rebase": {"text": ""}}
        self.assertEqual(self.pr("rebase"), "requested\n")
        self.assertEqual(self.sent(), [("PUT", f"{BASE}/pulls/7/update-branch", {})])
        self.assertEqual(self.lab("rebase"), "requested\n")
        self.assertEqual(self.pr("refresh-diff"), "not needed on github\n")
        self.assertEqual(self.calls(), [])

    def test_refresh_diff_opens_the_request_again(self):
        place = f"{PROJECT}/merge_requests/7"
        self.answers[place] = {"turns": [{"ok": {"state": state}} for state in ("opened", "closed", "opened", "opened")]}
        self.assertEqual(self.lab("refresh-diff"), "diff recomputed\n")
        self.assertEqual([fields for _, _, fields in self.sent()], [{"state_event": "close"}, {"state_event": "reopen"}])
        self.answers[place] = {"state": "merged"}
        self.lab("refresh-diff", code=1, error="Merge request 7 is not open")
        self.assertEqual(self.sent(), [])

    def test_refresh_diff_never_opens_twice_unless_it_is_closed(self):
        place, lost = f"{PROJECT}/merge_requests/7", {"fail": "EOF"}
        opened, closed = {"ok": {"state": "opened"}}, {"ok": {"state": "closed"}}
        for turns, events, code in (
            ([opened, closed, opened, lost, opened], ["close", "reopen"], 0), ([opened, closed, lost, closed, opened, opened], ["close", "reopen", "reopen"], 0),
            ([opened, lost, closed, opened, opened], ["close", "reopen"], 0), ([opened, lost, opened], ["close"], 4), ([opened, lost, lost], ["close"], 4),
            ([opened, opened, closed, opened, opened], ["close", "reopen"], 0), ([opened, opened, opened], ["close"], None), ([opened, {"ok": {}}, lost], ["close"], None),
        ):
            with self.subTest(turns=turns):
                self.answers[place] = {"turns": turns}
                self.lab("refresh-diff", code=4 if code is None else code, error=f"{LOST.format('glab')} EOF" if code else "GitLab did not confirm that it closed merge request 7" if code is None else "")
                self.assertEqual([fields["state_event"] for _, _, fields in self.sent()], events)


class Merge(Change):
    def setUp(self):
        super().setUp()
        self.place, self.ref = f"{BASE}/pulls/7/merge", f"{BASE}/git/ref/heads/a/b"
        self.found = {"merged": False, "head": {"sha": HEAD, "ref": "a/b", "repo": {"id": 5}}, "base": {"repo": {"id": 5, "node_id": "R5"}}}
        self.gone = ("MUTATION", "updateRefs", {"r": "R5", "n": "refs/heads/a/b", "o": HEAD, "z": "0" * 40})
        self.answers |= {f"{BASE}/pulls/7": self.found, self.place: {"merged": True, "sha": TIP}, "graphql": {"data": {"updateRefs": {"clientMutationId": None}}}}

    def merge(self, *args, **options):
        return self.pr("merge", "--head", HEAD, *args, **options)

    def test_github(self):
        put = ("PUT", self.place, {"sha": HEAD, "merge_method": "merge"})
        self.assertEqual(self.merge(), f"MERGED {TIP[:9]}\n")
        self.assertEqual(self.sent(), [put, self.gone])
        self.assertEqual(self.merge("--squash", "--keep-branch"), f"MERGED {TIP[:9]}\n")
        self.assertEqual(self.sent(), [("PUT", self.place, {"sha": HEAD, "merge_method": "squash"})])
        self.answers["graphql"] = {"fail": "EOF"}
        for answer, said in (({"object": {"sha": TIP}}, ", kept branch a/b: it has newer commits"), ({"object": {"sha": HEAD}}, f", kept branch a/b: {LOST.format('gh')} EOF"),
                             ({"fail": "HTTP 404"}, ""), ({"fail": "EOF"}, f", branch a/b may still exist: {LOST.format('gh')} EOF")):
            with self.subTest(answer=answer):
                self.answers[self.ref] = answer
                self.assertEqual(self.merge(), f"MERGED {TIP[:9]}{said}\n")
                self.assertEqual(self.sent(), [put, self.gone])
        for other in ({"id": 6}, None):
            self.found["head"]["repo"] = other
            self.assertEqual(self.merge(), f"MERGED {TIP[:9]}, kept the branch of the fork\n")
            self.assertEqual(self.sent(), [put])
        self.answers[self.place] = {"merged": False, "message": "Not ready"}
        self.merge(code=1, error="The forge did not merge 7: Not ready")
        self.answers[self.place] = {"fail": "gh: Head branch was modified. (HTTP 409)"}
        self.merge(code=1, error="gh failed: gh: Head branch was modified. (HTTP 409)")
        self.assertEqual(self.sent(), [put])

    def test_a_lost_reply_is_read_back(self):
        self.answers[self.place] = {"fail": "timeout awaiting response headers"}
        lost = f"{LOST.format('gh')} timeout awaiting response headers"
        self.merge("--keep-branch", code=4, error=lost)
        self.assertEqual(len(self.sent()), 1)
        self.found |= {"merged": True, "merge_commit_sha": TIP}
        self.assertEqual(self.merge("--keep-branch"), f"MERGED {TIP[:9]}\n")
        self.assertEqual(len(self.sent()), 1)
        self.found["head"]["sha"] = TIP
        self.merge("--keep-branch", code=4, error=lost)

    def test_gitlab(self):
        place = f"{PROJECT}/merge_requests/7/merge"
        for answer, out in (({"state": "merged", "merge_commit_sha": TIP}, TIP[:9]), ({"state": "merged", "squash_commit_sha": TIP}, TIP[:9]), ({"state": "merged"}, "")):
            self.answers[place] = answer
            self.assertEqual(self.lab("merge", "--head", HEAD), f"MERGED {out}\n")
        self.assertEqual(self.sent(), [("PUT", place, {"sha": HEAD, "squash": "false", "should_remove_source_branch": "true"})])
        self.answers[place] = {"state": "opened", "merge_error": "Conflict"}
        self.lab("merge", "--head", HEAD, "--squash", "--keep-branch", code=1, error="The forge did not merge 7: Conflict")
        self.assertEqual(self.sent()[0][2], {"sha": HEAD, "squash": "true", "should_remove_source_branch": "false"})
        self.answers[place] = {"fail": "EOF"}
        self.lab("merge", "--head", HEAD, code=4, error=f"{LOST.format('glab')} EOF")
        self.answers[f"{PROJECT}/merge_requests/7"] = {"state": "merged", "sha": HEAD, "merge_commit_sha": TIP}
        self.assertEqual(self.lab("merge", "--head", HEAD), f"MERGED {TIP[:9]}\n")
