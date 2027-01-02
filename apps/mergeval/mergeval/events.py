import hashlib
import hmac
import json
import socket
import threading
from collections import deque
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler, HTTPServer

from .policy import require


class Receiver(BaseHTTPRequestHandler):
    server: "Hooks"
    timeout = 5

    def handle(self):
        def expire():
            with suppress(OSError):
                self.connection.shutdown(socket.SHUT_RDWR)

        deadline = threading.Timer(self.timeout, expire)
        deadline.start()
        try:
            super().handle()
        finally:
            deadline.cancel()

    def log_message(self, format, *args):
        pass

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if (
                self.path != "/github"
                or not 0 < length <= 1048576
                or "Transfer-Encoding" in self.headers
                or len(self.headers.get_all("Content-Length", [])) != 1
            ):
                self.send_error(400)
                return
            body = self.rfile.read(length)
            signature = (
                "sha256=" + hmac.digest(self.server.secret, body, hashlib.sha256).hex()
            )
            if len(body) != length or not hmac.compare_digest(
                signature, self.headers.get("X-Hub-Signature-256", "")
            ):
                self.send_error(403)
                return
            if (
                signature not in self.server.seen
                and self.headers.get("X-GitHub-Event") == "workflow_run"
            ):
                self.server.notify(json.loads(body))
                self.server.seen.append(signature)
            self.send_response(204)
            self.end_headers()
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            self.send_error(400)


class Hooks(HTTPServer):
    def __init__(self, port, secret, notify):
        require(len(secret) >= 32, "Webhook credential too short")
        self.secret = secret
        self.notify = notify
        self.seen: deque[str] = deque(maxlen=4096)
        super().__init__(("127.0.0.1", port), Receiver)


@contextmanager
def listener(port, key, notify):
    if not port:
        yield
        return
    with Hooks(port, (key.parent / "webhook").read_bytes().strip(), notify) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join()


def completion(event, lanes, queue, wake):
    if event.get("action") != "completed":
        return
    run = event["workflow_run"]
    repo = event["repository"]
    lane = repo["full_name"] + "@" + run["head_branch"]
    p = lanes.get(lane)
    if (
        p
        and p.repository_id == repo["id"]
        and p.installation == event["installation"]["id"]
    ):
        with queue.lock:
            if queue.db.execute(
                """SELECT 1 FROM permits p JOIN queue q ON p.job=q.id
                WHERE p.busy AND p.run=? AND q.lane=?""",
                (run["id"], lane),
            ).fetchone():
                wake[lane].set()
