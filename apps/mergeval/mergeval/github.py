import base64
import json
import subprocess
import time
import urllib.error
import urllib.request
from http.client import HTTPException

from .engine import Refused as Refused
from .policy import Retry, Stop, require


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(method, path, token, body=None, *, budget=None, priority=False):
    resource = "graphql" if path == "/graphql" else "core"
    writing = method == "PUT" or path.endswith("/dispatches")
    if budget:
        budget.admit(resource, priority, writing)
    req = urllib.request.Request(
        "https://api.github.com" + path,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2026-03-10",
            "Content-Type": "application/json",
        },
        data=None if body is None else json.dumps(body).encode(),
    )
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=20) as response:
            try:
                data = json.load(response)
            except (OSError, ValueError, HTTPException):
                if budget:
                    budget.observe(resource, response.headers, 0)
                raise
            if budget:
                throttled = (
                    resource == "graphql"
                    and isinstance(data, dict)
                    and any(
                        isinstance(e, dict)
                        and (
                            e.get("type") == "RATE_LIMITED"
                            or "rate limit" in str(e.get("message", "")).lower()
                        )
                        for e in data.get("errors") or []
                    )
                )
                if budget.observe(
                    resource, response.headers, 429 if throttled else 200
                ):
                    raise Retry("GitHub GraphQL rate limit")
            require(
                'rel="next"' not in response.headers.get("Link", ""),
                "Incomplete GitHub page, inspect manually",
            )
            return data
    except urllib.error.HTTPError as error:
        reason = f"{method} {path.split('?')[0]} returned HTTP {error.code}"
        if budget:
            headers = dict(error.headers or {})
            if (
                error.code == 403
                and b"secondary rate limit" in error.read(8192).lower()
            ):
                headers["secondary rate limit"] = "1"
            if budget.observe(resource, headers, error.code):
                raise (Refused if writing else Retry)(
                    reason + ", GitHub rate limit"
                ) from None
        if error.code in (408, 429) or error.code >= 500:
            raise Retry(reason) from None
        if error.code in (403, 404, 405, 409, 422):
            raise Refused(reason) from None
        raise Stop(reason) from None
    except (OSError, ValueError, HTTPException):
        raise Retry(
            f"Unavailable or malformed response to {method} {path.split('?')[0]}"
        ) from None


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def jwt(app, key):
    now = int(time.time())
    claims = json.dumps({"iat": now - 60, "exp": now + 480, "iss": app}).encode()
    message = encode(b'{"alg":"RS256","typ":"JWT"}') + b"." + encode(claims)
    signature = subprocess.run(
        ["/usr/bin/openssl", "dgst", "-sha256", "-sign", key],
        input=message,
        capture_output=True,
        check=True,
    )
    return (message + b"." + encode(signature.stdout)).decode()


class GitHub:
    def __init__(self, policy, app, key, budget=None, journal=None):
        self.budget = budget
        self.journal = journal
        self.priority = False
        self.policy = policy
        self.root = "/repos/" + policy.repo
        self.app = app
        self.key = key
        self.expires = 0.0

    def request(self, *args):
        if self.budget is None:
            return request(*args)
        return request(*args, budget=self.budget, priority=self.priority)

    def token(self, permissions):
        return self.request(
            "POST",
            f"/app/installations/{self.policy.installation}/access_tokens",
            jwt(self.app, self.key),
            {"repository_ids": [self.policy.repository_id], "permissions": permissions},
        )["token"]

    def read(self, path, body=None):
        if time.monotonic() >= self.expires:
            self.reader = self.token(
                dict.fromkeys(
                    ["pull_requests", "contents", "checks", "statuses", "actions"],
                    "read",
                )
            )
            self.expires = time.monotonic() + 3000
        if body is not None:
            return self.request("POST", "/graphql", self.reader, body)
        return self.request("GET", self.root + path, self.reader)

    def prepare_dispatch(self):
        token = self.token({"actions": "write"})

        def dispatch(inputs, workflow="mergeval.yml"):
            return self.request(
                "POST",
                self.root + f"/actions/workflows/{workflow}/dispatches",
                token,
                {"ref": self.policy.branch, "inputs": inputs},
            )["workflow_run_id"]

        return dispatch

    def prepare_merge(self):
        require(self.policy.live, "Dry run cannot acquire merge permission")
        self.writer = self.token({"contents": "write"})

    def merge(self, number, head):
        result = self.request(
            "PUT",
            self.root + f"/pulls/{number}/merge",
            self.writer,
            {"sha": head, "merge_method": self.policy.method},
        )
        require(result["merged"] is True, "GitHub declined merge")
        return result["sha"]
