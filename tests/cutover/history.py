#!/usr/bin/env python3
"""Export a repository from GitHub, restore the export and compare it with the original.

Usage: history.py TARGET_DIRECTORY OWNER/NAME...

Reads the forge only. Keep the target private."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LISTS = {
    "issues": "issues?state=all",
    "comments": "issues/comments",
    "pulls": "pulls?state=all",
    "review-comments": "pulls/comments",
    "labels": "labels",
    "releases": "releases",
}
TOTALS = """query($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    issues(first: 100, after: $after) { totalCount pageInfo { hasNextPage } nodes { comments { totalCount } } }
    pullRequests(first: 100, after: $after) {
      totalCount
      pageInfo { hasNextPage }
      nodes { comments { totalCount } reviews { totalCount } reviewThreads(first: 100) { totalCount nodes { comments { totalCount } } } }
    }
    releases { totalCount }
  }
}"""


def call(*command, cwd=None):
    return subprocess.run([*map(str, command)], cwd=cwd, check=True, capture_output=True, text=True).stdout


def listing(path):
    pages = json.loads(call("gh", "api", "--paginate", "--slurp", path + ("&" if "?" in path else "?") + "per_page=100"))
    if pages and isinstance(pages[0], dict):
        rows = [row for page in pages for row in page["check_runs"]]
        if len(rows) != pages[0]["total_count"]:
            raise SystemExit(f"{path} has {pages[0]['total_count']} entries and gave {len(rows)}")
        return rows
    return [row for page in pages for row in page]


def totals(repository):
    """What GitHub says the repository holds."""
    owner, name = repository.split("/")
    answer = json.loads(call("gh", "api", "graphql", "-f", f"query={TOTALS}", "-f", f"owner={owner}", "-f", f"name={name}"))["data"]["repository"]
    pulls, issues = answer["pullRequests"], answer["issues"]
    if pulls["pageInfo"]["hasNextPage"] or issues["pageInfo"]["hasNextPage"]:
        raise SystemExit(f"{repository} has more than 100 issues or PRs, which this export cannot count")
    if any(pull["reviewThreads"]["totalCount"] > len(pull["reviewThreads"]["nodes"]) for pull in pulls["nodes"]):
        raise SystemExit(f"{repository} has a PR with more than 100 review threads, which this export cannot count")
    threads = [thread for pull in pulls["nodes"] for thread in pull["reviewThreads"]["nodes"]]
    return {
        "issues": issues["totalCount"] + pulls["totalCount"],
        "comments": sum(row["comments"]["totalCount"] for row in issues["nodes"] + pulls["nodes"]),
        "pulls": pulls["totalCount"],
        "review-comments": sum(thread["comments"]["totalCount"] for thread in threads),
        "reviews": sum(pull["reviews"]["totalCount"] for pull in pulls["nodes"]),
        "releases": answer["releases"]["totalCount"],
    }


def refs(text):
    """Branches, tags and PR heads. A bundle also lists HEAD, and GitHub lists its own merge previews."""
    rows = [line.split() for line in text.splitlines()]
    return {name: commit for commit, name in rows if name.startswith("refs/") and not re.search(r"^refs/pull/\d+/merge$|\^\{\}$", name)}


def restore(bundle, scratch):
    """A mirror made from nothing but the bundle."""
    mirror = Path(scratch) / "restored.git"
    call("git", "clone", "-q", "--mirror", bundle, mirror)
    call("git", "fsck", "--full", "--strict", "--no-dangling", cwd=mirror)
    return refs(call("git", "for-each-ref", "--format=%(objectname) %(refname)", cwd=mirror))


def export(repository, target, address="https://github.com/"):
    folder = target / repository.replace("/", "-")
    folder.mkdir()
    counted = totals(repository)
    found = {name: listing(f"repos/{repository}/{path}") for name, path in LISTS.items()}
    found["reviews"] = [row for pull in found["pulls"] for row in listing(f"repos/{repository}/pulls/{pull['number']}/reviews")]
    heads = sorted({pull["head"]["sha"] for pull in found["pulls"]} | {pull["merge_commit_sha"] for pull in found["pulls"] if pull["merged_at"]})
    found["statuses"] = [row | {"commit": head} for head in heads for row in listing(f"repos/{repository}/commits/{head}/statuses")]
    found["check-runs"] = [row for head in heads for row in listing(f"repos/{repository}/commits/{head}/check-runs?filter=all")]
    for name, rows in found.items():
        (folder / f"{name}.json").write_text(json.dumps(rows, indent=1) + "\n")
    with tempfile.TemporaryDirectory() as scratch:
        mirror, bundle = Path(scratch) / "mirror.git", folder / "history.bundle"
        call("git", "clone", "-q", "--mirror", f"{address}{repository}", mirror)
        original = refs(call("git", "ls-remote", mirror))
        call("git", "bundle", "create", bundle, "--all", cwd=mirror)
        problems = [] if restore(bundle, scratch) == original else ["the restored references differ"]
    saved = {name: len(json.loads((folder / f"{name}.json").read_text())) for name in found}
    problems += [f"{name}: {saved[name]} saved, {count} on GitHub" for name, count in counted.items() if saved[name] != count]
    sums = [f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}" for path in sorted(folder.iterdir())]
    (folder / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    return {"repository": repository, "references": len(original), "saved": saved, "problems": problems}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    os.umask(0o077)
    place = Path(sys.argv[1]).resolve()
    place.mkdir(parents=True)
    reports = [export(repository, place) for repository in sys.argv[2:]]
    print(json.dumps(reports, indent=2))
    raise SystemExit(any(report["problems"] for report in reports))
