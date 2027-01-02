import base64
import hashlib
import json
import os
import re
import ssl
import subprocess
import sys
import threading
import time
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WORK = Path(os.environ["WORK"])
READS = ["pull_requests", "contents", "checks", "statuses", "actions"]
BLOB = "f" * 40
PREVIEW = "9" * 40


def oid(*parts):
    return hashlib.sha1("/".join(map(str, parts)).encode()).hexdigest()


def reply(status, data=None, **headers):
    return status, {k.replace("_", "-"): v for k, v in headers.items()}, data


class Repository:
    def __init__(self, name, number, installation):
        self.name = name
        self.number = number
        self.installation = installation
        self.base = oid(name, "base")
        self.commits = {}
        self.pulls = {}
        self.extra = {}

    def open(self, number, **fields):
        self.pulls[number] = pull = dict(
            head=oid(self.name, number, "head"),
            tree=oid(self.name, number, "tree"),
            state="open",
            draft=False,
            auto_merge=None,
            mergeable=True,
            mergeable_state="clean",
            merged=False,
            result=None,
            title=f"Change {number}",
            body="",
            decision=None,
            threads=[],
            latest=[],
            comments=[],
            reviews=[],
            notes=[],
            conclusion="success",
        )
        pull.update(fields)
        return pull["head"]

    def candidate(self, number):
        pull = self.pulls[number]
        sha = oid(self.name, number, pull["head"], self.base)
        self.commits[sha] = dict(
            tree=dict(sha=pull["tree"]),
            parents=[dict(sha=self.base), dict(sha=pull["head"])],
        )
        return sha

    def merge(self, number, method):
        pull = self.pulls[number]
        sha = oid(self.candidate(number), "merged")
        parents = [dict(sha=self.base), dict(sha=pull["head"])]
        self.commits[sha] = dict(
            tree=dict(sha=pull["tree"]),
            parents=parents[:1] if method == "squash" else parents,
        )
        pull.update(merged=True, state="closed", result=sha)
        self.base = sha
        return sha


class World:
    def __init__(self):
        self.lock = threading.RLock()
        self.repositories = {}
        self.runs = {}
        self.tokens = {}
        self.calls = []
        self.dispatches = []
        self.merges = []
        self.rules = []
        self.broken = []

    def repository(self, name="Arzaroth/Example", number=1, installation=2):
        self.repositories[name] = Repository(name, number, installation)
        return self.repositories[name]

    def rule(self, pattern, act, times=1):
        self.rules.append([re.compile(pattern), act, times])

    def save(self):
        return deepcopy((self.repositories, self.runs, self.tokens))

    def load(self, saved):
        self.repositories, self.runs, self.tokens = deepcopy(saved)
        for found in (self.calls, self.dispatches, self.merges, self.rules):
            found.clear()

    def finish(self, run, conclusion="success"):
        with self.lock:
            self.runs[run].update(status="completed", conclusion=conclusion)

    def event(self, run, **fields):
        row = self.runs[run]
        repository = self.repositories[row["repository"]]
        return (
            dict(
                action="completed",
                workflow_run=dict(id=run, head_branch=row["head_branch"]),
                repository=dict(id=repository.number, full_name=repository.name),
                installation=dict(id=repository.installation),
            )
            | fields
        )

    def answer(self, method, path, token, body):
        with self.lock:
            self.calls.append((method, path))
            call = (method, path, token, body)
            for rule in self.rules:
                if rule[2] and rule[0].search(f"{method} {path}"):
                    rule[2] -= 1
                    found = rule[1](*call) if callable(rule[1]) else rule[1]
                    if found is not None:
                        return found
            return self.serve(*call)

    def serve(self, method, path, token, body):
        found = re.fullmatch(r"/app/installations/(\d+)/access_tokens", path)
        if found:
            return self.issue(int(found[1]), token, body)
        issued = self.tokens.get(token)
        if issued is None:
            return reply(401)
        if path == "/graphql":
            return self.graphql(issued, body)
        repository = next(
            (
                r
                for r in self.repositories.values()
                if path.startswith(f"/repos/{r.name}/")
            ),
            None,
        )
        if repository is None or repository.number not in issued["repositories"]:
            return reply(404)
        rest = path.removeprefix(f"/repos/{repository.name}")
        if method == "GET":
            data = (
                self.read(repository, rest)
                if issued["permissions"] == dict.fromkeys(READS, "read")
                else None
            )
            return reply(404) if data is None else reply(200, data)
        return self.write(repository, method, rest, issued["permissions"], body)

    def issue(self, installation, token, body):
        header, claims, signature = token.split(".")
        pad = [
            base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
            for part in (header, claims, signature)
        ]
        (WORK / "signature").write_bytes(pad[2])
        subprocess.run(
            [
                "openssl",
                "dgst",
                "-sha256",
                "-verify",
                WORK / "public.pem",
                "-signature",
                WORK / "signature",
            ],
            input=f"{header}.{claims}".encode(),
            stdout=subprocess.DEVNULL,
            check=True,
        )
        issued = json.loads(pad[1])
        if (
            json.loads(pad[0]) != {"alg": "RS256", "typ": "JWT"}
            or issued["iss"] != 10001
        ):
            return reply(401)
        if not issued["iat"] <= time.time() < issued["exp"] <= issued["iat"] + 600:
            return reply(401)
        owned = {
            r.number
            for r in self.repositories.values()
            if r.installation == installation
        }
        if not body["repository_ids"] or not owned.issuperset(body["repository_ids"]):
            return reply(422)
        secret = f"ghs_{len(self.tokens)}_" + oid(len(self.tokens), time.time())
        self.tokens[secret] = dict(
            installation=installation,
            repositories=body["repository_ids"],
            permissions=body["permissions"],
        )
        return reply(201, dict(token=secret))

    def graphql(self, issued, body):
        wanted = body["variables"]
        repository = self.repositories[f"{wanted['owner']}/{wanted['name']}"]
        if repository.number not in issued["repositories"]:
            return reply(404)
        pull = repository.pulls[wanted["number"]]
        complete = dict(hasNextPage=False)
        if "mergeCommit" in body["query"]:
            data = dict(mergeCommit=pull["result"] and dict(oid=pull["result"]))
        else:
            data = dict(
                headRefOid=pull["head"],
                baseRefName="master",
                reviewDecision=pull["decision"],
                title=pull["title"],
                body=pull["body"],
                reviewThreads=dict(pageInfo=complete, nodes=pull["threads"]),
                latestReviews=dict(pageInfo=complete, nodes=pull["latest"]),
            )
        return reply(200, dict(data=dict(repository=dict(pullRequest=data))))

    def read(self, repository, path):
        if path in repository.extra:
            return repository.extra[path]
        if path == "/git/ref/heads/master":
            return dict(object=dict(sha=repository.base))
        if found := re.fullmatch(r"/git/commits/(\w+)", path):
            return repository.commits.get(found[1])
        if found := re.fullmatch(
            r"/contents/\.github/workflows/mergeval(-preview)?\.yml\?ref=(\w+)", path
        ):
            return dict(type="file", sha=PREVIEW if found[1] else BLOB)
        if found := re.fullmatch(r"/actions/runs/(\d+)(/jobs\?per_page=100)?", path):
            run = self.runs.get(int(found[1]))
            if run and run["repository"] != repository.name:
                return None
            if found[2] and run:
                job = dict(name="validate", run_attempt=1, conclusion=run["conclusion"])
                return dict(total_count=1, jobs=[job])
            return run
        if found := re.fullmatch(
            r"/commits/(\w+)/(check-runs|statuses)\?per_page=100", path
        ):
            if found[2] == "statuses":
                return []
            pull = next(p for p in repository.pulls.values() if p["head"] == found[1])
            check = dict(
                name="test", app=dict(id=123), head_sha=found[1], status="completed"
            )
            return dict(
                total_count=1, check_runs=[check | dict(conclusion=pull["conclusion"])]
            )
        found = re.fullmatch(
            r"/(pulls|issues|git/ref/pull)/(\d+)(/\w+)?(\?per_page=100)?", path
        )
        pull = repository.pulls.get(int(found[2])) if found else None
        if pull is None:
            return None
        number = int(found[2])
        lists = {
            "issues/comments": "comments",
            "pulls/reviews": "reviews",
            "pulls/comments": "notes",
        }
        if found[1] == "git/ref/pull":
            return dict(object=dict(sha=repository.candidate(number)))
        if found[3]:
            return pull[lists[found[1] + found[3]]]
        target = dict(
            repo=dict(id=repository.number, full_name=repository.name),
            ref="master",
            sha=repository.base,
        )
        shown = (
            "state",
            "draft",
            "auto_merge",
            "mergeable",
            "mergeable_state",
            "merged",
        )
        return dict(base=target, head=dict(sha=pull["head"])) | {
            key: pull[key] for key in shown
        }

    def write(self, repository, method, path, permissions, body):
        if found := re.fullmatch(
            r"/actions/workflows/(mergeval(?:-preview)?\.yml)/dispatches", path
        ):
            if (
                method != "POST"
                or permissions != {"actions": "write"}
                or body["ref"] != "master"
            ):
                return reply(403)
            run = 100 + len(self.runs)
            inputs = body["inputs"]
            title = f"Mergeval {inputs.get('candidate')}"
            if "preview" in found[1]:
                title = f"Preview {inputs['predecessor']} {inputs['head']}"
            self.runs[run] = dict(
                id=run,
                event="workflow_dispatch",
                run_attempt=1,
                head_sha=repository.base,
                head_branch="master",
                path=".github/workflows/" + found[1],
                display_title=title,
                status="queued",
                conclusion=None,
                repository=repository.name,
            )
            self.dispatches.append(
                dict(run=run, workflow=found[1], repository=repository.name, **inputs)
            )
            return reply(200, dict(workflow_run_id=run))
        found = re.fullmatch(r"/pulls/(\d+)/merge", path)
        if not found or method != "PUT" or permissions != {"contents": "write"}:
            return reply(403)
        pull = repository.pulls[int(found[1])]
        if pull["merged"] or body["sha"] != pull["head"]:
            return reply(409)
        sha = repository.merge(int(found[1]), body["merge_method"])
        self.merges.append(
            dict(
                number=int(found[1]),
                head=body["sha"],
                method=body["merge_method"],
                result=sha,
            )
        )
        return reply(200, dict(merged=True, sha=sha))


class Front(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def respond(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length)) if length else None
        token = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
        wanted = ("application/vnd.github+json", "2026-03-10")
        if (
            self.headers.get("Accept"),
            self.headers.get("X-GitHub-Api-Version"),
        ) != wanted:
            self.server.world.broken.append(("headers", dict(self.headers)))
        try:
            status, headers, data = self.server.world.answer(
                self.command, self.path, token, body
            )
        except Exception as error:
            self.server.world.broken.append((self.command, self.path, repr(error)))
            status, headers, data = reply(500)
        raw = (
            data
            if isinstance(data, bytes)
            else json.dumps({} if data is None else data).encode()
        )
        self.close_connection = True
        if status is None:
            return
        self.send_response(status)
        for name, value in (
            {"Content-Length": str(len(raw)), "Connection": "close"} | headers
        ).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_POST = do_PUT = respond


class Forge(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, world):
        super().__init__(("127.0.0.1", 443), Front)
        self.world = world
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(WORK / "tls.pem", WORK / "tls.key")
        self.socket = context.wrap_socket(
            self.socket, server_side=True, do_handshake_on_connect=False
        )
        threading.Thread(
            target=self.serve_forever, kwargs=dict(poll_interval=0.02), daemon=True
        ).start()

    def handle_error(self, request, client_address):
        error = sys.exception()
        if not isinstance(error, (ssl.SSLError, ConnectionError)):
            self.world.broken.append(("request", repr(error)))

    def stop(self):
        self.shutdown()
        self.server_close()
