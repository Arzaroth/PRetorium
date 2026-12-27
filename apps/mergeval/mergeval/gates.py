import re
from urllib.parse import quote

from .policy import Retry, digest, require, sha

QUERY = """
query($owner:String!, $name:String!, $number:Int!) {
  repository(owner:$owner,name:$name){
    pullRequest(number:$number){
      headRefOid baseRefName reviewDecision title body
      reviewThreads(first:100){pageInfo{hasNextPage} nodes{id isResolved}}
      latestReviews(first:100){pageInfo{hasNextPage} nodes{
        author{login} state commit{oid} updatedAt
      }}
    }
  }
}
"""


MERGED = """
query($owner:String!, $name:String!, $number:Int!) {
  repository(owner:$owner,name:$name){
    pullRequest(number:$number){mergeCommit{oid}}
  }
}
"""


def pull_query(api, number, query):
    owner, name = api.policy.repo.split("/")
    data = api.read(
        "",
        {"query": query, "variables": {"owner": owner, "name": name, "number": number}},
    )
    require(not data.get("errors"), "Incomplete GraphQL review data")
    return data["data"]["repository"]["pullRequest"]


def merged_commit(api, number):
    commit = pull_query(api, number, MERGED)["mergeCommit"]
    require(commit, "Merged commit not visible yet")
    return sha(commit["oid"])


def feedback(api, number, head):
    p = api.policy
    name = p.repo.split("/")[1]
    pr = pull_query(api, number, QUERY)
    require(
        pr["headRefOid"] == head and pr["baseRefName"] == p.branch,
        "PR moved during review",
    )
    require(
        pr["reviewDecision"] in (None, "APPROVED"),
        "GitHub review requirements outstanding",
    )
    for field in ("reviewThreads", "latestReviews"):
        require(
            not pr[field]["pageInfo"]["hasNextPage"],
            "Too many review records to verify",
        )
    require(
        all(t["isResolved"] is True for t in pr["reviewThreads"]["nodes"]),
        "Resolve outstanding threads",
    )
    latest = pr["latestReviews"]["nodes"]
    require(all(r["state"] != "CHANGES_REQUESTED" for r in latest), "Changes requested")
    comments = api.read(f"/issues/{number}/comments?per_page=100")
    reviews = api.read(f"/pulls/{number}/reviews?per_page=100")
    inline = api.read(f"/pulls/{number}/comments?per_page=100")
    people = {
        r["user"]["login"]
        for r in reviews
        if r["user"]["type"] == "User"
        and r["state"] == "APPROVED"
        and r["commit_id"] == head
    }
    approvals = {
        r["author"]["login"]
        for r in latest
        if r["state"] == "APPROVED" and r["commit"]["oid"] == head
    }
    require(len(people & approvals) >= p.approvals, "Missing current human approvals")
    if p.ocr == "hosted":
        marker = f"<!-- ocr-v1 {name} {number} {head} -->"
        require(
            any(
                c["user"]["login"] == p.statuses["OCR / review"]
                and c["body"].startswith(marker)
                and "### Open Code Review" in c["body"]
                and "Review skipped" not in c["body"]
                for c in comments
            ),
            "Missing hosted OCR overview for head",
        )
    if p.coderabbit:
        require(
            any(
                r["user"]["login"] == "coderabbitai[bot]"
                and r["commit_id"] == head
                and r["state"] in ("COMMENTED", "APPROVED")
                and re.search(
                    r"Actionable comments posted: [0-9]+|No actionable comments were generated",
                    r["body"],
                )
                for r in reviews
            ),
            "Missing CodeRabbit verdict for head",
        )
    return digest([pr, comments, reviews, inline])


def checks(api, head):
    p = api.policy
    runs = api.read(f"/commits/{head}/check-runs?per_page=100")
    require(runs["total_count"] == len(runs["check_runs"]), "Incomplete checks")
    for name, app in p.checks.items():
        matches = [r for r in runs["check_runs"] if r["name"] == name]
        require(
            len(matches) == 1
            and matches[0]["app"]["id"] == app
            and matches[0]["head_sha"] == head
            and matches[0]["status"] == "completed"
            and matches[0]["conclusion"] == "success",
            f"Missing, ambiguous or unsuccessful check: {name}",
        )
    statuses = api.read(f"/commits/{head}/statuses?per_page=100")
    for name, actor in p.statuses.items():
        matches = [s for s in statuses if s["context"] == name]
        require(
            matches
            and matches[0]["creator"]["login"] == actor
            and matches[0]["state"] == "success",
            f"Missing or unsuccessful status: {name}",
        )


def tips(api, number, head):
    p = api.policy
    pr = api.read(f"/pulls/{number}")
    require(
        pr["base"]["repo"]["id"] == p.repository_id
        and pr["base"]["repo"]["full_name"] == p.repo
        and pr["base"]["ref"] == p.branch
        and pr["head"]["sha"] == head,
        "Repository, branch or reviewed head changed",
    )
    require(
        pr["state"] == "open" and pr["draft"] is False and pr["auto_merge"] is None,
        "PR closed, draft or auto-merge enabled",
    )
    if pr["mergeable"] is None or pr["mergeable_state"] == "unknown":
        raise Retry("Waiting for GitHub mergeability")
    require(
        pr["mergeable"] is True and pr["mergeable_state"] == "clean",
        "PR blocked or conflicting: " + pr["mergeable_state"],
    )
    candidate = api.read(f"/git/ref/pull/{number}/merge")["object"]["sha"]
    base = api.read("/git/ref/heads/" + quote(p.branch, safe="/"))["object"]["sha"]
    require(base == pr["base"]["sha"], "Target moved, inspect again")
    return sha(base), sha(candidate)


def snapshot(api, number, head):
    p = api.policy
    sha(head)
    base, candidate = tips(api, number, head)
    commit = api.read("/git/commits/" + candidate)
    require(
        [v["sha"] for v in commit["parents"]] == [base, head],
        "Stale test merge parents",
    )
    workflow = api.read("/contents/.github/workflows/mergeval.yml?ref=" + base)
    require(
        workflow["type"] == "file" and workflow["sha"] == p.workflow_blob,
        "Target workflow changed, audit before enrolling",
    )
    checks(api, head)
    return dict(
        base=base,
        candidate=candidate,
        tree=sha(commit["tree"]["sha"]),
        feedback=feedback(api, number, head),
    )


def inputs(row):
    return {k: row[k] for k in ("head", "base", "candidate", "tree")}


def validated(api, row):
    path = f"/actions/runs/{row['run']}"
    run = api.read(path)
    require(
        run["id"] == row["run"]
        and run["event"] == "workflow_dispatch"
        and run["run_attempt"] == 1
        and run["head_sha"] == row["base"]
        and run["head_branch"] == api.policy.branch
        and run["path"] == ".github/workflows/mergeval.yml"
        and run["display_title"] == "Mergeval " + row["candidate"],
        "Wrong CI run, attempt or target",
    )
    if run["status"] != "completed":
        return False
    require(
        run["conclusion"] == "success",
        f"Integration CI {run['conclusion']}, inspect run {row['run']}",
    )
    jobs = api.read(path + "/jobs?per_page=100")
    require(
        jobs["total_count"] == len(jobs["jobs"]) == 1
        and jobs["jobs"][0]["name"] == "validate"
        and jobs["jobs"][0]["conclusion"] == "success"
        and jobs["jobs"][0]["run_attempt"] == 1,
        "Missing or skipped validation job",
    )
    return True
