import hashlib
import hmac
import json
import os
import socket
import struct
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path

from bench import PORT, RUN, STATE, Bench, Refusal, until
from world import WORK


class Access(Bench):
    def test_only_named_operators_get_an_answer(self):
        self.config["lanes"][0]["operators"] = ["someone-else"]
        self.start()
        for command in (
            ["queue"],
            ["result", 1],
            ["cancel", 1],
            ["inspect", 1, self.head],
        ):
            self.refuses("Unauthorized operator", *command)
        self.assertEqual(self.world.calls, [])

    def test_a_request_cannot_choose_its_actor_or_lane(self):
        self.start()
        forged = json.dumps(
            dict(lane="Arzaroth/Example@master", cmd="queue", actor="root")
        ).encode()
        huge = b'{"lane": "' + b"x" * 5000 + b'"}'
        unknown = json.dumps(dict(lane="Arzaroth/Other@master", cmd="queue")).encode()
        odd = json.dumps(
            dict(lane="Arzaroth/Example@master", cmd="queue", surprise=1)
        ).encode()
        long = json.dumps(dict(lane="Arzaroth/Example@master", cmd="queue")).encode()
        long += b" " * 5000
        for line in (
            forged,
            huge,
            long,
            unknown,
            odd,
            b"[]",
            b"",
            b"{}",
            b"\xff",
            b"null",
        ):
            with self.subTest(line[:60]):
                answer = self.raw(line)
                self.assertEqual(list(answer), ["error"])
                self.assertTrue(
                    answer["error"].startswith(
                        "Invalid request or integration failure"
                    ),
                    answer,
                )
        self.assertEqual(self.call("queue"), [])
        self.assertEqual((RUN / "control").stat().st_mode & 0o777, 0o660)

    def test_half_a_request_is_not_a_request(self):
        self.start()
        line = json.dumps(dict(lane="Arzaroth/Example@master", cmd="queue")).encode()
        self.assertEqual(self.raw(line), {"ok": []})
        self.assertEqual(list(self.raw(line, end=b"")), ["error"])

    def raw(self, line, end=b"\n"):
        with closing(socket.socket(socket.AF_UNIX)) as client:
            client.settimeout(10)
            client.connect(str(RUN / "control"))
            client.sendall(line + end)
            client.shutdown(socket.SHUT_WR)
            return json.loads(client.makefile("rb").readline())

    def test_slow_clients_do_not_block_others(self):
        self.start()
        idle = [socket.socket(socket.AF_UNIX) for _ in range(20)]
        for client in idle:
            client.connect(str(RUN / "control"))
            client.sendall(b'{"lane"')
        began = time.monotonic()
        self.assertEqual(self.call("queue"), [])
        self.assertLess(time.monotonic() - began, 5)
        for client in idle:
            client.close()
        self.assertEqual(self.call("queue"), [])

    def test_clients_that_never_read_do_not_block_others(self):
        self.start()
        self.stop()
        self.past(1, "x" * 2_000_000)
        self.start()
        line = json.dumps(dict(lane="Arzaroth/Example@master", cmd="queue")).encode()
        deaf = [socket.socket(socket.AF_UNIX) for _ in range(70)]
        for client in deaf:
            client.connect(str(RUN / "control"))
            client.sendall(line + b"\n")
        time.sleep(0.5)
        self.refuses("Unknown job", "result", 7)
        for client in deaf:
            client.close()

    def test_an_answer_that_cannot_be_printed_is_reported(self):
        self.start()
        with open("/dev/full", "w") as full:
            done = subprocess.run(
                [*self.command, "queue", "Arzaroth/Example@master"],
                stdout=full,
                stderr=subprocess.PIPE,
                text=True,
            )
        self.assertEqual(done.returncode, 1)
        self.assertIn("its result cannot be printed", done.stderr)

    def test_consent_covers_exactly_what_was_inspected(self):
        self.start()
        proof = self.call("inspect", 1, self.head)
        self.assertEqual(
            (proof["live"], proof["ocr"], proof["coderabbit"]), (False, "local", False)
        )
        args = ["--review", proof["review"], "--attempts", 1, "--attest"]
        self.refuses("Expected a positive PR number", "inspect", 0, self.head)
        self.refuses("Expected full commit SHA", "inspect", 1, "short")
        self.refuses(
            "Repository, branch or reviewed head changed", "inspect", 1, "a" * 40
        )
        attest = "Attest one or two OCR attempts and supply a review evidence reference"
        self.refuses(attest, "enqueue", 1, self.head, *args, "short")
        self.refuses(attest, "enqueue", 1, self.head, *args, "x" * 501)
        again = "Inspect again and review changed feedback or policy"
        self.refuses(
            again,
            "enqueue",
            1,
            self.head,
            "--review",
            "0" * 64,
            *args[2:],
            "review-log",
        )
        self.repository.pulls[1]["comments"].append(
            dict(user=dict(login="someone"), body="Wait \u2028 \U0001f600 \x7f é")
        )
        self.refuses(again, "enqueue", 1, self.head, *args, "review-log")
        self.assertEqual(self.sql("SELECT * FROM queue"), [])
        self.repository.pulls[1]["mergeable"] = None
        self.refuses("Waiting for GitHub mergeability", "inspect", 1, self.head)

    def test_evidence_is_used_once_and_attempts_never_decrease(self):
        self.start()
        self.enqueue(attempts=2)
        until(lambda: self.call("result", 1)["state"] == "testing")
        repeated = "Already queued or repeated evidence, check results before a fresh attestation"
        for record, attempts, reason in (
            ("other-log", 2, repeated),
            ("other-log", 1, "OCR count cannot decrease"),
        ):
            with self.assertRaises(Refusal) as refused:
                self.enqueue(record=record, attempts=attempts)
            self.assertEqual(str(refused.exception), reason)
        row = self.call("cancel", 1)
        self.assertEqual(
            (row["state"], row["reason"], row["active"]),
            ("cancelled", "Cancelled by root", 0),
        )
        self.refuses("Too late to cancel", "cancel", 1)
        self.refuses("Unknown job", "result", 7)
        with self.assertRaises(Refusal) as refused:
            self.enqueue(attempts=2)
        self.assertEqual(str(refused.exception), repeated)
        self.assertEqual(self.enqueue(record="third-log", attempts=2)["job"], 2)

    def past(self, jobs, reason=""):
        fields = "lane,policy,live,number,head,actor,feedback,evidence,attempts,created,state,active,reason"
        for number in range(jobs):
            values = [
                "Arzaroth/Example@master",
                "p",
                0,
                1,
                self.head,
                "root",
                "f",
                f"log-{number}",
                1,
                1,
                "failed",
                0,
                reason,
            ]
            self.sql(
                f"INSERT INTO queue({fields}) VALUES({','.join('?' * 13)})", *values
            )

    def test_history_shows_the_last_fifty_jobs(self):
        self.start()
        self.stop()
        self.past(60)
        self.start()
        self.assertEqual([row["id"] for row in self.call("queue")], list(range(11, 61)))


class Isolation(Bench):
    def test_no_process_reveals_a_credential(self):
        self.config["journal_mib"] = 1
        seen = {}
        done = threading.Event()

        def look():
            while not done.is_set():
                for entry in Path("/proc").iterdir():
                    try:
                        if entry.name.isdigit() and int(entry.name) != os.getpid():
                            line = (entry / "cmdline").read_bytes()
                            seen.setdefault(line, set()).add(
                                (entry / "environ").read_bytes()
                            )
                    except OSError:
                        continue

        self.approve()
        watcher = threading.Thread(target=look)
        watcher.start()
        self.start()
        self.enqueue()
        run = until(lambda: self.world.dispatches)[0]["run"]
        until(lambda: self.call("result", 2)["state"] == "testing")
        self.world.finish(run)
        self.assertEqual(self.hook(self.world.event(run)), 204)
        until(lambda: self.call("result", 2)["state"] == "merged")
        done.set()
        watcher.join()
        self.stop()
        secrets = [token.encode() for token in self.world.tokens]
        secrets += [b"eyJhbGciOi", b"s" * 40, b"PRIVATE KEY"]
        self.assertGreater(len(secrets), 8)
        for line, environments in seen.items():
            for secret in secrets:
                self.assertNotIn(secret, line)
                self.assertFalse([e for e in environments if secret in e])
        engines = [
            e
            for line, found in seen.items()
            if line.rstrip(b"\0").endswith(b"engine")
            for e in found
        ]
        self.assertTrue(engines)
        self.assertEqual(set(engines), {b""})
        for path in (*STATE.rglob("*"), WORK / "service.log"):
            if path.is_file():
                for secret in secrets:
                    self.assertNotIn(secret, path.read_bytes(), path)
        for path in (STATE / "journal", *(STATE / "journal").iterdir()):
            self.assertEqual(path.stat().st_mode & 0o077, 0, path)


class Hooks(Bench):
    def dispatched(self):
        self.start()
        self.enqueue()
        run = until(lambda: self.world.dispatches)[0]["run"]
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.world.finish(run)
        return run

    def test_only_a_signed_event_of_this_lane_wakes_the_worker(self):
        run = self.dispatched()
        event = self.world.event(run)
        ignored = (
            self.world.event(run, action="requested"),
            self.world.event(run, repository=dict(id=2, full_name="Arzaroth/Example")),
            self.world.event(run, repository=dict(id=1, full_name="Arzaroth/Other")),
            self.world.event(run, installation=dict(id=3)),
            self.world.event(run, workflow_run=dict(id=run + 1, head_branch="master")),
        )
        self.assertEqual(self.hook(event, sign="sha256=" + "0" * 64), 403)
        self.assertIn(self.hook(event, sign="é"), (400, 403))
        self.assertEqual(self.hook(event, X_GitHub_Event="push"), 204)
        for other in ignored:
            self.assertEqual(self.hook(other), 204)
        for bad in (
            b"[]",
            b"{",
            b"null",
            self.world.event(run, workflow_run=None),
            self.world.event(run, repository=7),
        ):
            self.assertEqual(self.hook(bad), 400)
        time.sleep(0.5)
        self.assertEqual(self.call("result", 1)["state"], "testing")
        self.assertEqual(self.hook(event), 204)
        until(lambda: self.call("result", 1)["state"] == "verified")

    def test_a_repeated_event_wakes_nobody(self):
        run = self.dispatched()
        self.world.runs[run].update(status="queued", conclusion=None)
        asked = len(self.world.calls)
        self.assertEqual(self.hook(self.world.event(run)), 204)
        until(lambda: len(self.world.calls) > asked)
        time.sleep(0.3)
        asked = len(self.world.calls)
        self.assertEqual(self.hook(self.world.event(run)), 204)
        time.sleep(0.5)
        self.assertEqual(len(self.world.calls), asked)

    def test_malformed_requests_are_refused_quickly(self):
        self.start()
        head = b"POST /github HTTP/1.1\r\nHost: x\r\n"
        cases = {
            b"POST /other HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\n\r\n{}": b"400",
            head + b"\r\n": b"400",
            head + b"Content-Length: 0\r\n\r\n": b"400",
            head + b"Content-Length: 1048577\r\n\r\n": b"400",
            head + b"Content-Length: -1\r\n\r\n": b"400",
            head + b"Content-Length: x\r\n\r\n": b"400",
            head + b"Content-Length: 2\r\nContent-Length: 2\r\n\r\n{}": b"400",
            head + b"Content-Length: 2\r\nTransfer-Encoding: chunked\r\n\r\n{}": b"400",
            head + b"Content-Length: 2\r\n\r\n{}": b"403",
            b"GET /github HTTP/1.1\r\nHost: x\r\n\r\n": b"501",
        }
        for request, status in cases.items():
            with self.subTest(request):
                self.assertEqual(self.raw(request).split(b" ")[1], status)
        with closing(socket.create_connection(("127.0.0.1", PORT), timeout=10)) as slow:
            slow.sendall(head)
            time.sleep(0.2)
            slow.sendall(b"Content-Length: 2\r\n\r\n{}")
            self.assertEqual(slow.makefile("rb").readline().split(b" ")[1], b"403")
        gone = socket.create_connection(("127.0.0.1", PORT), timeout=10)
        gone.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        gone.sendall(head)
        time.sleep(0.2)
        gone.close()
        began = time.monotonic()
        self.raw(head + b"Content-Length: 20\r\n\r\n{}")
        self.assertLess(time.monotonic() - began, 7)
        self.assertEqual(self.call("queue"), [])

    def raw(self, request):
        with closing(
            socket.create_connection(("127.0.0.1", PORT), timeout=10)
        ) as client:
            client.sendall(request)
            try:
                return client.makefile("rb").readline()
            except ConnectionResetError:
                return b""

    def test_a_secret_can_be_any_bytes(self):
        secret = b"\xff\xa0" * 20
        (WORK / "webhook").write_bytes(b" " + secret + b"\r\n")
        self.start()
        sign = "sha256=" + hmac.new(secret, b"{}", hashlib.sha256).hexdigest()
        self.assertEqual(self.hook(b"{}", sign=sign), 204)
        self.assertEqual(self.hook(b"{}"), 403)

    def test_the_listener_needs_a_long_secret(self):
        (WORK / "webhook").write_bytes(b"short")
        with self.assertRaises(AssertionError):
            self.start()
        self.assertIn("Webhook credential too short", self.journal())
