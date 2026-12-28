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


def request(method, path, token, body=None):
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
            require(
                'rel="next"' not in response.headers.get("Link", ""),
                "Incomplete GitHub page, inspect manually",
            )
            return json.load(response)
    except urllib.error.HTTPError as error:
        reason = f"{method} {path.split('?')[0]} returned HTTP {error.code}"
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
    def __init__(self, policy, app, key):
        self.policy = policy
        self.root = "/repos/" + policy.repo
        self.app = app
        self.key = key
        self.expires = 0.0

    def token(self, permissions):
        return request(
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
            return request("POST", "/graphql", self.reader, body)
        return request("GET", self.root + path, self.reader)

    def dispatch(self, inputs):
        return request(
            "POST",
            self.root + "/actions/workflows/mergeval.yml/dispatches",
            self.token({"actions": "write"}),
            {"ref": self.policy.branch, "inputs": inputs},
        )["workflow_run_id"]

    def prepare_merge(self):
        require(self.policy.live, "Dry run cannot acquire merge permission")
        self.writer = self.token({"contents": "write"})

    def merge(self, number, head):
        result = request(
            "PUT",
            self.root + f"/pulls/{number}/merge",
            self.writer,
            {"sha": head, "merge_method": self.policy.method},
        )
        require(result["merged"] is True, "GitHub declined merge")
        return result["sha"]
