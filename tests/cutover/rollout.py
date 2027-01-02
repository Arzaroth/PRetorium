#!/usr/bin/env python3
"""Prepare the move to the pinned programs on disposable copies of every managed project.

Writes one patch for each project and report.json to the target. Changes no checkout and contacts no forge."""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from fnmatch import fnmatchcase
from pathlib import Path

BRANCH = "chore/pinned-tools"
REVIEWERS = {"ocr": 30, "coderabbit": 149}
SUCCESSORS = {
    "scan": "mise-tasks/scan",
    "security.py": "mise-tasks/scan",
    "decisions.py": "mise-tasks/decision",
    "brain.py": "mise-tasks/check",
    "stack.py": "mise-tasks/check",
    "reviewers.py": "mise-tasks/gate",
    "evidence.py": ".github/workflows/evidence.yml",
}
COMMANDS = {
    "evidence.py": "evidence",
    "decisions.py": "decisions",
    "brain.py": "brain check",
    "stack.py": "baseline check",
    "reviewers.py": "review limits",
    "security.py": "security scan",
}
PHRASES = {
    "`.repo/reviewers.py` validates the file from `mise-tasks/check` and compares the branch from `mise-tasks/gate`.": "`mise-tasks/check` validates the file and `mise-tasks/gate` compares the branch.",
}
SCRIPT = r"\.repo/(scan\b(?![\w./-])|(?:security|decisions|brain|stack|reviewers|evidence)\.py)"
RECORD = {
    "Who": "The owner asked for one reviewed build of the shared checks in place of copied scripts. The PRetorium maintainers prepared the change.",
    "What": "Pin Gitruvius and TarsCI by version and SHA-256 digest. They replace the shared scripts that were copied into `.repo/`.",
    "Why": "Copies of a script can change unnoticed and need an update in every project. A pin is one line to review.",
    "Evidence": "The pinned programs gave the same answers as the scripts on a copy of this project, and a rollback restored every script with its mode.",
    "Revisit": "When these programs are needed on a platform other than Linux x86-64.",
    "Alternatives": "Keep copying the scripts, or fetch the latest version on every run, which changes the checks without a review.",
    "Consequences": "`mise install` has to fetch both programs before the checks can run. The checks fail if a program is missing or is another build.",
}


class Refused(Exception):
    pass


def cite(line):
    """Names each file once, in the order of its first mention."""
    label, _, rest = line.partition("** ")
    names = list(dict.fromkeys(re.findall(r"`([^`]+)`", rest)))
    if re.sub(r"`[^`]+`|[\s,.]|\band\b", "", rest):
        return line
    return f"{label}** {', '.join(f'`{name}`' for name in names)}"


def successor(match):
    return SUCCESSORS[match[1]]


def rewrite(text):
    """Moves the mentions of retired scripts to what runs in their place."""
    for before, after in PHRASES.items():
        text = text.replace(before, after)
    text = re.sub(r"python3?(?: -B)? " + SCRIPT, lambda match: f"gitruvius {COMMANDS[match[1]]}", text)
    lines = []
    for line in text.split("\n"):
        changed = re.sub(SCRIPT + r"(?:#\w+)?", successor, line)
        lines.append(cite(changed) if changed != line and line.startswith("**Where**") else changed)
    return "\n".join(lines)


def relist(text):
    """Shell lists such as `.repo/{lint,scan}` lose the scripts, and the list of tasks gains the one that scans."""

    def left(found):
        names = [name for name in found[1].split(",") if not re.fullmatch(SCRIPT, f".repo/{name}{found[2]}")]
        listed = f"{{{','.join(names)}}}" if len(names) > 1 else "".join(names)
        return f".repo/{listed}{found[2]}{found[3]}" if names else ""

    lines = []
    for line in text.split("\n"):
        kept = re.sub(r"\.repo/\{([^}]*)\}([\w.]*)( ?)", left, line)
        lines.append(re.sub(r"mise-tasks/\{([^}]*)\}", r"mise-tasks/{\1,scan}", kept) if kept != line else kept)
    return "\n".join(lines)


def active(text):
    status = re.search(r"^\*\*Status\*\*\s*(\w+)", text, re.M)
    return not status or status[1] == "active"


class Project:
    def __init__(self, name, source, target, kit, adaptations, env):
        self.name, self.source, self.kit, self.env = name, source, kit, env
        self.repo = target / "copies" / name.replace("/", "-")
        self.patch = target / "patches" / f"{name.replace('/', '-')}.patch"
        self.adaptation = adaptations / self.patch.name if adaptations else None
        self.program = next(kit.glob("releases/gitruvius-*/*"))

    def run(self, *command, codes=(0,)):
        result = subprocess.run([*map(str, command)], cwd=self.repo, env=self.env, capture_output=True, text=True)
        if result.returncode not in codes:
            raise Refused(f"{' '.join(map(str, command))[:200]}: exit {result.returncode}: {(result.stdout + result.stderr).strip()[-900:]}")
        return result.stdout.strip()

    def git(self, *args, **options):
        identity = ("-c", "user.name=Rehearsal", "-c", "user.email=rehearsal@example.invalid", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null")
        return self.run("git", *identity, *args, **options)

    def pinned(self, *command, **options):
        return self.run("mise", "x", "http:gitruvius", "http:tarsci", "--", *command, **options)

    def copy(self):
        self.repo.parent.mkdir(parents=True, exist_ok=True)
        origin = subprocess.run(["git", "remote", "get-url", "origin"], cwd=self.source, check=True, capture_output=True, text=True).stdout
        if not re.search(rf"[:/]{re.escape(self.name)}(\.git)?/?\s*$", origin, re.I):
            raise Refused(f"{self.source} is a checkout of another project")
        subprocess.run(["git", "clone", "-q", "--no-checkout", self.source, self.repo], check=True, capture_output=True)
        self.git("fetch", "-q", self.source, "refs/remotes/origin/HEAD")
        self.base = self.git("rev-parse", "FETCH_HEAD")
        self.git("checkout", "-q", "-B", BRANCH, self.base)

    def tree(self):
        return self.git("rev-parse", "HEAD^{tree}")

    def commit(self, subject, body=""):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"[{BRANCH}] {subject}", *(("-m", body) if body else ()))

    def change(self):
        retired = [name for name in self.git("ls-files", ".repo").splitlines() if re.fullmatch(SCRIPT, name)]
        if len(retired) < len(COMMANDS):
            raise Refused("This project does not have the copied scripts")
        if self.adaptation and self.adaptation.exists():
            self.git("apply", self.adaptation)
        for name in set(self.git("grep", "-lE", r"\.repo/\{", "--", ":!*.md", codes=(0, 1)).splitlines()) - set(self.mentions()):
            (self.repo / name).write_text(relist((self.repo / name).read_text()))
        self.adapted = [name for name in self.git("diff", "--name-only").splitlines() if not name.endswith(".md")]
        with self.without(self.mentions()):
            for templates in ("previous/baseline", "baseline"):
                self.run(self.program, "baseline", "sync", "--from", self.kit / templates, "--apply")
        edited = []
        managed = json.loads((self.repo / ".repo/baseline.json").read_text())["files"]
        for name in self.git("ls-files", "-z", "--", "*.md").split("\0"):
            page = self.repo / name
            if not name or name in managed or page.name == "CHANGELOG.md" or page.is_symlink() or not page.exists():
                continue
            text = page.read_text()
            if "/decisions/" in name and not active(text):
                continue
            changed = rewrite(text)
            if changed != text:
                page.write_text(changed)
                edited.append(name)
        limits = self.repo / ".repo/reviewers.json"
        added = [] if limits.exists() else [".repo/reviewers.json"]
        if added:
            limits.write_text(json.dumps(REVIEWERS, indent=2) + "\n")
        self.record([*managed, *added])
        reasons = [f"Decision-unchanged: {name} | the same rule runs from a pinned program" for name in [*retired, *self.adapted]]
        reasons += [f"Brain-unchanged: {page} | the shared checks moved to pinned programs, the project did not change" for page in self.mapped(edited)]
        self.commit("chore: pin the shared checks", "\n".join(reasons))
        return edited, added

    def mentions(self):
        """The files that a person has read and that name a script without running it."""
        reviewed = self.adaptation and self.adaptation.with_suffix(".mentions")
        patterns = reviewed.read_text().split() if reviewed and reviewed.exists() else []
        names = self.git("ls-files", "--", *patterns).splitlines() if patterns else []
        return [name for name in names if (self.repo / name).exists()]

    @contextmanager
    def without(self, names):
        with tempfile.TemporaryDirectory(dir=self.repo.parent) as aside:
            for place, name in enumerate(names):
                (self.repo / name).rename(Path(aside, str(place)))
            try:
                yield
            finally:
                for place, name in enumerate(names):
                    (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
                    Path(aside, str(place)).rename(self.repo / name)

    def record(self, managed):
        path = self.repo / self.pinned("gitruvius", "decisions", "new", "pinned-tools", "--adr")
        where = [".repo/baseline.json", *(name for name in managed if not name.endswith(".md"))]
        fields = RECORD | {"Where": ", ".join(f"`{name}`" for name in where), "Tests": "`mise-tasks/check` and `.github/workflows/baseline.yml` run both programs."}
        text = re.sub(r"^# (DEC-\S+).*$", r"# \1 Pin the shared checks as programs", path.read_text(), count=1, flags=re.M)
        for field, value in fields.items():
            text, found = re.subn(rf"^\*\*{field}\*\*.*$", lambda _: f"**{field}** {value}", text, count=1, flags=re.M)
            if not found:
                raise Refused(f"A new decision has no field {field}")
        path.write_text(text)

    def mapped(self, edited):
        """The pages whose mapped files change without the page itself."""
        rules = self.repo / "brain/impact.json"
        if not rules.exists():
            return []
        self.git("add", "-A")
        changed = self.git("diff", "--cached", "--name-only").splitlines()
        pages = json.loads(rules.read_text())
        return [page for page, patterns in pages.items() if page not in edited and any(fnmatchcase(name, pattern) for name in changed for pattern in patterns)]

    def compare(self):
        """The frozen scripts and the pinned programs have to answer alike about this project."""
        scripts = self.kit / "previous/baseline/.repo"
        scanners = (self.repo / "mise-tasks/scan").read_text().split("mise x ")[1].split(" http:")[0].split()
        pairs = (
            (("python3", "-B", scripts / "decisions.py", "audit"), ("gitruvius", "decisions", "audit")),
            (("python3", "-B", scripts / "decisions.py", "index"), ("gitruvius", "decisions", "index")),
            (("python3", "-B", scripts / "brain.py", "--audit"), ("gitruvius", "brain", "check", "--audit")),
            (("python3", "-B", scripts / "reviewers.py", "--base", self.base), ("gitruvius", "review", "limits", "--base", self.base)),
            (("mise", "x", *scanners, "--", "python3", "-B", scripts / "security.py", "--base", self.base), ("mise-tasks/scan", "--base", self.base)),
        )
        # The frozen audit takes a stored copy of its own script for guidance.
        copies = self.git("ls-files", "--", ":(glob)?*/**/.repo/decisions.py").splitlines()
        for frozen, pinned in pairs:
            with self.without(copies if "audit" in frozen else []):
                before = self.run(*frozen)
                after = self.run(*pinned) if pinned[0] != "gitruvius" else self.pinned(*pinned)
            if before != after:
                raise Refused(f"{' '.join(map(str, pinned))} answers {after[-300:]!r} instead of {before[-300:]!r}")
        return after

    def verify(self):
        for command in (("baseline", "check"), ("decisions", "check", "--base", self.base), ("decisions", "audit"), ("brain", "check", "--base", self.base), ("review", "limits")):
            self.pinned("gitruvius", *command)
        self.pinned("gitruvius", "evidence", "scope", "--base", self.base, "--head", "HEAD")
        self.approve()
        return self.compare()

    def approve(self):
        """The commit has to hold exactly the files that the kit tells sOCRates to approve."""
        grouped = json.loads((self.repo / ".repo/baseline.json").read_text()).get("group_pr_checks")
        expected = json.loads((self.kit / "pins.json").read_text())["pinned-grouped" if grouped else "pinned"]
        rows = (row.split("\t") for row in self.git("ls-tree", "HEAD", "--", *expected).splitlines())
        found = {name: entry for entry, name in rows}
        wrong = [name for name, entry in expected.items() if found.get(name, "") != entry]
        if wrong:
            raise Refused(f"sOCRates would not approve {', '.join(wrong)}")

    def own_lint(self):
        """A lint that also fails without the change says nothing about it."""
        lint = ("mise", "x", "--", ".repo/lint")
        try:
            self.run(*lint)
            return "passes"
        except Refused as changed:
            self.git("stash", "-qu", codes=(0, 1))
            self.git("checkout", "-q", "--detach", self.base)
            try:
                self.run(*lint)
            except Refused:
                return "fails before the change too"
            finally:
                self.git("reset", "-q", "--hard")
                self.git("checkout", "-q", BRANCH)
            raise changed

    def restore(self):
        """A revert gives the earlier project back. The command gives the scripts of the frozen templates back, once the
        project's own files no longer use the new task."""
        if self.adapted:
            self.git("checkout", "-q", self.base, "--", *self.adapted)
        previous = ("baseline", "sync", "--from", self.kit / "previous/baseline")
        with self.without(self.mentions()):
            self.run(self.program, *previous, "--rollback", "--apply")
        self.run(self.program, *previous)
        for name in json.loads((self.repo / ".repo/baseline.json").read_text())["files"]:
            if (self.repo / name).read_bytes() != self.original(name):
                raise Refused(f"The rollback left another {name}")
        self.git("reset", "-q", "--hard")
        self.git("clean", "-qfd")
        self.git("revert", "--no-edit", "HEAD")
        if self.tree() != self.git("rev-parse", f"{self.base}^{{tree}}"):
            raise Refused("Reverting the change left another tree")

    def original(self, name):
        templates = self.kit / "previous/baseline"
        file = templates / name
        if name.startswith(".github/workflows/"):
            return (self.repo / name).read_bytes()
        return (file if file.exists() else templates / f"{name}.in").read_bytes()

    def rehearse(self, lint):
        started = time.monotonic()
        report = {"project": self.name}
        try:
            self.copy()
            report["base"] = self.base
            edited, report["added"] = self.change()
            report["pages"] = len(edited)
            report["files"] = len(self.git("diff", "--name-only", self.base).splitlines())
            report["scan"] = self.verify()
            if lint:
                report["lint"] = self.own_lint()
            patch = self.git("format-patch", "--stdout", "--binary", self.base) + "\n"
            self.restore()
            self.patch.parent.mkdir(parents=True, exist_ok=True)
            self.patch.write_text(patch)
            report["result"] = "ready"
        except (Refused, StopIteration, OSError, subprocess.CalledProcessError) as error:
            report |= {"result": "refused", "why": str(error)}
        return report | {"seconds": round(time.monotonic() - started, 1)}


def rollout(kit, target, checkouts, inventories, adaptations=None, lint=False):
    kit, target = Path(kit).resolve(), Path(target).resolve()
    if target.exists():
        raise SystemExit(f"{target} exists already")
    names = []
    for inventory in inventories:
        listing = json.loads(Path(inventory).read_text())
        names += listing.get("private", listing)
    env = os.environ | {"MISE_TRUSTED_CONFIG_PATHS": str(target), "GITRUVIUS_IDENTITIES": os.devnull, "MISE_TASK_RUN_AUTO_INSTALL": "false"}
    projects = [Project(name, Path(checkouts).resolve() / name.split("/")[-1], target, kit, adaptations and Path(adaptations).resolve(), env) for name in names]
    if not projects or len({project.patch for project in projects}) < len(projects):
        raise SystemExit("The inventories are empty or name a project twice")
    target.mkdir(parents=True)
    with ThreadPoolExecutor(4) as pool:
        report = list(pool.map(lambda project: project.rehearse(lint), projects))
    (target / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    if (target / "copies").exists():
        shutil.rmtree(target / "copies")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kit", help="the folder that `mise run kit` made")
    parser.add_argument("target", help="a new folder for the patches and the report")
    parser.add_argument("checkouts", help="the folder with a checkout of every project")
    parser.add_argument("inventories", nargs="+", help="the project lists, public or private")
    parser.add_argument("--adaptations", help="a folder of patches for projects that use the scripts themselves")
    parser.add_argument("--lint", action="store_true", help="also run each project's own lint")
    results = rollout(**vars(parser.parse_args()))
    print(json.dumps(results, indent=2))
    raise SystemExit(any(result["result"] != "ready" for result in results))
