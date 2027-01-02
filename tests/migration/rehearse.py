#!/usr/bin/env python3
"""Import the frozen sources into a disposable clone and check every layer."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILTER = ["uvx", "git-filter-repo==2.47.0", "--force", "--quiet"]
REFERENCES = r"""
import re
return re.sub(rb"(?<![\w/#&])#(\d+)\b", rb"REPOSITORY#\1", message)
"""


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def owner(path, rules):
    matches = [rule for rule in rules if path == rule or path.startswith(rule) and rule[-1] in "/-"]
    return max(matches, key=len, default=None)


def assign(component, paths):
    """Give every upstream path to one layer or to the reason it stays behind."""
    rules = {rule: None for rule in component["left"]}
    for layer in component["layers"]:
        for rule in layer["paths"]:
            check(rule not in rules, f"{rule} is listed twice")
            rules[rule] = layer["name"]
    chosen = {path: owner(path, rules) for path in paths}
    unlisted = [path for path, rule in chosen.items() if rule is None]
    check(not unlisted, f"Not accounted for in {component['source']}: {unlisted}")
    unused = set(rules) - set(chosen.values())
    check(not unused, f"Nothing matches in {component['source']}: {sorted(unused)}")
    return {path: rules[rule] for path, rule in chosen.items()}


def filtered(source, commit, component, paths, target):
    subprocess.run(["git", "init", "--quiet", "--initial-branch=import", target], check=True)
    git(target, "fetch", "--quiet", source, commit)
    git(target, "reset", "--quiet", "--hard", "FETCH_HEAD")
    listing = target.with_suffix(".paths")
    listing.write_text("".join(f"literal:{path}\n" for path in paths))
    callback = REFERENCES.replace("REPOSITORY", component["repository"])
    subprocess.run(
        [*FILTER, "--paths-from-file", listing, "--to-subdirectory-filter", component["into"], "--message-callback", callback],
        cwd=target,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return git(target, "rev-parse", "HEAD")


def rehearse(component, source, commit, clone, work, build):
    upstream = work / f"{component['source']}.git"
    subprocess.run(["git", "init", "--quiet", "--bare", upstream], check=True)
    git(upstream, "fetch", "--quiet", source, commit)
    tree = {}
    for row in git(upstream, "ls-tree", "-r", commit).splitlines():
        meta, path = row.split("\t")
        tree[path] = meta
    layers = assign(component, tree)
    people = set(git(upstream, "log", "--format=%an <%ae>", commit).splitlines())
    for layer in component["layers"]:
        name = f"{component['source']}-{layer['name']}"
        paths = [path for path, chosen in layers.items() if chosen == layer["name"]]
        first, second = (
            filtered(upstream, commit, component, paths, work / f"{name}-{run}")
            for run in (1, 2)
        )
        check(first == second, f"{name}: filtering twice gave different histories")
        base = git(clone, "rev-parse", "HEAD")
        git(clone, "fetch", "--quiet", work / f"{name}-1", "import")
        git(clone, "merge", "--quiet", "--no-ff", "--allow-unrelated-histories", "-m", f"Import {name}", "FETCH_HEAD")
        into = component["into"]
        found = {}
        for row in git(clone, "ls-tree", "-r", "HEAD", "--", *(f"{into}/{p}" for p in paths)).splitlines():
            meta, path = row.split("\t")
            found[path.removeprefix(f"{into}/")] = meta
        check(found == {path: tree[path] for path in paths}, f"{name}: imported files differ")
        authors = set(git(clone, "log", "--format=%an <%ae>", "FETCH_HEAD").splitlines())
        check(authors <= people, f"{name}: unexpected author")
        changed = git(clone, "diff", "--name-only", base, "HEAD").splitlines()
        check(len(changed) == len(paths), f"{name}: changed files outside the import")
        limits = [str(ROOT / "assets/baseline/.repo/reviewers.py"), "--base", base]
        subprocess.run(["python3", *limits], cwd=clone, check=True)
        if build:
            for command in layer["verify"]:
                subprocess.run(["bash", "-c", command], cwd=clone / into, check=True)
        commits = git(clone, "rev-list", "--count", "FETCH_HEAD")
        print(f"{name}: {len(paths)} files, {commits} commits, {first[:12]}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-build", action="store_true", help="check the history only")
    for name in ("mergeval", "socrates"):
        parser.add_argument(f"--{name}", help="fetch the pin from this clone")
    args = parser.parse_args()
    pins = json.loads((ROOT / "contracts/review/sources.json").read_text())
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        clone = work / "pretorium"
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", ROOT, clone], check=True)
        git(clone, "remote", "remove", "origin")
        git(clone, "config", "user.name", "Rehearsal")
        git(clone, "config", "user.email", "rehearsal@example.invalid")
        for component in json.loads((HERE / "imports.json").read_text()):
            pin = pins[component["source"]]
            override = getattr(args, component["source"])
            source = str(Path(override).resolve()) if override else pin["url"]
            rehearse(component, source, pin["commit"], clone, work, not args.no_build)


if __name__ == "__main__":
    main()
