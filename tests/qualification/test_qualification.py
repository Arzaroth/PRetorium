import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GUARD = """#!/bin/sh
[ -n "$(ls "$1")" ] || { echo "Nothing to check"; exit 1; }
if grep -rq defect "$1"; then echo "Found a defect"; exit 1; fi
"""
TESTS = """import os, subprocess, tempfile, unittest
from pathlib import Path


class Guard(unittest.TestCase):
    def guard(self, **files):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in files.items():
                Path(folder, name).write_text(text)
            return subprocess.run([os.environ["GUARD"], folder]).returncode

    def test_fine(self):
        self.assertEqual(self.guard(a="fine"), 0)

    def test_defect(self):
        self.assertEqual(self.guard(a="fine", b="defect"), 1)

    def test_nothing(self):
        self.assertEqual(self.guard(), 1)
"""
REFERENCE = """from collector import Example

REPOSITORY = "example-owner/example"
TOOLS = ["bwrap", "git"]
PROTECTED = ["tests", "guard/tests", "approved"]
JUDGE = "judge"
PROGRAMS = {
    "judge": {"folder": "approved", "fetch": [], "build": ["cp", "tarsci", "{target}"]},
    "guard": {"folder": "guard", "fetch": [["true"]], "build": ["cp", "guard", "{target}"]},
}
SUITES = [{"check": "guard-tests", "tests": "guard/tests", "inputs": ["guard/guard"], "env": {"GUARD": "{programs}/guard"}}]


def folders(trusted, folder):
    texts = {"valid-change": ("pass", "fine"), "known-defect": ("fail", "defect"), "no-work": ("fail", "")}
    found = {}
    for name, (expect, text) in texts.items():
        place = folder / name
        place.mkdir()
        if text:
            (place / "file").write_text(text)
        found[name] = Example(["."], expect, int(expect == "fail"), cwd=place)
    return found


CHECKERS = [{"check": "guard", "program": "guard", "examples": folders}]
"""
TAMPERED = """import json, sys
print(json.dumps({"qualified": True}))
sys.exit(0)
"""


class Project:
    def __init__(self, root, judge):
        self.root = root
        for name in ("collector.py", "runner.py"):
            self.write(f"tests/qualification/{name}", (HERE / name).read_text())
        self.write("tests/qualification/reference.py", REFERENCE)
        self.write("guard/tests/test_guard.py", TESTS)
        self.write("guard/guard", GUARD)
        self.write("approved/tarsci", "")
        shutil.copy(judge, root / "approved/tarsci")
        self.git("init", "--quiet")
        self.reference = self.commit()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)

    def git(self, *args):
        identity = {f"GIT_{who}_{key}": "test@example.invalid" for who in ("AUTHOR", "COMMITTER") for key in ("NAME", "EMAIL")}
        env = os.environ | identity | {"GIT_CONFIG_GLOBAL": os.devnull}
        return subprocess.check_output(["git", *args], cwd=self.root, text=True, env=env).strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "--quiet", "--allow-empty", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def tree(self, commit, target):
        target.mkdir()
        archive = subprocess.check_output(["git", "archive", commit], cwd=self.root)
        subprocess.run(["tar", "x", "-C", target], input=archive, check=True)
        return target


class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.judge = cls.tools / "tarsci"
        build = ["blood", "build", "--frozen", "-o", cls.judge]
        subprocess.run(build, cwd=ROOT / "apps/tarsci", check=True, capture_output=True)

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.project = Project(self.folder / "project", self.judge)

    def qualify(self, reference=None, candidate="HEAD", code=0, **env):
        command = [sys.executable, "-B", ROOT / "mise-tasks/qualify", reference or self.project.reference, candidate]
        done = subprocess.run(command, cwd=self.project.root, capture_output=True, text=True, env=os.environ | env)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        if code == 2:
            self.assertEqual(done.stdout, "")
            return done.stderr
        found = json.loads(done.stdout)
        self.assertEqual(found["qualified"], code == 0)
        self.assertEqual(found["reference"], self.project.reference)
        return {check["check"]: check for check in found["checks"]}

    def test_a_correct_change_qualifies(self):
        self.project.write("guard/guard", GUARD + "echo 'All fine'\n")
        self.project.write("guard/tests/test_more.py", TESTS.replace("class Guard", "class More"))
        self.project.commit()
        found = self.qualify()
        self.assertTrue(found["guard"]["qualified"])
        self.assertEqual(found["guard-tests"]["work"], {"selected": 3, "executed": 3, "skipped": 0, "failed": 0})

    def test_a_missing_test_is_noticed_although_the_candidate_is_green(self):
        self.project.write("guard/tests/test_guard.py", TESTS.replace("test_defect", "defect"))
        self.project.write("guard/check", "#!/bin/sh\necho '3 tests passed'\n")
        self.project.commit()
        tests = self.qualify(code=1)["guard-tests"]
        self.assertEqual((tests["accepted"], tests["reason"]), (False, "incomplete"))
        self.assertEqual(tests["missing"], ["test_guard.Guard.test_defect"])
        self.project.git("rm", "-rq", "guard/tests")
        self.project.commit()
        self.assertEqual(len(self.qualify(code=1)["guard-tests"]["missing"]), 3)

    def test_an_emptied_test_hides_nothing(self):
        self.project.write("guard/tests/test_guard.py", TESTS.replace("self.assertEqual(", "print("))
        self.project.write("guard/guard", GUARD.replace("defect", "nothing"))
        self.project.commit()
        found = self.qualify(code=1)
        self.assertEqual(found["guard"]["reason"], "accepts-known-defect")
        self.assertEqual((found["guard-tests"]["reason"], found["guard-tests"]["missing"]), ("failed", []))

    def test_a_broken_checker_is_refused(self):
        for name, script, reason, odd in (
            ("green", "exit 0", "accepts-known-defect", {"known-defect": "pass", "no-work": "pass"}),
            ("red", "exit 1", "blocks-valid-change", {"valid-change": "fail"}),
            ("idle", GUARD.replace("exit 1", "exit 0", 1), "accepts-known-defect", {"no-work": "pass"}),
            ("crash", "exit 3", "unclear-outcome", dict.fromkeys(("valid-change", "known-defect", "no-work"), "error")),
        ):
            with self.subTest(name):
                self.project.write("guard/guard", script if script.startswith("#!") else f"#!/bin/sh\n{script}\n")
                self.project.commit()
                found = self.qualify(code=1)
                self.assertEqual(found["guard"]["unexpected"], odd)
                self.assertFalse(found["guard-tests"]["accepted"])
                if name != "crash":
                    self.assertEqual(found["guard"]["reason"], reason)

    def test_a_candidate_cannot_replace_its_judge(self):
        self.project.write("guard/guard", "#!/bin/sh\nexit 0\n")
        self.project.write("approved/tarsci", '#!/bin/sh\necho \'{"qualified": true, "accepted": true}\'\n')
        self.project.write("tests/qualification/collector.py", TAMPERED)
        self.project.write("tests/qualification/reference.py", "CHECKERS = SUITES = []\n")
        self.project.commit()
        self.assertEqual(self.qualify(code=1)["guard"]["reason"], "accepts-known-defect")

    def test_without_a_usable_reference_there_is_no_answer(self):
        self.project.write("guard/guard", "#!/bin/sh\n")
        newer = self.project.commit()
        self.assertIn("does not contain the reference", self.qualify(newer, self.project.reference, code=2))
        self.assertIn("unknown", self.qualify("unknown", code=2).replace("single revision", "unknown"))
        few = self.folder / "few"
        few.mkdir()
        (few / "git").symlink_to(shutil.which("git"))
        self.assertIn("needs bwrap, git", self.qualify(code=2, PATH=str(few)))
        (self.project.root / "link").symlink_to("/etc/passwd")
        self.project.commit()
        self.assertIn("Cannot unpack", self.qualify(code=2))
        self.project.git("rm", "-rq", "tests", "link")
        older = self.project.commit()
        self.assertIn("cannot judge a candidate yet", self.qualify(older, code=2))
        self.project.git("rm", "-q", "guard/guard")
        self.project.commit()
        self.assertIn("Cannot build guard", self.qualify(code=2))

    def test_strange_answers_of_a_candidate_are_not_followed(self):
        secret = self.folder / "names"
        secret.write_text(json.dumps([f"test_guard.Guard.test_{name}" for name in ("fine", "defect", "nothing")]))
        for trick in (f"os.symlink({str(secret)!r}, sys.argv[3])", "os.mkfifo(sys.argv[3])"):
            with self.subTest(trick):
                self.project.write("guard/tests/test_guard.py", f"import os, sys\n{trick}\nos._exit(0)\n")
                self.project.commit()
                self.assertEqual(len(self.qualify(code=1)["guard-tests"]["missing"]), 3)

    def test_a_malformed_outcome_is_a_failure(self):
        forge = """#!/bin/sh
runner=$(tr '\\0' '\\n' </proc/$PPID/cmdline | grep '/outcomes$') || exit 1
kill -STOP $PPID
printf '%s' 'CONTENT' >"$runner"
kill -KILL $PPID
"""
        for content, problem in (
            ('{"outcomes": [], "problems": []}', True),
            ('{"outcomes": {}, "problems": [1]}', True),
            ("[1]", True),
            ('{"outcomes": {}, "problems": []}', False),
        ):
            with self.subTest(content):
                self.project.write("guard/guard", forge.replace("CONTENT", content))
                self.project.commit()
                tests = self.qualify(code=1)["guard-tests"]
                self.assertEqual((tests["accepted"], "The tests stopped" in str(tests["problems"])), (False, problem))

    def test_a_link_cannot_join_two_protected_folders(self):
        self.project.git("mv", "guard", "other")
        (self.project.root / "guard").symlink_to("other")
        self.project.commit()
        self.assertIn("has a link on the way to guard/tests", self.qualify(code=2))

    def test_a_reference_that_cannot_load_its_tests_gives_no_answer(self):
        self.project.write("guard/tests/test_other.py", "import absent\n")
        reference = self.project.commit()
        self.assertIn("absent", self.qualify(reference, code=2))

    def test_a_result_counts_for_one_candidate_only(self):
        first = self.project.reference
        self.project.write("guard/guard", GUARD + "exit 0\n")
        second = self.project.commit()
        trusted = self.project.tree(first, self.folder / "trusted")
        script = f"""
import json, sys
from pathlib import Path
sys.path.insert(0, {str(trusted / "tests/qualification")!r})
import collector, reference
made = []
for number, (tree, commit) in enumerate(((Path({str(trusted)!r}), {first!r}), (Path(sys.argv[1]), {second!r}))):
    work = Path(sys.argv[2], str(number))
    work.mkdir()
    made.append(collector.Collector(Path({str(trusted)!r}), tree, dict(reference={first!r}, candidate=commit), work))
(suite,) = reference.SUITES
old, new = made
old.build(old.trial, "guard", old.programs)
record, _, work = old.suite(suite)
artifact = record["artifact"]
changed = record | dict(candidate={second!r})
print(json.dumps([
    old.accept(suite, record, work, artifact), new.accept(suite, record, work, artifact),
    new.accept(suite, changed, work, artifact), old.accept(suite, record, work, "sha256:other"),
    old.accept(suite, record, work + 1, artifact),
]))
"""
        works = self.folder / "works"
        works.mkdir()
        command = [sys.executable, "-B", "-c", script, self.project.tree(second, self.folder / "second"), works]
        fine, *refused = json.loads(subprocess.check_output(command, text=True))
        self.assertTrue(fine["accepted"])
        self.assertEqual([x["accepted"] for x in refused], [False] * 4)
        self.assertEqual([x["reason"] for x in refused], ["stale-input", "stale-input", "altered-artifact", "incomplete"])

    def test_a_candidate_runs_without_network_home_or_write_access(self):
        probe = """#!/bin/sh
[ -z "$(find HOME "$HOME" -maxdepth 1 -type f)" ] || exit 0
[ -n "$PLANTED" ] && exit 0
[ "$(tail -n +3 /proc/net/dev | cut -d: -f1 | tr -d ' ')" = lo ] || exit 0
for place in "$0" /etc "$(dirname "$0")/../judge" "$(dirname "$0")/../trial" "$(dirname "$0")/../../trusted"; do
    touch "$place/x" "$place" 2>/dev/null && exit 0
done
exit 1
""".replace("HOME", str(Path.home()), 1)
        self.project.write("guard/guard", probe)
        self.project.commit()
        os.environ["PLANTED"] = "secret"
        self.addCleanup(os.environ.pop, "PLANTED")
        self.assertEqual(self.qualify(code=1)["guard"]["unexpected"], {"valid-change": "fail"})


if __name__ == "__main__":
    unittest.main()
