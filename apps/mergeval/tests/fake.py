from copy import deepcopy

from .test_policy import policy

HEAD, BASE, MERGE, TREE, RESULT = ("a" * 40, "b" * 40, "c" * 40, "d" * 40, "e" * 40)


class Fake:
    def __init__(self, p=None):
        self.policy = p or policy()
        self.sent = []
        self.puts = []
        self.pr = dict(
            base=dict(
                repo=dict(id=1, full_name=self.policy.repo),
                ref=self.policy.branch,
                sha=BASE,
            ),
            head=dict(sha=HEAD),
            state="open",
            draft=False,
            auto_merge=None,
            mergeable=True,
            mergeable_state="clean",
            merged=False,
        )
        self.review = dict(
            headRefOid=HEAD,
            mergeCommit=None,
            baseRefName=self.policy.branch,
            reviewDecision=None,
            reviewThreads=dict(pageInfo=dict(hasNextPage=False), nodes=[]),
            latestReviews=dict(pageInfo=dict(hasNextPage=False), nodes=[]),
        )
        self.run = dict(
            id=42,
            event="workflow_dispatch",
            run_attempt=1,
            head_sha=BASE,
            head_branch=self.policy.branch,
            path=".github/workflows/mergeval.yml",
            display_title="Mergeval " + MERGE,
            status="completed",
            conclusion="success",
        )
        self.paths = {
            "": dict(data=dict(repository=dict(pullRequest=self.review))),
            "/git/ref/heads/" + self.policy.branch: dict(object=dict(sha=BASE)),
            "/git/commits/" + MERGE: dict(
                tree=dict(sha=TREE), parents=[dict(sha=BASE), dict(sha=HEAD)]
            ),
            "/contents/.github/workflows/mergeval.yml?ref=" + BASE: dict(
                type="file", sha="f" * 40
            ),
            f"/commits/{HEAD}/check-runs?per_page=100": dict(
                total_count=1,
                check_runs=[
                    dict(
                        name="test",
                        app=dict(id=123),
                        head_sha=HEAD,
                        status="completed",
                        conclusion="success",
                    )
                ],
            ),
            f"/commits/{HEAD}/statuses?per_page=100": [],
            "/actions/runs/42": self.run,
            "/actions/runs/42/jobs?per_page=100": dict(
                total_count=1,
                jobs=[dict(name="validate", run_attempt=1, conclusion="success")],
            ),
        }
        self.paths["/git/commits/" + RESULT] = deepcopy(
            self.paths["/git/commits/" + MERGE]
        )
        for n in (1, 2, 3):
            self.paths[f"/git/ref/pull/{n}/merge"] = {"object": {"sha": MERGE}}
            self.paths[f"/pulls/{n}"] = self.pr if n == 1 else deepcopy(self.pr)
            for path in [
                f"/issues/{n}/comments",
                f"/pulls/{n}/reviews",
                f"/pulls/{n}/comments",
            ]:
                self.paths[path + "?per_page=100"] = []

    def read(self, path, body=None):
        return self.paths[path]

    def start_next_run(self, run_id):
        previous = f"/actions/runs/{self.run['id']}"
        current = f"/actions/runs/{run_id}"
        self.run = dict(self.run, id=run_id, status="queued", conclusion=None)
        self.paths[current] = self.run
        jobs = "/jobs?per_page=100"
        self.paths[current + jobs] = deepcopy(self.paths[previous + jobs])

    def prepare_dispatch(self):
        return self.dispatch

    def dispatch(self, inputs):
        self.sent.append(inputs)
        return self.run["id"]

    def prepare_merge(self):
        assert self.policy.live

    def merge(self, number, head):
        self.puts.append((number, head))
        self.paths[f"/pulls/{number}"].update(merged=True, state="closed")
        self.review["mergeCommit"] = {"oid": RESULT}
        return RESULT


class DryRunInstallation:
    def __init__(self):
        self.repo = Fake()
        self.issued = []
        self.dispatches = []

    def request(self, method, path, token, body=None):
        policy = self.repo.policy
        if path == f"/app/installations/{policy.installation}/access_tokens":
            assert method == "POST"
            assert token == "signed"
            assert body["repository_ids"] == [policy.repository_id]
            permissions = body["permissions"]
            writes = {key for key, value in permissions.items() if value == "write"}
            assert writes <= {"actions"}
            self.issued.append(permissions)
            return {"token": "dispatcher" if writes else "reader"}

        if path == "/graphql":
            assert token == "reader" and method == "POST"
            assert body["query"].strip().startswith("query(")
            return self.repo.read("", body)

        root = "/repos/" + policy.repo
        assert path.startswith(root + "/")
        if method == "POST":
            assert token == "dispatcher"
            assert path == root + "/actions/workflows/mergeval.yml/dispatches"
            self.dispatches.append(body)
            return {"workflow_run_id": self.repo.run["id"]}
        assert token == "reader" and method == "GET"
        return self.repo.read(path.removeprefix(root))
