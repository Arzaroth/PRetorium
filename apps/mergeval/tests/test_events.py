import hmac
import json
import socket
import threading
from contextlib import closing
from http.client import HTTPConnection
from unittest.mock import Mock

import pytest

from mergeval.events import completion, listener
from mergeval.queue import Queue
from mergeval.service import worker

from .fake import Fake
from .test_queue import enqueue


def test_authenticated_hints(tmp_path):
    api = Fake()
    q = Queue(":memory:")
    p = api.policy
    key = tmp_path / "webhook"
    secret = b"k" * 32
    key.write_bytes(secret)
    with closing(q.db):
        enqueue(q, api)
        q.tick(api)
        event = dict(
            action="completed",
            repository=dict(full_name=p.repo, id=1),
            installation=dict(id=2),
            workflow_run=dict(head_branch=p.branch, id=42),
        )
        signal = threading.Event()

        def notify(data):
            completion(data, {p.lane: p}, q, {p.lane: signal})

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with listener(port, key, notify):

            def send(payload, key=secret):
                body = json.dumps(payload).encode()
                headers = {
                    "X-Hub-Signature-256": "sha256="
                    + hmac.digest(key, body, "sha256").hex(),
                    "X-GitHub-Event": "workflow_run",
                }
                with closing(HTTPConnection("127.0.0.1", port, timeout=3)) as client:
                    client.request("POST", "/github", body, headers)
                    return client.getresponse().status

            assert send(event, b"wrong") == 403
            assert send({"action": "completed"}) == 400
            assert send(event | {"installation": {"id": 10}}) == 204
            assert send(event | {"action": "queued"}) == 204
            assert not signal.is_set()
            assert send(event) == 204 and signal.is_set()
            signal.clear()
            assert send(event) == 204 and not signal.is_set()
            assert q.rows("id=1")[0]["state"] == "testing"
            assert not api.puts


@pytest.mark.parametrize("error", [True, False])
def test_adaptive_poll(error):
    api = Fake()
    q = Queue(":memory:")
    stop = threading.Event()
    wake = Mock()
    delays = []

    def wait(seconds):
        delays.append(seconds)
        if len(delays) == 4:
            stop.set()
        return len(delays) == 2

    wake.wait.side_effect = wait
    with closing(q.db):
        enqueue(q, api)
        api.run["status"] = "queued"
        if error:
            q.tick = Mock(side_effect=RuntimeError())
        worker(q, api, stop, wake)
        assert delays == ([30] * 4 if error else [30, 60, 10, 20])
