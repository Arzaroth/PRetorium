import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HELPERS = {"decisions": "decisions.py", "review": "reviewers.py", "baseline": "stack.py", "brain": "brain.py"}
PROGRAM, TRACE = os.environ["GITRUVIUS"], os.environ["GITRUVIUS_TRACE"]
IDENTITY = {f"GIT_{who}_{key}": value for who in ("AUTHOR", "COMMITTER")
            for key, value in (("NAME", "Test"), ("EMAIL", "test@example.invalid"))}
RECORDS = Path("brain/decisions")
GUIDE = RECORDS / "README.md"
LEGACY = Path(f"{RECORDS}.md")
DATED = "20261218-a1b2c3"
# A machine or a project can have both programs installed.
PATH = ":".join(folder for folder in os.environ["PATH"].split(":") if not any(Path(folder, name).exists() for name in ("gitruvius", "tarsci")))


def record(number="0101", kind="Rule", status="active", extra=""):
    return f"""# DEC-{number} Sample cutoff

**Kind** {kind}
**Status** {status}
**Who** Maintainer requested expiry. Agent picked the cutoff.
**When** 2026-12-18
**What** Set MAX_AGE to 60
**Why** Avoid stale results after a refresh
**Where** `app.py` MAX_AGE
**Tests** `test.py`
**Evidence** Local fixture
**Revisit** When cache persistence changes
{extra}"""


class Parity(unittest.TestCase):
    """Runs the frozen helper and Gitruvius on the same repository."""

    typed = ""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.root / "repo"
        self.env = {**os.environ, **IDENTITY, "PATH": PATH}
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "maintenance.auto", "false")
        self.doc = self.write(RECORDS / "DEC-0101-sample.md", record())
        self.write(GUIDE, "Guide\n")
        self.write("app.py", "MAX_AGE = 60\n")
        self.write("test.py", "")
        self.base = self.commit("base")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True).strip()

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return path

    def commit(self, title, body=""):
        self.git("add", "-A")
        self.git("commit", "-qm", title, "-m", body, "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def ours(self, *args):
        """Sometimes kcov kills a child process or never returns. Only those runs are repeated. No trace folder means no kcov."""
        tracer = [shutil.which("kcov"), "--collect-only", "--skip-solibs", "--include-pattern=apps/gitruvius/src/", TRACE] if TRACE else []
        for _ in range(8):
            process = subprocess.Popen(
                [*tracer, PROGRAM, *args], cwd=self.repo, env=self.env, start_new_session=True,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            try:
                out, err = process.communicate(self.typed, timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
                continue
            if "was stopped by signal" not in err:
                return subprocess.CompletedProcess(args, process.returncode, out, err)
        self.fail("The coverage tracer keeps stopping the program")

    def theirs(self, *args):
        group, action, *rest = args
        helper = [sys.executable, "-B", ROOT / "assets/baseline/.repo" / HELPERS[group]]
        command = [*helper, *([action] if group == "decisions" else []), *rest]
        return subprocess.run(command, cwd=self.repo, env=self.env, capture_output=True, text=True)

    def same(self, *args, says="", ok=False, reworded=False):
        frozen, built = self.theirs(*args), self.ours(*args)
        self.assertEqual(frozen.returncode, 0 if ok else 1, frozen.stderr)
        self.assertEqual(built.returncode, frozen.returncode, built.stderr)
        self.assertEqual(built.stdout, frozen.stdout)
        if reworded:
            self.assertIn(says, built.stderr)
        else:
            self.assertEqual(built.stderr, frozen.stderr)
            self.assertIn(says, built.stdout + built.stderr)
        return built

    def check(self, **options):
        return self.same("decisions", "check", **options)

    def span(self, base=None, **options):
        return self.same("decisions", "check", "--base", base or self.base, **options)


class Registry(Parity):
    def test_required_fields(self):
        names = re.findall(r"^\*\*(\w+)", record(), re.MULTILINE)
        for name in names:
            with self.subTest(field=name):
                self.doc.write_text(record().replace(f"**{name}**", "removed"))
                self.check(says=f"missing {name}")
        for old, new, says in (
            ("Local fixture", "TBD", "missing Evidence"),
            ("**Kind** Rule", "**Kind** Note", "expected ADR or Rule"),
            ("active", "done", "invalid status"),
            ("**Who**", "**title** x\n**Who**", "reserved field title"),
            ("**Who**", "**Who** one\n**Who**", "duplicate Who"),
            ("# DEC-0101", "# DEC-0102", "matching filename"),
            ("# DEC-0101", "# DEC-101", "matching filename"),
            ("# DEC-0101 Sample", "DEC-0101 Sample", "matching filename"),
            ("# DEC-0101 Sample cutoff", "# DEC-0101", "matching filename"),
            ("# DEC-0101 Sample cutoff", "# DEC-0101 \t", "matching filename"),
            ("2026-12-18", "unknown", ""),
        ):
            with self.subTest(change=new):
                self.doc.write_text(record().replace(old, new))
                self.check(says=says, ok=not says)
        self.doc.write_text(record().replace("2026-12-18", "unknown").replace("Local fixture", "Unknown"))
        self.check(says="cite historical evidence")
        self.doc.write_text(record(kind="ADR", extra="**Alternatives** none\n"))
        self.check(says="missing Consequences")
        self.doc.write_bytes(record().replace("\n", "\r\n").encode())
        self.check(ok=True)

    def test_dates(self):
        for date in ("2026-02-29", "2026-13-01", "2026-04-31", "0000-01-01", "2026-1-1", "soon", "2026-00-10"):
            with self.subTest(date=date):
                self.doc.write_text(record().replace("2026-12-18", date))
                self.check(says=f"invalid date {date}", reworded=True)
        self.doc.write_text(record().replace("2026-12-18", "2024-02-29"))
        self.check(ok=True)
        self.write(RECORDS / "DEC-20260230-abc123-bad.md", record("20260230-abc123"))
        self.check(says="invalid date in DEC-20260230-abc123", reworded=True)

    def test_identifiers(self):
        for number in ("20260101-z12345", "20260101-abc12", "2026x101-abc123", "12a4"):
            with self.subTest(number=number):
                bad = self.write(RECORDS / f"DEC-{number}-bad.md", record(number))
                self.check(says="matching filename")
                bad.unlink()
        for name in ("DEC-0101-Upper.md", "DEC-0101--x.md", "DEC-0101.md", "DEC-0101-.md"):
            with self.subTest(name=name):
                self.doc = self.doc.rename(self.repo / RECORDS / name)
                self.check(says="matching filename")

    def test_places(self):
        self.write(RECORDS / "old/DEC-0102-x.md", record("0102"))
        self.check(says="Keep decision files directly")
        shutil.rmtree(self.repo / RECORDS / "old")
        index = self.write(RECORDS / "INDEX.md", "Old guide")
        self.check(says="Move the guide")
        index.unlink()
        link = self.repo / RECORDS / "DEC-0102-x.md"
        link.symlink_to("DEC-0101-sample.md")
        self.check(says="Unsafe")
        link.unlink()
        (self.repo / GUIDE).unlink()
        self.check(says="Missing brain/decisions/README.md")
        self.doc.unlink()
        self.check(says="Add a decision")
        (self.repo / RECORDS).rmdir()
        (self.repo / "elsewhere").mkdir()
        (self.repo / RECORDS).symlink_to("../elsewhere")
        self.check(says="Unsafe brain/decisions")

    def test_references(self):
        (self.repo / "link.py").symlink_to("app.py")
        (self.repo / "folder").symlink_to("brain")
        for cited, says in (
            ("app.py", "needs a repository path"), ("`gone.py`", "missing or unsafe Where file gone.py"),
            ("`../app.py`", "missing or unsafe"), ("`link.py`", "missing or unsafe"),
            ("`folder/decisions/README.md`", "missing or unsafe"), ("``", "needs a repository path"),
            ("`app.py#bad name`", "Invalid symbol"), ("`app.py#1`", "Invalid symbol"),
            ("`app.py#a..b`", "Invalid symbol"), ("`app.py#MAX`", "no longer contains MAX"),
            ("`app.py#AGE`", "no longer contains AGE"), ("`app.py#éclair`", "Invalid symbol"),
            ("`app.py#foo—bar`", "Invalid symbol"),
        ):
            with self.subTest(cited=cited):
                self.doc.write_text(record().replace("`app.py` MAX_AGE", cited))
                self.check(says=says)
        (self.repo / "link.py").unlink()
        (self.repo / "folder").unlink()
        self.write("app.py", "éMAX_AGE MAX_AGEé")
        self.doc.write_text(record().replace("`app.py` MAX_AGE", "`app.py#MAX_AGE`"))
        self.check(says="no longer contains MAX_AGE")
        self.write("app.py", b"\xff\0class Cache:\n    " + "—MAX_AGE—".encode() + b" " * 2_000_000)
        for cited in ("`app.py#MAX_AGE`", "`app.py#Cache.MAX_AGE`", "`app.py#Cache::MAX_AGE`", "`app.py#`", "``` `app.py`"):
            with self.subTest(cited=cited):
                self.doc.write_text(record().replace("`app.py` MAX_AGE", cited))
                self.check(ok="``" not in cited)

    def test_patterns(self):
        self.write("tests/" + "a" * 60, "").unlink()
        for name in ("tests/a.py", "tests/unit/b.py", "tests/unit/deep/c.py", "tests/é.py", ".agents/skills/brain"):
            self.write(name, "case")
        self.check(says="5 tracked files are not cited")
        for cited, says in (
            ("`tests/**` `.agents/skills/*`", ""), ("`tests/**/*.py` `.agents/*/b?ain`", ""),
            ("`tests/*.py`", "3 tracked"), ("`tests/?.py`", "3 tracked"), ("`tests/*/*`", "4 tracked"),
            ("`tests/**/c*`", "4 tracked"), ("`**/*.py`", "named file"), ("`*`", "named file"),
            ("`tests/**.py`", "whole path segment"), ("`docs/*.py`", "matches no"), ("`tests/*#run`", "single file"),
            ("`t**s/a`", "named file"), ("`🔥*/**`", "named file"), ("`é*`", "matches no"),
            ("`tests/a*a*a*a*a*a*a*a*a*a*a*a*b`", "matches no"),
        ):
            with self.subTest(cited=cited):
                self.doc.write_text(record().replace("`test.py`", f"`test.py` {cited}"))
                self.check(says=says, ok=not says)

    def test_supersession(self):
        self.doc.write_text(record(status="superseded"))
        self.check(says="inconsistent supersession")
        extra = "**Alternatives** Push\n**Consequences** More reads\n**Supersedes** DEC-0101\n"
        following = self.write(RECORDS / "DEC-0102-next.md", record("0102", "ADR", extra=extra))
        self.check(ok=True)
        self.same("decisions", "index", ok=True, says="superseded")
        for before in ("DEC-0102", "DEC-0999", "DEC-0101 DEC-0101"):
            with self.subTest(before=before):
                following.write_text(record("0102", "ADR", extra=extra.replace("DEC-0101", before)))
                self.check(says="invalid predecessor")
        third = self.write(RECORDS / "DEC-0103-old.md", record("0103", status="superseded"))
        following.write_text(record("0102", "ADR", extra=extra.replace("DEC-0101", "DEC-0101\tDEC-0103")))
        self.check(ok=True)
        third.unlink()
        following.write_text(record("0102", "ADR", "superseded", extra))
        self.doc.write_text(record(status="superseded", extra="**Supersedes** DEC-0102\n"))
        self.check(says="circular supersession")
        self.doc.write_text(record())
        self.write(RECORDS / f"DEC-{DATED}-one.md", record(DATED))
        self.write(RECORDS / f"DEC-{DATED}-two.md", record(DATED))
        self.check(says="Duplicate decision")


class Answers(Parity):
    def test_new(self):
        for number, slug in enumerate(("a/../b", "Upper", "a--b", "a-", "", "é")):
            with self.subTest(slug=slug):
                self.same("decisions", "new", slug, says="kebab-case")
        self.same("decisions", "new", says="kebab-case")
        for options in ((), ("--adr",)):
            with self.subTest(options=options):
                pages = []
                for run in (self.theirs, self.ours):
                    result = run("decisions", "new", "sync-shape", *options)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    path = Path(result.stdout.strip())
                    key = re.fullmatch(r"(DEC-[0-9]{8}-[0-9a-f]{6})-sync-shape\.md", path.name)[1]
                    pages.append((self.repo / path).read_text().replace(key, "KEY"))
                    (self.repo / path).unlink()
                self.assertEqual(*pages)
                self.assertIn("Sync shape", pages[0])
        self.ours("decisions", "new", "sample")
        self.check(says="missing Who")
        shutil.rmtree(self.repo / "brain")
        self.write("brain", "a file")
        self.same("decisions", "new", "sample", says="Cannot create brain/decisions", reworded=True)

    def test_why_and_index(self):
        self.write(LEGACY, "# Old\n\nMAX intro\n## 0001 Cutoff\nbody\n### 0002 Other\nCUTOFF too\n#### 0003 nested\n")
        self.write(RECORDS / f"DEC-{DATED}-early.md", record(DATED).replace("2026-12-18", "2025-01-01"))
        self.same("decisions", "index", ok=True, says="Earlier decisions")
        for query in ("app.py", "./app.py", "MAX_AGE", "dec-0101", "cutoff", "early", "nested", "intro", "0001"):
            with self.subTest(query=query):
                self.same("decisions", "why", query, ok=True)
        self.same("decisions", "why", "--", "sample", ok=True)
        self.doc.write_text(record().replace("Local fixture", "Straße"))
        self.same("decisions", "why", "STRASSE", ok=True)
        for query in ("nothing here", "gone.py", "doesn't", 'say "no"', "it's \"both\"", "a\\b\n\tc", "\r\x1b[31m\x7f"):
            self.same("decisions", "why", query, says="No recorded decision")
        self.same("decisions", "why", " ", says="Supply a path")
        self.same("decisions", "why", says="Supply a path")

    def test_audit(self):
        self.same("decisions", "audit", ok=True, says="0 tracked files")
        self.write("extra.py", "")
        self.write("openspec/plan.md", "")
        self.write("brain/impact.json", "{}")
        self.write("notes.md", "")
        self.write(LEGACY, "### 0003 Sync\n")
        self.write("AGENTS.md", "Name it DEC-" + "NNNN.\n")
        self.doc.write_text(record().replace("Avoid stale", "Unknown").replace("2026-12-18", "unknown"))
        self.same("decisions", "audit", says="Decision audit failed")
        for number in range(45):
            self.write(f"many/{number}.py", "")
        self.check(says="Update guidance")
        (self.repo / "AGENTS.md").unlink()
        self.check(says="47 tracked files are not cited")

    def test_guidance(self):
        old, retired, blank = str(LEGACY), "decisions/" + "INDEX.md", "DEC-" + "NNNN"
        for name, content in {
            "CHANGELOG.md": f"Moved {old} entries\n",
            "GUIDE.md": f"Decision 0003 in `{old}` is the design.\n",
            "AGENTS.md": f"Capture the WHY in `{old}`.\nName it {blank}.\n",
            "brain/BRAIN.md": f"[Decisions]({retired})\n[a](./decisions/../{old[6:]} \"t\") and [b]()\n",
            "brain/architecture/sync.md": f"See [0003](../{old[6:]}#0003-sync).\n[x](../{old[6:]}) 00035 a0003\n",
            "brain/top.md": f"[x](../../{old}) [y](/{old}) brain/{retired}\n",
            "src/logo.png": b"\x89PNG\0" + old.encode(),
            "src/odd.txt": b"\xff " + old.encode(),
            "src/large.txt": old + "\n" + "x" * 2_000_000,
            ".repo/tool.py": f'LEGACY = "{old}"\n',
            ".repo/baseline.json": '{"files": {".repo/tool.py": "x"}}',
            str(LEGACY): "### 0003 Sync shape\n",
        }.items():
            self.write(name, content)
        (self.repo / "link.md").symlink_to("AGENTS.md")
        self.same("decisions", "audit", says="AGENTS.md:2 uses")
        self.check(says="Update guidance")
        (self.repo / LEGACY).unlink()
        self.same("decisions", "audit", says="GUIDE.md:1 sends readers")
        (self.repo / "AGENTS.md").chmod(0)
        self.same("decisions", "audit", says="Cannot read AGENTS.md", reworded=True)
        (self.repo / "AGENTS.md").chmod(0o644)
        (self.repo / LEGACY).symlink_to("BRAIN.md")
        self.same("decisions", "audit", says="migrate its entries")
        self.same("decisions", "index", ok=True, says="Earlier decisions")
        self.write(".repo/baseline.json", "{")
        self.same("decisions", "audit", says="Unreadable baseline manifest", reworded=True)

    def test_outside_a_repository(self):
        shutil.rmtree(self.repo / ".git")
        self.env["GIT_CEILING_DIRECTORIES"] = str(self.root)
        self.check(says="git ls-files failed", reworded=True)

    def test_usage(self):
        for args in ((), ("decisions",), ("decisions", "drop"), ("decisions", "check", "extra"), ("release", "cut"),
                     ("decisions", "check", "--base"), ("decisions", "index", "--force"), ("decisions", "check", "--base", "--stat"), ("decisions", "check", "--base", "--help"), ("decisions", "index", "--adr"),
                     ("decisions", "index", "--base", "HEAD"), ("baseline", "check", "a", "b")):
            with self.subTest(args=args):
                result = self.ours(*args)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("Usage: gitruvius", result.stderr)
        for args in (("--help",), ("decisions", "check", "-h")):
            result = self.ours(*args)
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            self.assertIn("Usage: gitruvius", result.stdout)
        self.same("decisions", "why", "--", "--help", says="No recorded decision")


class History(Parity):
    def test_each_changed_file_needs_current_evidence(self):
        self.write("app.py", "MAX_AGE = 30")
        self.span(says="Commit changes")
        self.write("other.md", "")
        self.write("extra", "")
        self.doc.write_text(record().replace("`test.py`", "`test.py` `extra`"))
        self.commit("change")
        self.span(ok=True)
        base = self.commit("nothing")
        self.write("app.py", "MAX_AGE = 31")
        self.write("extra", "1")
        self.commit("both", "Decision: DEC-0101")
        self.span(base, ok=True)
        self.write("extra", "2")
        self.commit("later")
        self.span(base, says="per path:\nextra")
        self.commit("explain", "Decision-unchanged: extra | TODO\nDecision-unchanged: extra |  x\nDecision: nothing")
        self.span(base, says="per path:\nextra")
        self.commit("explain", "First line\n\nDecision-unchanged: extra | Renamed a variable")
        self.same("decisions", "check", f"--base={base}", ok=True)
        self.write("app.py", "MAX_AGE = 20")
        self.commit("change", "Decision: DEC-0999")
        self.span(base, says="Unknown decision DEC-0999")

    def test_mode_change_is_no_evidence(self):
        self.write("app.py", "MAX_AGE = 30")
        self.doc.chmod(0o755)
        self.commit("change")
        self.span(says="per path:\napp.py")

    def test_records_stay(self):
        self.write(LEGACY, "## 0014—Dash\n### 0007 Old\n## DEC-0008 Two\n# 0001 top\n## ADR 0009 x\n## ADR0010\n## 00x\n## 0011a\n##0012\n####### 0013\n")
        base = self.commit("archive")
        self.doc.unlink()
        self.write(RECORDS / "DEC-0102-next.md", record("0102"))
        self.commit("discard")
        self.span(base, says="supersede them: ['brain/decisions/DEC-0101-sample.md']")
        self.doc.write_text(record())
        (self.repo / RECORDS / "DEC-0102-next.md").unlink()
        (self.repo / LEGACY).unlink()
        self.commit("drop")
        self.span(base, says=f"Migrate {LEGACY} entries before removing it: ['0007', '0008', '0009', '0014']")
        for number in ("0007", "0008", "0009", "0014"):
            self.write(RECORDS / f"DEC-{number}-kept.md", record(number))
        self.commit("migrate")
        self.span(base, ok=True)
        self.write(RECORDS / "DEC-0010-invented.md", record("0010"))
        self.commit("invent")
        self.span(base, says="DEC-0010-invented.md: use mise run decision new")
        self.git("reset", "-q", "--hard", base)
        self.doc.write_text(record().replace("# DEC-0101", "# DEC-0101 "))
        self.commit("space")
        self.span(base, says="matching filename")
        self.git("reset", "-q", "--hard", base)
        self.doc.rename(self.repo / RECORDS / "DEC-0101-renamed.md")
        self.commit("rename")
        self.span(base, says="Keep historical")

    def test_an_id_keeps_its_file(self):
        name = self.write(RECORDS / "DEC-0101-0102.md", record("0101").replace("Sample", "Other"))
        self.doc.unlink()
        base = self.commit("name that fits two records")
        name.write_text(record("0101").replace("60", "50"))
        self.commit("edit")
        self.span(base, ok=True)
        broken = name.read_text()
        name.write_text(broken + "**Who** again\n")
        base = self.commit("duplicate")
        name.write_text(broken.replace("50", "40"))
        self.commit("repair")
        self.span(base, ok=True)
        self.git("checkout", "-q", "--orphan", "fresh")
        name.write_text("# DEC-0999 Broken\n")
        base = self.commit("broken")
        name.write_text(record())
        self.commit("repair")
        self.span(base, says="Keep the original ID")

    def test_target_advanced_with_the_same_id(self):
        for branch in ("left", "right"):
            self.git("checkout", "-qb", branch, self.base)
            self.write(RECORDS / f"DEC-{DATED}-{branch}.md", record(DATED))
            self.commit(branch)
        self.span("left", says=f"Duplicate decision DEC-{DATED}")
        self.span(ok=True)

    def test_deleted_files_need_their_record(self):
        self.write("tests/a.py", "")
        self.write("tests/b.py", "")
        self.write("loose", "")
        self.doc.write_text(record().replace("`test.py`", "`test.py` `tests/*.py` `loose`"))
        base = self.commit("family")
        (self.repo / "tests/a.py").unlink()
        self.commit("drop a")
        self.span(base, says="per path:\ntests/a.py")
        self.commit("explain", "Decision: DEC-0101")
        self.span(base, ok=True)
        (self.repo / "loose").unlink()
        self.doc.write_text(record().replace("`test.py`", "`test.py` `tests/*.py`"))
        self.commit("drop loose")
        self.span(base, ok=True)
        self.doc.write_text(record(status="superseded"))
        self.write(RECORDS / f"DEC-{DATED}-next.md", record(DATED, extra="**Supersedes** DEC-0101\n")
                   .replace("`test.py`", "`test.py` `tests/b.py`"))
        self.commit("replace")
        self.span(base, says="per path:\nloose\ntests/a.py")

    def test_history_must_be_available(self):
        self.commit("second")
        self.git("clone", "-q", "--depth", "1", f"file://{self.repo}", str(self.root / "shallow"))
        self.span("missing", says="git merge-base failed", reworded=True)
        self.repo = self.root / "shallow"
        self.span("HEAD", says="Fetch full history")


class Reviewers(Parity):
    def setUp(self):
        super().setUp()
        tools = self.root / "bin"
        tools.mkdir()
        for name in ("git", "kcov"):
            (tools / name).symlink_to(shutil.which(name))
        self.env["PATH"] = str(tools)
        self.tool = tools / "ocr"

    def limits(self, config, base=True, **options):
        self.write(".repo/reviewers.json", config if isinstance(config, str) else json.dumps(config))
        return self.same("review", "limits", *(["--base", self.base] if base else []), **options)

    def change(self, count):
        for number in range(count):
            self.write(f"file {number}.py", f"value = {number}\n")
        self.commit("change")

    def ocr(self, output):
        self.tool.write_text(f"#!{sys.executable}\nimport sys\nopen(sys.argv[0] + '.log', 'a').write(' '.join(sys.argv[1:]))\nprint({output!r})\n")
        self.tool.chmod(0o755)

    def test_configuration(self):
        self.same("review", "limits", says="Add .repo/reviewers.json")
        self.limits("{", base=False, says="Invalid JSON")
        for config in ([], {}, {"other": 3}, {"ocr": 0}, {"ocr": True}, {"ocr": "30"}, {"ocr": -1}, {"ocr": 1.5}):
            with self.subTest(config=config):
                self.limits(config, base=False, says="maps reviewers (coderabbit, ocr)")
        self.limits({"ocr": 30, "coderabbit": 149}, base=False, ok=True)
        config = self.repo / ".repo/reviewers.json"
        config.rename(self.repo / "limits.json")
        config.symlink_to("../limits.json")
        self.same("review", "limits", ok=True)
        config.unlink()
        os.mkfifo(config)
        self.same("review", "limits", says="Add .repo/reviewers.json")

    def test_coderabbit(self):
        self.change(3)
        self.limits({"coderabbit": 3}, ok=True)
        self.limits({"coderabbit": 2}, says="at most 2 changed files. This branch has 3.")
        self.limits({"coderabbit": 2, "ocr": 1}, says="Install ocr")
        self.base = self.commit("limits")
        self.git("mv", "file 0.py", "moved.py")
        self.commit("move")
        self.limits({"coderabbit": 1}, ok=True)

    def test_ocr(self):
        self.change(3)
        self.ocr("broken")
        self.limits({"ocr": 3}, ok=True)
        self.assertFalse(Path(f"{self.tool}.log").exists())
        self.limits({"ocr": 1}, says="OCR could not preview")
        self.ocr(json.dumps({"reviewable_count": 2, "files": []}))
        self.limits({"ocr": 2}, ok=True)
        self.limits({"ocr": 1, "coderabbit": 1}, says="at most 1 reviewable files. This branch has 2.")
        calls = Path(f"{self.tool}.log").read_text()
        self.assertEqual(calls.count(f"review --from {self.base} --to HEAD --preview --format json"), 6)
        self.tool.unlink()
        self.limits({"ocr": 1}, ok=True, says="Install ocr")


class Baseline(Parity):
    def lock(self, **changes):
        names = (".repo/stack.py", "mise-tasks/why")
        lock = {"version": 2, "files": {name: sha256((self.repo / name).read_bytes()).hexdigest() for name in names},
                "executable": ["mise-tasks/why"], "source": "extra"}
        self.write(".repo/baseline.json", json.dumps({**lock, **changes}))

    def test_drift(self):
        self.write(".repo/stack.py", "check\n")
        why = self.write("mise-tasks/why", "why\n")
        self.same("baseline", "check", says="baseline manifest", reworded=True)
        why.chmod(0o755)
        self.lock()
        self.same("baseline", "check", ok=True)
        why.chmod(0o644)
        self.same("baseline", "check", says="Managed file drift: mise-tasks/why")
        why.chmod(0o755)
        why.write_text("different\n")
        self.same("baseline", "check", says="drift: mise-tasks/why")
        why.unlink()
        self.same("baseline", "check", says="drift: mise-tasks/why")
        why.symlink_to("../.repo/stack.py")
        self.same("baseline", "check", says="drift: mise-tasks/why")
        self.lock(files={".repo/stack.py": "0", "../outside": "0"}, executable=[])
        self.same("baseline", "check", says="drift: .repo/stack.py")
        for changes, says in (({"version": 1}, "Refresh"), ({"files": {}}, "Refresh"),
                              ({"executable": ["gone"]}, "Unknown executable")):
            with self.subTest(changes=changes):
                self.lock(**changes)
                self.same("baseline", "check", says=says)
        self.write(".repo/baseline.json", "{}")
        self.same("baseline", "check", says="Unreadable", reworded=True)
        manifest = self.repo / ".repo/baseline.json"
        manifest.rename(self.repo / "elsewhere.json")
        manifest.symlink_to("../elsewhere.json")
        self.same("baseline", "check", says="Unsafe baseline manifest")

