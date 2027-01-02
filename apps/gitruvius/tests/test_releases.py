import json
import re
import shutil
import sys

from test_gitruvius import Parity

PUBLISH = "jobs:\n  publish:\n    steps:\n      - uses: softprops/action-gh-release@v2\n"


def rows(text):
    found = [dict(re.findall(r'(\w+)=("[^"]*"|\S*)', line)) for line in text.splitlines()]
    return [{key: value.strip('"') for key, value in row.items()} for row in found]


class Commands(Parity):
    def setUp(self):
        super().setUp()
        self.git("rm", "-qr", ".")

    def answer(self, *args, code=0, error=""):
        result = self.ours(*args)
        self.assertEqual((result.returncode, result.stderr), (code, error), result.stdout)
        return rows(result.stdout)


class Versions(Commands):
    def test_discover(self):
        none = [{"result": "none", "hint": "no repo release machinery found; fall back to 'locations'"}]
        self.assertEqual(self.answer("version", "discover", code=1), none)
        for name, text in {
            "src/release.py": "", "scripts/build.sh": "", "mise-tasks/lint": "", ".claude/skills/release/notes.md": "",
            "mise.toml": "[tools]\n[tasks.test]\n[env]\n", "package.json": '{"scripts": ["release"]}',
            "Makefile": "RELEASE := 1\nrelease-notes = x\n\trelease: x\nall:\n", "justfile": "version := '1'\nrelease arg='x':\ntag\n",
        }.items():
            self.write(name, text)
        self.assertEqual(self.answer("version", "discover", code=1), none)
        self.write("package.json", "{not json")
        self.assertEqual(self.answer("version", "discover", code=1), none)
        for name, text in {
            ".claude/skills/release/SKILL.md": "", "mise-tasks/release": "", "scripts/bump.sh": "", "bin/publish": "", "tools/Tag": "", "tools/stage.sh": "", "bin/vintage": "",
            "mise.toml": '[tasks.release]\n[tasks."bump:minor"]\n[tasks.release.env]\n[tasks."release]\n', ".config/mise.toml": "[tasks.tag]\n",
            "package.json": '{"scripts": {"test": "x", "bump:minor": "y", "release": "z"}}',
            "Makefile": "release: build\nrelease.all::\n", ".justfile": "release version:\nbump:\n", "cliff.toml": "", "release.toml": "",
        }.items():
            self.write(name, text)
        found = self.answer("version", "discover")
        self.assertEqual([(row.get("kind"), row.get("name")) for row in found], [
            ("project-skill", "release"), ("mise-task", "release"), ("mise-task", "release"), ("mise-task", "bump:minor"), ("mise-task", "tag"),
            ("npm-script", "bump:minor"), ("npm-script", "release"), ("make-target", "release"), ("make-target", "release.all"),
            ("just-recipe", "release"), ("just-recipe", "bump"), ("script", "bump.sh"), ("script", "publish"), ("script", "Tag"),
            ("tool-config", "cargo-release"), ("tool-config", "git-cliff (changelog)"), (None, None),
        ])
        self.assertEqual(found[1], {"kind": "mise-task", "name": "release", "path": "mise-tasks/release", "hint": "mise run release"})
        self.assertEqual(found[13], {"kind": "script", "name": "Tag", "path": "tools/Tag", "hint": "./tools/Tag"})
        self.assertEqual(found[-1], {"result": "found", "count": "16"})

    def test_locations_and_verify(self):
        self.assertEqual(self.answer("version", "locations", "1.2.3", code=1), [{"result": "none", "version": "1.2.3"}])
        self.write("sub/Cargo.lock", "1.2.3\n1.2.3\n")
        self.write("docs/CHANGELOG.md", "1.2.3\n")
        self.commit("generated")
        self.assertEqual(self.answer("version", "verify", "1.2.3"), [{"result": "clean", "version": "1.2.3"}])
        self.write("a:b.json", '  "Version": "1.2.3",\r\n')
        self.write("long.txt", "x\n" + "é" * 90 + "1.2.3\n")
        self.write("blob", b"\0 1.2.3\n")
        self.write("other", "1x2x3\n")
        self.commit("files")
        self.assertEqual(self.answer("version", "locations", "1.2.3"), [
            {"kind": "edit", "path": "a:b.json", "hits": "1"},
            {"kind": "changelog", "path": "docs/CHANGELOG.md", "hits": "1", "hint": "handled as the changelog, not a bump"},
            {"kind": "edit", "path": "long.txt", "hits": "1"},
            {"kind": "regenerate", "path": "sub/Cargo.lock", "hits": "2", "hint": "cargo update -w"}, {"result": "found", "files": "4"},
        ])
        result = self.ours("version", "verify", "1.2.3")
        self.assertEqual(result.returncode, 1)
        self.assertIn('stale=a:b.json line="1:  "Version": "1.2.3","\n', result.stdout)
        self.assertIn(f"stale=long.txt line=2:{'é' * 78}\n", result.stdout)
        self.assertTrue(result.stdout.endswith("result=STALE files=2\n"))
        for name in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock", "Gemfile.lock", "composer.lock",
                     "CHANGELOG.rst", "CHANGES.md", "NEWS.md", "HISTORY.md"):
            self.write(name, "4.5.6")
        self.commit("lock files")
        self.assertEqual({row.get("kind") for row in self.answer("version", "locations", "4.5.6")}, {"regenerate", "changelog", None})
        self.answer("version", "verify", "4.5.6")
        self.answer("version", "verify", "--", "-O=x")
        for args in (["locations"], ["locations", ""], ["verify", "1", "2"], ["discover", "1"]):
            self.assertEqual(self.ours("version", *args).returncode, 2)
        shutil.rmtree(self.repo / ".git")
        self.assertIn("git grep failed: fatal", self.ours("version", "verify", "1.2.3").stderr)


class Preflight(Commands):
    def check(self, trigger, tag="v1.2.3", text=PUBLISH, **options):
        self.write(".github/workflows/release.yml", f"{trigger}\n{text}")
        return self.answer("release", "preflight", tag, **options)

    def chosen(self, triggers, tag):
        """The answer for each trigger, from one run over one workflow file per trigger."""
        shutil.rmtree(self.repo / ".github", ignore_errors=True)
        for number, trigger in enumerate(triggers):
            self.write(f".github/workflows/{number:02}.yml", trigger)
        answers = [row["matches"] for row in rows(self.ours("release", "preflight", tag).stdout) if "workflow" in row]
        self.assertEqual(len(answers), len(triggers))
        return [answer == "yes" for answer in answers]

    def test_which_tags_start_a_workflow(self):
        cases = (
            ("on:\n  push:\n    tags:\n      - 'v*'\n  workflow_dispatch:", True), ("on: {push: {tags: ['rel-*', \"v*\"]}}", True),
            ("on:\n  push:\n    # only releases\n    tags:   # here\n    - v*  # all", True), ("on: {push: {tags: v*}}", True),
            ("on: {push: {tags: ['v[0-9]+.[0-9]+.[0-9]+']}}", True), ("on: {push: {tags: ['v[0-9]+.[0-9]+']}}", False),
            ("on: {push: {tags: ['v?1.2.3', x]}}", True), ("on: {push: {tags: ['v1.2.3-?']}}", True), ("on: {push: {tags: ['v1.2.?']}}", False),
            ("on: {push: {tags: ['+v1.2.3']}}", False), ("on: {push: {tags: ['v1.[!3]*']}}", True), ("on: {push: {tags: ['v1\\.*']}}", True),
            ("on: {push: {tags: ['v*', '!v1.*']}}", False), ("on: {push: {tags: ['v*', '!v1.*', 'v1.2.*']}}", True),
            ("on: {push: {tags: []}}", False), ("on: {push: {tags-ignore: ['v2*']}}", True), ("on: {push: {tags-ignore: ['v*']}}", False),
            ("x: &tags ['v*']\non: {push: {tags: *tags}}", True), ("on: push", True), ("on: [pull_request, push]", True), ("on:\n  push:", True),
            ('"on": {push: {paths: [src]}}', True),
        )
        answers = self.chosen([trigger for trigger, _ in cases], "v1.2.3")
        for (trigger, wanted), answer in zip(cases, answers):
            self.assertEqual(answer, wanted, trigger)
        shutil.rmtree(self.repo / ".github")
        self.assertEqual(self.check("on: {push: {tags: ['x']}}", code=2)[2]["result"], "NO_MATCH")
        found = self.check("on: {push: {tags: ['v*', 'x/**']}}", tag="x/1/2")
        self.assertEqual(found, [{"tag": "x/1/2"}, {"workflow": "release.yml", "patterns": "v*,x/**", "matches": "yes"}, {"result": "ok"}])
        self.check("on: {push: {tags: ['x/*']}}", tag="x/1/2", code=2)
        patterns = ("**/v*", "a/**/v1", "a**/v1")
        triggers = [f"on: {{push: {{tags: ['{pattern}']}}}}" for pattern in patterns]
        for tag, wanted in (("v1", "**/v*"), ("a/v1", "**/v* a/**/v1 a**/v1"), ("a/b/v1", "**/v* a/**/v1 a**/v1"), ("ab/v1", "**/v* a**/v1"),
                            ("av1", ""), ("a/b", ""), ("a/bv1", "")):
            self.assertEqual([p for p, answer in zip(patterns, self.chosen(triggers, tag)) if answer], wanted.split(), tag)

    def test_what_creates_a_release(self):
        for jobs, creates in (
            ("{a: {uses: o/r/.github/workflows/create-release.yml@v1}}", True), ("{a: {steps: [{run: x}]}, b: {steps: [{run: 'gh release create $T'}]}}", True),
            ("{a: {name: gh release create, steps: [{name: softprops, run: make}]}}", False), ("{a: {steps: [{run: '# gh release create'}]}}", False),
            ("{a: {steps: []}} # gh release create", False), ("", False),
        ):
            with self.subTest(jobs=jobs):
                found = self.check("on: push", text=f"jobs: {jobs}\n", code=0 if creates else 2)
                self.assertEqual(found[2]["result"], "ok" if creates else "match_but_no_release_step")

    def test_other_events_start_nothing(self):
        for trigger in ("on: {push: {branches: [main]}}", "on: {push: {branches-ignore: [main]}}", "on: {pull_request: {tags: ['v*']}}",
                        "on: pull_request", "name: x", ""):
            with self.subTest(trigger=trigger):
                self.assertEqual(self.check(trigger, text="", code=2), [{"tag": "v1.2.3"}, {"result": "no_tag_triggered_workflows"}])

    def test_refusals(self):
        self.answer("release", "preflight", "v1", code=1, error="There is no .github/workflows directory\n")
        self.write(".github/workflows/notes.txt", "on: push")
        self.write(".github/workflows/ci.yaml", "on: push")
        found = self.check("on: {push: {tags: ['v*']}}", text="", code=2)
        self.assertEqual([row["matches"] for row in found[1:3]], ["yes", "yes"])
        self.assertEqual(found[3]["result"], "match_but_no_release_step")
        self.check("on: [", text="", code=1, error=".github/workflows/release.yml is not valid YAML\n")


class Watch(Commands):
    def setUp(self):
        super().setUp()
        tools = self.root / "bin"
        tools.mkdir()
        for name in ("git", "kcov"):
            (tools / name).symlink_to(shutil.which(name))
        self.env["PATH"] = str(tools)
        self.env.pop("GH_REPO", None)
        self.calls = self.root / "calls"
        (tools / "gh").write_text(f"""#!{sys.executable}
import json, pathlib, sys
here = pathlib.Path({str(self.root)!r})
with open(here / "calls", "a") as log:
    log.write(sys.argv[2] + "\\n")
turn = (here / "calls").read_text().count("/actions/")
steps = json.loads((here / "steps").read_text())
runs, url = steps[min(turn, len(steps)) - 1 if "/actions/" in sys.argv[2] else min(turn, len(steps) - 1)]
if "/releases/" in sys.argv[2]:
    if not url or url.startswith("HTTP"):
        sys.exit(url or "gh: Not Found (HTTP 404)")
    print(json.dumps({{"tag_name": "v1", "html_url": url}}))
elif isinstance(runs, str):
    sys.exit(runs) if runs.startswith("HTTP") else print(runs)
else:
    print(json.dumps({{"workflow_runs": runs}}))
""")
        (tools / "gh").chmod(0o755)

    def watch(self, *steps, args=("--repo", "a/b", "--interval", "0"), code=0):
        (self.root / "steps").write_text(json.dumps(steps))
        self.calls.write_text("")
        result = self.ours("release", "watch", "v1", *args)
        self.assertEqual(result.returncode, code, result.stderr)
        return re.sub(r"elapsed=\d+s", "elapsed=Ns", result.stdout), result.stderr

    def run_of(self, status, conclusion=None, workflow=1, branch="v1"):
        return {"head_branch": branch, "workflow_id": workflow, "status": status, "conclusion": conclusion, "html_url": f"run{workflow}"}

    def test_the_release_appears(self):
        going, done = self.run_of("in_progress"), self.run_of("completed", "success")
        out, err = self.watch([[], ""], [[going], ""], [[done], ""], [[done], "https://release"])
        self.assertEqual(out, "verdict=released url=https://release elapsed=Ns\n")
        self.assertRegex(err, r"watching a/b@v1 .*\nt\+\d+s no run yet\nt\+\d+s run in_progress\nt\+\d+s workflows passed")
        self.assertEqual(self.calls.read_text().splitlines()[:2],
                         ["repos/a/b/releases/tags/v1", "repos/a/b/actions/runs?branch=v1&event=push&per_page=100"])

    def test_a_workflow_fails(self):
        failed, going = self.run_of("completed", "failure", 2), self.run_of("queued", workflow=1)
        skipped = self.run_of("completed", "skipped", 1)
        out, _ = self.watch([[going, failed], ""], [[skipped, failed], ""], code=1)
        self.assertEqual(out, "verdict=ci_failed run=run2 conclusion=failure\n")

    def test_an_older_run_or_another_branch_does_not_count(self):
        runs = [self.run_of("completed", "success"), self.run_of("completed", "failure"), self.run_of("completed", "failure", 3, "main")]
        out, _ = self.watch([runs, ""], args=("--repo=a/b", "--timeout=0"), code=3)
        self.assertEqual(out, "verdict=still_running elapsed=Ns run=run1 status=completed\n")

    def test_time_runs_out(self):
        args = ("--repo", "a/b", "--timeout", "0", "--grace")
        self.assertEqual(self.watch([[], ""], args=(*args, "0"), code=2)[0], "verdict=no_run elapsed=Ns hint=check_tag_pattern_with_preflight\n")
        self.assertEqual(self.watch([[], ""], args=(*args, "9"), code=3)[0], "verdict=still_running elapsed=Ns run=none status=none\n")
        going = [self.run_of("completed", "failure"), self.run_of("queued", workflow=2)]
        self.assertEqual(self.watch([going, ""], args=(*args, "9"), code=3)[0], "verdict=still_running elapsed=Ns run=run2 status=queued\n")

    def test_refusals(self):
        for runs, says in (("HTTP 500", "gh failed: HTTP 500"), ("{}", "unreadable answer"), ("{", "unreadable answer")):
            self.assertEqual(self.watch([runs, ""], code=1)[1].count(says), 3)
        self.assertEqual(self.watch([[], "HTTP 403"], code=1)[1].count("gh failed: HTTP 403"), 3)
        self.assertEqual(self.watch(["HTTP 500", ""], args=("--repo", "a/b", "--timeout", "0"), code=1)[1].count("HTTP 500"), 1)
        self.assertIn("released", self.watch(["HTTP 502", ""], ["HTTP 502", ""], [[], "https://release"])[0])
        self.assertIn("Expected a number of seconds for --grace", self.watch([[], ""], args=("--repo", "a/b", "--grace", "x"), code=1)[1])
        for name in ("a", "a/b/c", "a/", "a/b?x", "../b c"):
            self.assertIn("Name the repository", self.watch([[], ""], args=("--repo", name), code=1)[1])
        (self.root / "bin/gh").unlink()
        self.assertIn("gh is unavailable", self.watch([[], ""], code=1)[1])

    def test_the_repository_comes_from_the_environment_or_the_remote(self):
        step = [[], "https://release"]
        self.assertIn("git remote failed", self.watch(step, args=(), code=1)[1])
        for url, name in (("git@example.org:own/re.po.git", "own/re.po"), ("https://example.org/own/repo", "own/repo")):
            self.git("remote", "add", "origin", url)
            self.assertIn(f"watching {name}@v1", self.watch(step, args=())[1])
            self.git("remote", "remove", "origin")
        self.git("remote", "add", "origin", "plain")
        self.assertIn("Name the repository", self.watch(step, args=(), code=1)[1])
        self.env["GH_REPO"] = "c/d"
        self.assertIn("watching c/d@v1", self.watch(step, args=())[1])
