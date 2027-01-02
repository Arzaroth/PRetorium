#!/usr/bin/env python3
"""Measure what delivering a change cost, from the public record on GitHub.

Usage: effort.py SINCE UNTIL INVENTORY...

Dates are inclusive, as in 2026-12-01. Reads the forge only and refuses a private inventory. Run it again with the
same definitions after the cutover."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

PULLS = """query($search: String!, $endCursor: String) {
  search(type: ISSUE, query: $search, first: 50, after: $endCursor) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes { ... on PullRequest { title createdAt mergedAt commits { totalCount } reviewThreads { totalCount } } }
  }
}"""
UNKNOWN = ["human minutes", "interruptions", "model cost", "escaped defects", "changes blocked by a wrong finding"]


def call(*command):
    return json.loads(subprocess.run(["gh", "api", "--paginate", "--slurp", *command], check=True, capture_output=True, text=True).stdout)


def minutes(start, end):
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() / 60


def whole(name, rows, total):
    if len(rows) != total:
        raise SystemExit(f"GitHub gave {len(rows)} of {total} {name}")
    return rows


def runs(repository, since, until):
    """GitHub lists 1000 runs at most, so a longer list is read in halves."""
    pages = call(f"repos/{repository}/actions/runs?event=pull_request&status=completed&per_page=100&created={since}..{until}")
    total, first, last = pages[0]["total_count"], date.fromisoformat(since), date.fromisoformat(until)
    if total > 1000 and first < last:
        middle = first + (last - first) // 2
        return runs(repository, since, str(middle)) + runs(repository, str(middle + timedelta(days=1)), until)
    return whole(f"runs of {repository}", [row for page in pages for row in page["workflow_runs"]], total)


def spent(repository, run):
    """GitHub lists the last attempt of a run only."""
    earlier = [call(f"repos/{repository}/actions/runs/{run['id']}/attempts/{number}")[0] for number in range(1, run["run_attempt"])]
    return sum(minutes(attempt["run_started_at"], attempt["updated_at"]) for attempt in [*earlier, run])


def measure(repository, since, until):
    if call(f"repos/{repository}")[0]["visibility"] != "public":
        raise SystemExit(f"{repository} is not public, and the result is")
    pages = call("graphql", "-f", f"query={PULLS}", "-f", f"search=repo:{repository} is:pr is:merged merged:{since}..{until}")
    pages = [page["data"]["search"] for page in pages]
    pulls = whole(f"PRs of {repository}", [row for page in pages for row in page["nodes"]], pages[0]["issueCount"])
    checks = runs(repository, since, until)
    count = len(pulls)
    return {
        "repository": repository,
        "merged": count,
        "hours open, median": round(median(minutes(pull["createdAt"], pull["mergedAt"]) for pull in pulls) / 60, 1) if pulls else None,
        "commits, median": median(pull["commits"]["totalCount"] for pull in pulls) if pulls else None,
        "review threads per PR": round(sum(pull["reviewThreads"]["totalCount"] for pull in pulls) / count, 1) if pulls else None,
        "check minutes per PR": round(sum(spent(repository, run) for run in checks) / count) if pulls else None,
        "failed runs": sum(run["conclusion"] == "failure" for run in checks),
        "passed on a rerun": sum(run["conclusion"] == "success" and run["run_attempt"] > 1 for run in checks),
        "reverts": sum(pull["title"].lower().startswith("revert") for pull in pulls),
    }


def main(since, until, *inventories):
    listings = [json.loads(Path(inventory).read_text()) for inventory in inventories]
    if any("private" in listing for listing in listings):
        raise SystemExit("The result is public. Name public inventories only")
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda name: measure(name, since, until), [name for listing in listings for name in listing]))
    return {"since": since, "until": until, "repositories": found, "unknown": UNKNOWN}


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    print(json.dumps(main(*sys.argv[1:]), indent=2))
