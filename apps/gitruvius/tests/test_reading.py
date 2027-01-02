import json
import re
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path

from test_forge import HEAD, HUB, PROJECT, TIP, Forge, page, pull, run, thread
from test_gitruvius import IDENTITY, PROGRAM, ROOT
from test_baseline import SOURCE
from test_tools import CLEAN, MEASURED

AUTHORITY = {row["command"]: row["authority"] for row in json.loads((ROOT / "contracts/operations/commands.json").read_text())["commands"]}
AT = ("7", "--repo", HUB)
READS = {
    "status": ("--base", "HEAD~1"), "baseline check": (), "identity check": ("--as", "me"), "decisions index": (), "decisions audit": (), "decisions why": ("MAX_AGE",),
    "decisions check": ("--base", "HEAD~1"), "review limits": ("--base", "HEAD~1"), "review evidence": (*AT, "--publisher", "bot[bot]"), "evidence scope": ("--base", "HEAD~1", "--head", "HEAD"),
    "brain check": ("--base", "HEAD~1"), "docs scope": (), "docs impacted": (), "docs markers": (), "docs links": (), "audit": ("fleet.json", "--from", str(SOURCE), "--root", ".."),
    "version discover": (), "version locations": ("1.2.3",), "version verify": ("3.2.1",), "release preflight": ("v1.2.3",), "release watch": ("v1.2.3", "--repo", "owner/name", "--timeout", "0"),
    "forge show": (), "forge credentials": (), "forge squash show": ("--repo", "gitlab.com/owner/name"), "forge squash pending": (), "pr find": ("topic", "--repo", HUB),
    "pr watch": (*AT, "--timeout", "0"), **{f"pr {name}": AT for name in ("status", "show", "threads", "reviews", "outside", "approvals", "body", "review-status")},
}
WRITES = {
    "decisions new": ("topic",), "baseline sync": ("--from", str(SOURCE), "--apply", "--adopt", "--rollback"), "evidence compare": ("--base", "HEAD~1", "--head", "HEAD"), "security scan": (),
    "identity apply": ("--as", "me"), "identity message": ("message",), "forge squash set": ("--repo", "gitlab.com/owner/name", "--value", "never"), "forge squash restore": ("--repo", "gitlab.com/owner/name"),
    "pr claim": (*AT, "--head", HEAD, "--goal", "fix it"), "pr create": ("--repo", HUB, "--head", "topic", "--base", "main", "--title", "T"), "pr set-body": ("7", "text", *AT[1:]), "pr comment": ("7", "text", *AT[1:]),
    "pr reply": ("7", "T1", "text", *AT[1:]), "pr review-comment": ("7", "text", "--file", "a.py", "--line", "3", *AT[1:]), "pr resolve": ("7", "T1", *AT[1:]), "pr trigger": AT,
    "pr merge": (*AT, "--head", HEAD), "pr rebase": AT, "pr refresh-diff": AT,
}
# These answer with a status of their own. The others succeed.
ENDS = {"identity check": 1, "review evidence": 2, "docs markers": 1, "audit": 1, "version discover": 1, "release watch": 3, "pr status": 1, "pr watch": 3}
# Here these have nothing to write, or write outside the repository only.
IDLE = {"security scan", "forge squash restore", "pr claim", "pr refresh-diff"}
ANSWERS = {"scope": {"version": 1, "base": HEAD, "head": HEAD, "run": True, "node_version": ""}, "compare": MEASURED, "scan": CLEAN}


class Reading(Forge):
    """Runs every command on a repository that is mounted read-only."""

    def setUp(self):
        super().setUp()
        for name in ("bwrap", "sh"):
            (self.root / "bin" / name).symlink_to(shutil.which(name))
        tarsci = self.root / "bin/tarsci"
        tarsci.write_text("#!/bin/sh\ncase $1 in\n" + "".join(f"{word}) echo '{json.dumps(answer)}' ;;\n" for word, answer in ANSWERS.items()) + "esac\n")
        tarsci.chmod(0o755)
        pins = {name: {"version": "1", "digest": "sha256:" + sha256(Path(path).read_bytes()).hexdigest()} for name, path in (("gitruvius", PROGRAM), ("tarsci", tarsci))}
        self.write(".repo/baseline.json", json.dumps({"version": 3, "tools": pins, "files": {}, "executable": []}))
        self.write(".repo/reviewers.json", '{"ocr": 30}')
        self.write(".github/workflows/release.yml", "on:\n  push:\n    tags: ['v*']\njobs:\n  ship:\n    steps:\n      - run: gh release create v1.2.3\n")
        self.write("brain/impact.json", '{"brain/BRAIN.md": ["AGENTS.md"]}')
        self.write("brain/BRAIN.md", "[records](decisions/README.md) [one](decisions/DEC-0101-sample.md)\n")
        self.write("AGENTS.md", "")
        self.write("fleet.json", '{"owner/repo": {}}')
        self.write(".mise.toml", "[tools]\n")
        self.doc.write_text(self.doc.read_text().replace("`app.py` MAX_AGE", "`app.py` MAX_AGE, `.github/**`, `.repo/**`, `.mise.toml`, `fleet.json`, `message`, `brain/impact.json`"))
        self.write("message", "subject\n\nCo-authored-by: Claude <noreply@anthropic.com>\n")
        plain = self.env
        self.env = plain | IDENTITY
        self.commit("more")
        self.env = plain
        people = self.root / "identities.json"
        people.write_text(json.dumps({"me": {"name": "Ann", "email": "ann@example.invalid", "attribution": True}}))
        self.env["GITRUVIUS_IDENTITIES"] = str(people)
        project = "projects/owner%2Fname"
        self.answers = {
            "graphql": pull(page([thread(1)]), page([run("SUCCESS")])), "repos/owner/name/pulls/7": {"head": {"sha": HEAD}, "base": {"sha": TIP, "repo": {"id": 1, "name": "name"}}, "body": "text"},
            f"repos/owner/name/commits/{HEAD}/statuses?per_page=100": [], "repos/owner/name/issues/7/comments?per_page=100": [], "repos/owner/name/pulls/7/reviews?per_page=100": [],
            "repos/owner/name/pulls/7/comments?per_page=100": [], "repos/owner/name/pulls?state=open&head=owner%3Atopic": [{"number": 7}],
            "repos/owner/name/releases/tags/v1.2.3": {"draft": True}, "repos/owner/name/actions/runs?branch=v1.2.3&event=push&per_page=100": {"workflow_runs": []}, project: {"squash_option": "default_on"},
        }
        (self.root / "answers").write_text(json.dumps({key: {"ok": value} for key, value in self.answers.items()}))

    def whole(self):
        """Every path of the repository with its content and mode, the Git directory included."""
        return {str(path.relative_to(self.repo)): (path.lstat().st_mode, sha256(path.read_bytes()).hexdigest() if path.is_file() else "") for path in self.repo.rglob("*")}

    def start(self, name, args, locked):
        (self.root / "calls").write_text("")
        shutil.rmtree(self.root / ".local", ignore_errors=True)
        cage = ["bwrap", "--dev-bind", "/", "/", "--ro-bind", str(self.repo), str(self.repo), "--chdir", str(self.repo)] if locked else []
        return subprocess.run([*cage, PROGRAM, *name.split(), *args], cwd=self.repo, env=self.env, input="", capture_output=True, text=True, timeout=60, check=False)

    def sent(self):
        """The requests that could change something on the forge."""
        calls = [args for _, args, _ in self.calls()]
        return [args for args in calls if "mutation" in " ".join(args) or any(part in {"--method", "-X", "--input"} for part in args)]

    def test_every_command_is_classified(self):
        source = (ROOT / "apps/gitruvius/src/main.blood").read_text()
        table = source[source.index("priv fn shape("):source.index("priv struct Call")]
        known = {name for line in table.splitlines() if ".Some(Shape" in line for name in re.findall(r'"([a-z -]+)"', line.split("=>")[0])}
        self.assertEqual(known, READS.keys() | WRITES.keys())
        self.assertFalse(READS.keys() & WRITES.keys())
        for name, authority in AUTHORITY.items():
            self.assertEqual(name in READS, authority == "read", name)

    def test_reading_needs_no_write_access(self):
        before = self.whole()
        for name, args in READS.items():
            with self.subTest(name):
                free, caged = (self.start(name, args, locked) for locked in (False, True))
                self.assertEqual((caged.returncode, caged.stdout), (free.returncode, free.stdout), caged.stderr)
                self.assertEqual(free.returncode, ENDS.get(name, 0), free.stdout + free.stderr)
                self.assertNotIn("Read-only", caged.stderr)
                self.assertEqual(self.sent(), [])
        self.assertEqual(self.whole(), before)

    def test_a_write_without_permission_fails(self):
        before = self.whole()
        for tool in ("gh", "glab"):
            path = self.root / "bin" / tool
            path.write_text(path.read_text().replace("\nanswer = ", '\nif "mutation" in " ".join(args) or {"--method", "-X"} & set(args):\n    sys.exit("HTTP 403: no permission")\nanswer = ', 1))
        for name, args in WRITES.items():
            with self.subTest(name):
                result = self.start(name, args, True)
                if name in IDLE:
                    self.assertEqual((result.returncode, self.sent()), (0, []), result.stderr)
                    continue
                self.assertNotEqual(result.returncode, 0, result.stdout)
                if AUTHORITY.get(name) in {"forge", "admin"}:
                    self.assertIn("HTTP 403", result.stderr)
                else:
                    self.assertTrue(result.stderr)
        self.assertEqual(self.whole(), before)
