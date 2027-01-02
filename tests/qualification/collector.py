"""Decide whether a candidate's checkers can take over from the reference.

Everything that judges comes from the reference commit: this file, the examples, the tests and the program that gives the
verdict. The candidate only contributes its programs and the list of tests it still has.
"""

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLLECTOR = "reference-collector"
LIMIT = 1 << 24


@dataclass
class Example:
    """One input for a checker, with the answer that the reference gives."""

    args: list
    expect: str
    code: int
    says: dict | None = None
    text: str = ""
    path: list = field(default_factory=list)
    cwd: Path | None = None


sys.path.insert(0, str(HERE))
sys.modules.setdefault("collector", sys.modules[__name__])
import reference  # noqa: E402


class Unusable(Exception):
    """There is no answer."""


class Jail:
    """Runs commands without network, credentials or write access, except to the folders that a command needs."""

    def __init__(self, work, tools, *readable):
        self.home = work / "home"
        self.home.mkdir()
        found = [shutil.which(name) for name in tools]
        if None in found:
            raise Unusable(f"Qualifying needs {', '.join(tools)}")
        places = {Path(path).resolve().parent for path in [*found, sys.executable]}
        private = [place for place in places if place.is_relative_to(Path.home())]
        self.path = ":".join([*map(str, sorted(private)), "/usr/local/bin", "/usr/bin", "/bin"])
        shared = {Path.home(), Path.home() / ".local"}
        shown = {place.parent if place.name in ("bin", ".mise-bins") and place.parent not in shared else place for place in private}
        if shown & shared:
            raise Unusable("A tool lies next to private files. Move it to a folder of its own")
        self.mounts = [word for place in [*sorted(shown), *readable, work] for word in ("--ro-bind", place, place)]

    def run(self, command, cwd, *, write=(), network=False, env=None, text="", path=(), limit=1800):
        words = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/run", "--tmpfs", "/tmp"]
        words += ["--tmpfs", Path.home(), *self.mounts]
        for folder in write:
            words += ["--bind", folder, folder]
        words += ["--unshare-all", "--die-with-parent", "--new-session", "--clearenv"]
        if network:
            resolver = Path("/etc/resolv.conf").resolve()
            words += ["--share-net", "--ro-bind-try", resolver, resolver]
        settings = {"HOME": self.home, "PATH": ":".join([*map(str, path), self.path]), "BLOOD_CPU": "generic"} | (env or {})
        for name, value in settings.items():
            words += ["--setenv", name, str(value)]
        command = [*map(str, words), "--chdir", str(cwd), *map(str, command)]
        try:
            return subprocess.run(command, input=text, capture_output=True, text=True, timeout=limit)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(command, 124, "", "The command took too long")


def answer(path):
    """Read what a candidate left behind, which may be anything."""
    try:
        with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as file:
            if stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                data = file.read(LIMIT + 1)
                return json.loads(data) if len(data) <= LIMIT else None
    except (OSError, ValueError, RecursionError):
        pass
    return None


def complete(found):
    """Whether the runner wrote this, as far as its form can tell."""
    if not isinstance(found, dict) or found.keys() != {"outcomes", "problems"}:
        return False
    outcomes, problems = found["outcomes"], found["problems"]
    return isinstance(outcomes, dict) and isinstance(problems, list) and all(isinstance(x, str) for x in [*outcomes.values(), *problems])


def digest(*paths):
    found = hashlib.sha256()
    for path in paths:
        for file in sorted(x for x in [path, *path.rglob("*")] if x.is_file()):
            found.update(f"{file.relative_to(path.parent)}\0{file.stat().st_size}\0".encode() + file.read_bytes())
    return f"sha256:{found.hexdigest()}"


class Collector:
    def __init__(self, trusted, candidate, commits, work):
        self.trusted, self.candidate, self.commits, self.work = trusted, candidate, commits, work
        self.jail = Jail(work, reference.TOOLS, trusted, candidate)
        self.trial = work / "trial"
        shutil.copytree(candidate, self.trial, symlinks=True)
        self.restore()
        self.programs = work / "programs"
        self.judge = self.build(trusted, reference.JUDGE, work / "judge")

    def restore(self):
        """Put the reference's tests and rules in place of the candidate's."""
        for name in reference.PROTECTED:
            self.replace(name)

    def replace(self, name):
        target = self.trial / name
        if target.parent.resolve() != self.trial.resolve() / Path(name).parent:
            raise Unusable(f"The candidate has a link on the way to {name}")
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        else:
            target.unlink(missing_ok=True)
        source = self.trusted / name
        if source.is_dir():
            shutil.copytree(source, target, symlinks=True)
        elif source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

    def build(self, tree, name, output):
        """Build one program. Only fetching its pinned packages can use the network."""
        target, home = output / name, output / "home"
        home.mkdir(parents=True, exist_ok=True)
        options = {"cwd": tree / reference.PROGRAMS[name]["folder"], "write": [tree, output], "env": {"HOME": home}}
        for command in reference.PROGRAMS[name]["fetch"]:
            self.step(self.jail.run(command, network=True, **options), f"fetch {name}")
        command = [word.format(target=target) for word in reference.PROGRAMS[name]["build"]]
        self.step(self.jail.run(command, **options), f"build {name}")
        return target

    def step(self, done, title):
        if done.returncode:
            raise Unusable(f"Cannot {title}: {done.stderr.strip()[-2000:]}")

    def ask(self, question, document):
        """Let the reference decide."""
        done = self.jail.run([self.judge, question], self.work, text=json.dumps(document))
        if done.returncode not in (0, 1):
            raise Unusable(f"The reference gave no verdict: {done.stderr.strip()}")
        return json.loads(done.stdout)

    def listed(self, tree, suite, python):
        with tempfile.TemporaryDirectory(dir=self.work) as folder:
            output = Path(folder) / "names"
            command = [python, "-B", HERE / "runner.py", tree / suite["tests"], "list", output]
            done = self.jail.run(command, tree, write=[folder], env=self.settings(suite, folder))
            names = answer(output)
        return [str(name) for name in names] if isinstance(names, list) else done.stderr

    def settings(self, suite, folder):
        found = {name: value.format(programs=self.programs, folder=folder) for name, value in suite.get("env", {}).items()}
        return {"HOME": self.programs / "home", "TMPDIR": folder} | found

    def group(self, suite, name, python):
        with tempfile.TemporaryDirectory(dir=self.work) as folder:
            output = Path(folder) / "outcomes"
            command = [python, "-B", HERE / "runner.py", self.trial / suite["tests"], "run", output, name]
            done = self.jail.run(command, self.trial, write=[folder], env=self.settings(suite, folder))
            found = answer(output)
        if complete(found):
            return found
        return {"outcomes": {name: "failed"}, "problems": [f"The tests stopped: {done.stderr[-2000:]}"]}

    def interpreter(self, suite):
        """A Python with the packages that the reference's tests need."""
        if "needs" not in suite:
            return sys.executable
        place = self.work / f"python-{suite['check']}"
        install = ["uv", "pip", "install", "--only-binary", ":all:", "--python", place, *suite["needs"]]
        for command in (["uv", "venv", "--no-project", "--python", sys.executable, place], install):
            self.step(subprocess.run(command, cwd=self.work, capture_output=True, text=True), "install what the tests need")
        return place / "bin/python"

    def suite(self, suite):
        """Run the reference's tests on the candidate's programs."""
        python = self.interpreter(suite)
        wanted = self.listed(self.trial, suite, python)
        if not isinstance(wanted, list) or not wanted or len(set(wanted)) < len(wanted):
            raise Unusable(f"The reference has no usable tests in {suite['tests']}: {wanted}")
        kept = self.listed(self.candidate, suite, python)
        missing = sorted(set(wanted) - set(kept if isinstance(kept, list) else []))
        groups = sorted({name.rpartition(".")[0] for name in wanted})
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            runs = list(pool.map(lambda name: self.group(suite, name, python), groups))
        outcomes = {name: outcome for run in runs for name, outcome in run["outcomes"].items()}
        problems = [text for run in runs for text in run["problems"]]
        log = json.dumps({"outcomes": outcomes, "problems": problems, "missing": missing}, sort_keys=True)
        counts = {kind: sum(outcome == kind for outcome in outcomes.values()) for kind in ("skipped", "failed")}
        done = [name for name in wanted if outcomes.get(name) in ("passed", "failed") and name not in missing]
        record = {
            "version": 1,
            "run": self.commits["candidate"],
            "repository": reference.REPOSITORY,
            "candidate": self.commits["candidate"],
            "check": suite["check"],
            **self.requirements(suite),
            "work": {
                "selected": len(wanted) - len(missing),
                "executed": len(done),
                **counts,
            },
            "outcome": "failed" if problems or counts["failed"] else "passed",
            "artifact": f"sha256:{hashlib.sha256(log.encode()).hexdigest()}",
        }
        return record, {"missing": missing, "problems": problems}, len(wanted)

    def tested(self, suite):
        record, found, wanted = self.suite(suite)
        return {"check": suite["check"], **self.accept(suite, record, wanted, record["artifact"]), "work": record["work"], **found}

    def requirements(self, suite):
        return {
            "definition": digest(self.trusted / suite["tests"]),
            "policy": digest(HERE),
            "inputs": {name: digest(self.candidate / name) for name in suite["inputs"]},
        }

    def accept(self, suite, record, work, artifact):
        requirement = {
            "repository": reference.REPOSITORY,
            "candidate": self.commits["candidate"],
            "check": suite["check"],
            **self.requirements(suite),
            "expected_work": work,
            "collectors": [COLLECTOR],
            "reuse": {"allowed": False, "max_age_hours": 0},
        }
        observed = {"collector": COLLECTOR, "age_hours": 0, "artifact": artifact}
        return self.ask("accept", {"requirement": requirement, "result": record, "observed": observed})

    def observe(self, program, example):
        """What a checker did with an example, whatever it says about itself."""
        cwd = example.cwd or self.work
        done = self.jail.run([program, *example.args], cwd, write=[cwd] if example.cwd else [], text=example.text, path=example.path, limit=60)
        try:
            answer = json.loads(done.stdout) if example.says is not None else None
        except ValueError:
            answer = done.stdout
        if done.returncode == example.code and answer == example.says:
            return example.expect
        if done.returncode == 0 and example.expect == "fail":
            return "pass"
        return "fail" if done.returncode == 1 and example.expect == "pass" else "error"

    def checker(self, checker):
        with tempfile.TemporaryDirectory(dir=self.work) as folder:
            examples = checker["examples"](self.trusted, Path(folder))
            program = self.programs / checker["program"]
            seen = {name: self.observe(program, example) for name, example in examples.items()}
        expected = {name: example.expect for name, example in examples.items()}
        question = {"reference": {"collector": COLLECTOR, "examples": expected}, "trial": {"collector": COLLECTOR, "observed": seen}}
        odd = {name: outcome for name, outcome in seen.items() if outcome != expected[name]}
        return {"check": checker["check"], **self.ask("qualify", question), "examples": len(seen), "unexpected": odd}

    def decide(self):
        for name in reference.PROGRAMS:
            self.build(self.trial, name, self.programs)
        self.restore()
        checks = [self.checker(checker) for checker in reference.CHECKERS]
        with ThreadPoolExecutor() as pool:
            checks += pool.map(self.tested, reference.SUITES)
        fine = all(check.get("qualified") or check.get("accepted") for check in checks)
        return {"reference": self.commits["reference"], "candidate": self.commits["candidate"], "qualified": fine, "checks": checks}


def main(trusted, candidate, work, *commits):
    try:
        found = Collector(Path(trusted), Path(candidate), dict(zip(("reference", "candidate"), commits)), Path(work)).decide()
    except (Unusable, OSError) as problem:
        print(problem, file=sys.stderr)
        return 2
    print(json.dumps(found, indent=2))
    return 0 if found["qualified"] else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
