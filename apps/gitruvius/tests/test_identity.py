import json
import random
import re
import shutil
import subprocess

from test_gitruvius import IDENTITY, PROGRAM, ROOT, Parity

CASES = {case["id"]: case["expect"] for case in json.loads((ROOT / "contracts/operations/baseline.json").read_text())["cases"]}
REPAIR, AGAIN = "Run gitruvius identity apply\n", "Run gitruvius identity apply with the same option\n"
AUTHOR = "Commits here do not carry the name and address in your settings\n"
RULE = "Commits here do not follow the attribution rule in your settings\n"
CREDIT = "Co-Authored-By: Claude Opus 9 <noreply@anthropic.com>"
PEOPLE = {
    "quiet": {"name": "'Ann Example Jr.,", "email": "ann@example.invalid", "attribution": False, "repositories": ["forge.example/ann/*", "forge.example/shared/one"]},
    "open": {"name": "Bob Example", "email": "bob@example.invalid", "attribution": True, "repositories": ["forge.example/Shared/*", "forge.example/both/*"]},
    "other": {"name": "Cy Example", "email": "cy@example.invalid", "attribution": False, "repositories": ["forge.example/both/*"]},
}
CREDITS = re.compile(
    r"Co-authored-by:[ \t]*(?:Claude\b[^<>]*<noreply@anthropic\.com>|Codex[ \t]*<noreply@openai\.com>)"
    r"|Claude-Session:[ \t]*https://claude\.ai/code/session_\S+"
    r"|(?:🤖[ \t]*)?Generated with (?:Claude Code|Codex"
    r"|\[Claude Code\]\(https://(?:www\.)?(?:claude\.ai|claude\.com|anthropic\.com)/[^)\s]*\)"
    r"|\[Codex\]\(https://(?:www\.)?openai\.com/codex/?\))", re.I)


def reference(text):
    """The same rule written with a regular expression, one paragraph at a time from the end."""
    lines = text.splitlines(keepends=True)
    end = next((i for i, line in enumerate(lines) if line.startswith("# ---")), len(lines))
    while end and (not lines[end - 1].strip() or lines[end - 1].startswith("#")):
        end -= 1
    while end > 1:
        start = end
        while start and lines[start - 1].strip():
            start -= 1
        kept = [line for line in lines[start:end] if not CREDITS.fullmatch(line.rstrip().removesuffix("."))]
        if not any(line.strip() and not line.startswith("#") for line in lines[:start]) or any(not re.fullmatch(r"[A-Za-z0-9-]+:[ \t].*", line.rstrip()) for line in kept):
            break
        previous = start
        while previous and not lines[previous - 1].strip():
            previous -= 1
        lines[start if kept else previous:end] = kept
        end = previous
    return "".join(lines)


class Identity(Parity):
    def setUp(self):
        super().setUp()
        for name in IDENTITY:
            del self.env[name]
        self.settings = self.root / "identities.json"
        self.settings.write_text(json.dumps(PEOPLE))
        (self.root / "bin").mkdir()
        (self.root / "bin/gitruvius").symlink_to(PROGRAM)
        self.env |= {"GITRUVIUS_IDENTITIES": str(self.settings), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
        self.env["PATH"] = f"{self.root / 'bin'}:{self.env['PATH']}"
        self.said = ""

    def ask(self, *args, code=0, out="", error=""):
        result = self.ours("identity", *args)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (code, out, error))
        self.said += result.stdout + result.stderr

    def config(self):
        return (self.repo / ".git/config").read_bytes()

    def last(self, form="%an <%ae> %cn <%ce>%n%B"):
        return self.git("log", "-1", f"--format={form}")

    def test_the_first_commit_without_a_remote(self):
        self.git("update-ref", "-d", "HEAD")
        before = self.config()
        self.ask("apply", code=1, error="Nothing says which identity applies. Choose one with --as IDENTITY, or name the repository with --repo HOST/OWNER/NAME\n")
        self.ask("apply", "--repo", "forge.example/both/new", code=1, error="More than one identity in your settings covers this repository. Choose one with --as IDENTITY\n")
        self.ask("apply", "--repo", "elsewhere.example/ann/new", code=1, error="No identity in your settings covers this repository. Choose one with --as IDENTITY\n")
        self.ask("apply", "--as", "nobody", code=1, error="Your settings have no such identity\n")
        self.assertEqual((CASES["identity-ambiguous"]["result"], self.config()), ("refused", before))
        self.ask("apply", "--repo", "forge.example/ann/new")
        self.commit("first", f"Why\n\nRefs: #1\n{CREDIT}")
        self.assertEqual(self.last(), "Ann Example Jr. <ann@example.invalid> Ann Example Jr. <ann@example.invalid>\nfirst\n\nWhy\n\nRefs: #1")
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "1")
        self.assertEqual(CASES["identity-before-remote"]["result"], "initialized")
        self.ask("check")

    def test_the_remote_chooses(self):
        self.git("remote", "add", "origin", "git@forge.example:shared/one.git")
        self.ask("check", code=1, out=AUTHOR + RULE + REPAIR)
        self.ask("apply")
        self.assertEqual(self.git("config", "gitruvius.identity"), "quiet")
        self.git("remote", "set-url", "origin", "https://forge.example/shared/two.git")
        self.ask("check")
        self.ask("check", "--repo", "forge.example/shared/two", code=1, out=AUTHOR + RULE + AGAIN)
        self.git("config", "extensions.worktreeConfig", "true")
        self.git("config", "--worktree", "hook.gitruvius-attribution.command", "true")
        self.ask("apply", "--as", "open")
        self.ask("check")
        self.commit("kept", CREDIT)
        self.assertEqual(self.last(), f"Bob Example <bob@example.invalid> Bob Example <bob@example.invalid>\nkept\n\n{CREDIT}")
        self.assertNotIn("attribution", self.config().decode())

    def test_a_worktree_without_the_rule(self):
        hook = self.write(".git/hooks/commit-msg", "#!/bin/sh\necho own >> \"$(git rev-parse --git-common-dir)/ran\"\n")
        hook.chmod(0o755)
        self.git("config", "hook.theirs.event", "commit-msg")
        self.git("config", "hook.theirs.command", "echo theirs >> \"$(git rev-parse --git-common-dir)/ran\" #")
        self.ask("apply", "--as", "quiet")
        whole = self.config()
        self.git("config", "--remove-section", "hook.gitruvius-attribution")
        main, linked = self.repo, self.root / "linked"
        self.git("worktree", "add", "-q", str(linked))
        self.repo = linked
        bare = (main / ".git/config").read_bytes()
        self.ask("check", code=1, out=RULE + REPAIR)
        self.assertEqual((CASES["attribution-drift"]["result"], (main / ".git/config").read_bytes()), ("reported", bare))
        for _ in range(2):
            self.ask("apply")
            self.assertEqual(sorted((main / ".git/config").read_bytes().splitlines()), sorted(whole.splitlines()))
        self.commit("linked", CREDIT)
        self.assertEqual(self.last("%B"), "linked")
        self.assertEqual(sorted((main / ".git/ran").read_text().split()), ["own", "theirs"])

    def test_settings_stay_private(self):
        self.ask("check", "--as", "quiet", code=1, out=AUTHOR + RULE + AGAIN)
        self.ask("check", "--as", "quiet", "--repo", "forge.example/ann/new", code=64, error="Use either --as or --repo\n")
        self.env |= {"GIT_AUTHOR_NAME": "Ann Example Jr.", "GIT_AUTHOR_EMAIL": "ann@example.invalid"}
        self.ask("apply", "--as", "quiet")
        del self.env["GIT_AUTHOR_NAME"], self.env["GIT_AUTHOR_EMAIL"]
        self.ask("check")
        self.env["GIT_AUTHOR_NAME"] = "Someone"
        self.ask("check", code=1, out=AUTHOR + REPAIR)
        self.ask("apply", code=1, error=f"{AUTHOR}An environment variable or another Git configuration file overrides this repository\n")
        del self.env["GIT_AUTHOR_NAME"]
        self.settings.write_text("{")
        self.ask("check", code=1, error=f"Unreadable identities in {self.settings}\n")
        for person in ({"name": " , "}, {"email": "ann"}, {"name": "Ann\nExample"}):
            self.settings.write_text(json.dumps({"quiet": PEOPLE["quiet"] | person}))
            self.ask("check", code=1, error=f"Every identity in {self.settings} needs a name and an email address\n")
        self.settings.unlink()
        self.ask("check", code=1, error=f"There are no identities in {self.settings}\n")
        tracked = "".join((self.repo / name).read_text() for name in self.git("ls-files").split())
        for secret in ("Ann", "ann@", "forge.example", "quiet"):
            self.assertNotIn(secret, self.said + tracked)
        self.assertEqual(CASES["private-settings"]["result"], "checked")

    def test_a_machine_that_cannot_apply_the_rule(self):
        before, real = self.config(), shutil.which("git")
        (self.root / "bin/gitruvius").unlink()
        self.ask("apply", "--as", "quiet", code=1, error="Git has to find gitruvius on PATH to clean a commit message\n")
        git = self.write("../bin/git", f'#!/bin/sh\n[ "$1" = hook ] && exit 129\nexec {real} "$@"\n')
        git.chmod(0o755)
        self.ask("apply", "--as", "quiet", code=1, error="This Git cannot run hooks from its configuration. Install Git 2.54 or newer\n")
        self.assertEqual(self.config(), before)
        git.unlink()
        (self.root / "bin/gitruvius").symlink_to(PROGRAM)
        self.ask("apply", "--as", "quiet")
        (self.root / "bin/gitruvius").unlink()
        self.ask("apply", code=1, error="Git has to find gitruvius on PATH to clean a commit message\n")
        self.git("config", "--remove-section", "user")
        self.git("config", "--remove-section", "hook.gitruvius-attribution")
        git.touch(0o755)
        git.write_text(f'#!/bin/sh\n[ "$1" = var ] && exit 128\nexec {real} "$@"\n')
        self.ask("check", "--as", "quiet", code=1, out=AUTHOR + RULE + AGAIN)

    def test_messages_match_the_reference(self):
        parts = [
            "", "", "subject", "Some text.", "Refs: #1", "Signed-off-by: A B <a@b>", "http://x", "under_score: no", "Key:", "# comment",
            CREDIT, CREDIT.upper() + "  ", "Co-authored-by: Claude <noreply@anthropic.com>.", "Co-authored-by: Claudette <noreply@anthropic.com>",
            "Co-authored-by: Claude <a> <noreply@anthropic.com>", "Co-authored-by:Codex <noreply@openai.com>", "Co-authored-by: Codex 5 <noreply@openai.com>",
            "Co-authored-by: Ann <ann@example.invalid>", "Claude-Session: https://claude.ai/code/session_ab", "Claude-Session: https://claude.ai/code/session_",
            "🤖 Generated with [Claude Code](https://claude.com/claude-code)", "Generated with [Claude Code](https://www.anthropic.com/a).", "Generated with Codex",
            "Generated with [Claude Code](https://evil.example/claude.ai/)", "Generated with [Codex](https://openai.com/codex/)", "Generated with [Codex](https://openai.com/other)",
            "Generated with care", "é: ü", "# ------------------------ >8 ------------------------",
        ]
        chance = random.Random(7)
        texts = ["", "\n", "subject", f"{CREDIT}\n", f"\n{CREDIT}\n", f"# comment\n\n{CREDIT}\n", f"subject\n\n{CREDIT}", "a\r\n\r\n" + CREDIT + "\r\n"]
        texts += ["subject\n" + "\n".join(chance.choices(parts, k=chance.randint(1, 9))) + chance.choice(["", "\n"]) for _ in range(150)]
        texts += [f"subject\n\nText\n\n{part}\nRefs: #2\n\n{CREDIT}\n# comment\n" for part in parts]
        path = self.repo / "message"
        for text in texts:
            path.write_bytes(text.encode())
            result = subprocess.run([PROGRAM, "identity", "message", "message"], cwd=self.repo, env=self.env, capture_output=True, text=True, check=False)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
            self.assertEqual(path.read_bytes().decode(), reference(text), repr(text))
        whole = "subject\n\n" + "\n".join(part for part in parts if CREDITS.fullmatch(part.strip().removesuffix(".")) or part.startswith(("Refs", "Co-"))) + "\n\n" + "\n".join(parts[14:-2])
        path.write_text(whole)
        self.ask("message", "message")
        self.assertEqual(path.read_text(), reference(whole))
        path.write_bytes(b"caf\xe9\n\n" + CREDIT.encode() + b"\n")
        self.ask("message", "message")
        self.assertEqual(path.read_bytes(), b"caf\xe9\n")
        self.ask("message", "missing", code=1, error="Cannot read missing\n")
        locked = self.write("locked/message", f"subject\n\n{CREDIT}\n").parent
        locked.chmod(0o555)
        self.addCleanup(locked.chmod, 0o755)
        self.ask("message", "locked/message", code=1, error="Cannot write locked/message\n")
