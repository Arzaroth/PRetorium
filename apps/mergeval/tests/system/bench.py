import hashlib
import hmac
import http.client
import itertools
import json
import os
import shlex
import shutil
import signal
import sqlite3
import subprocess
import time
import unittest
from contextlib import closing
from pathlib import Path

from world import BLOB, WORK, Forge, World, reply

COMMAND = shlex.split(os.environ["MERGEVAL"])
TURNS = itertools.cycle(
    [COMMAND, *filter(None, [shlex.split(os.environ.get("FORMER", ""))])]
)
STATE = Path("/var/lib/mergeval")
RUN = Path("/run/mergeval")
SECRET = b"s" * 40
PORT = 8471


def until(check, seconds=30):
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        if found := check():
            return found
        time.sleep(0.01)
    raise AssertionError("Nothing happened in time")


class Refusal(Exception):
    pass


class Bench(unittest.TestCase):
    command = COMMAND

    def setUp(self):
        self.world = World()
        self.repository = self.world.repository()
        self.head = self.repository.open(1)
        self.config = dict(
            app=10001,
            allowed_owners=["Arzaroth"],
            webhook_port=PORT,
            lanes=[self.lane()],
        )
        self.service = None
        for path in (STATE, RUN):
            shutil.rmtree(path, ignore_errors=True)
            path.mkdir(mode=0o700)
        (WORK / "webhook").write_bytes(SECRET + b"\n")
        self.forge = Forge(self.world)
        self.addCleanup(self.finish)

    def finish(self):
        self.stop()
        self.forge.stop()
        self.assertEqual(self.world.broken, [])

    def lane(self, **fields):
        return (
            dict(
                repo="Arzaroth/Example",
                branch="master",
                repository_id=1,
                installation=2,
                workflow_blob=BLOB,
                operators=["root"],
                checks={"test": 123},
                statuses={},
                approvals=0,
                ocr="local",
                coderabbit=False,
            )
            | fields
        )

    def program(self, *args, **options):
        return subprocess.run(
            [*self.command, *map(str, args)],
            capture_output=True,
            text=True,
            timeout=60,
            **options,
        )

    def start(self):
        self.command = next(TURNS)
        path = WORK / "config.json"
        path.write_text(json.dumps(self.config))
        self.log = (WORK / "service.log").open("wb+")
        (RUN / "control").unlink(missing_ok=True)
        self.service = subprocess.Popen(
            [*self.command, "serve", str(path)],
            env=os.environ | {"CREDENTIALS_DIRECTORY": str(WORK)},
            stdout=self.log,
            stderr=self.log,
            start_new_session=True,
        )
        until(lambda: (RUN / "control").exists() or self.service.poll() is not None)
        self.assertIsNone(self.service.poll(), self.journal())

    def journal(self):
        return (WORK / "service.log").read_text()

    def kill(self):
        try:
            os.killpg(self.service.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def stop(self):
        if self.service:
            self.kill()
            self.service.wait()
            self.service = None
            self.log.close()

    def sql(self, statement, *values):
        with closing(sqlite3.connect(STATE / "queue.sqlite", timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(statement, values)]

    def round(self):
        """Start the service, let every lane work once and kill it."""
        self.start()
        until(self.beaten)
        self.stop()
        self.assertEqual(
            self.sql("PRAGMA integrity_check"), [{"integrity_check": "ok"}]
        )

    def beaten(self):
        lanes = json.loads(self.program("health", STATE).stdout or "{}").get(
            "lanes", {}
        )
        return len(lanes) >= len(self.config["lanes"]) and all(
            x["heartbeat_age"] < 1000 for x in lanes.values()
        )

    def call(self, command, *args, lane="Arzaroth/Example@master"):
        done = self.program(command, lane, *args)
        if done.returncode:
            raise Refusal(done.stderr.strip())
        return json.loads(done.stdout)

    def refuses(self, reason, command, *args, **options):
        with self.assertRaises(Refusal) as refused:
            self.call(command, *args, **options)
        self.assertEqual(str(refused.exception), reason)

    def enqueue(self, number=1, attempts=1, record="review-log", **options):
        name = options.get("lane", "Arzaroth/Example@master").split("@")[0]
        head = self.world.repositories[name].pulls[number]["head"]
        proof = self.call("inspect", number, head, **options)
        review = [
            "--review",
            proof["review"],
            "--attempts",
            attempts,
            "--attest",
            record,
        ]
        return self.call("enqueue", number, head, *review, **options)

    def jobs(self, *fields):
        return [
            tuple(row[f] for f in fields)
            for row in self.sql("SELECT * FROM queue ORDER BY id")
        ]

    def hook(self, body, sign=None, **headers):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        signature = (
            sign or "sha256=" + hmac.new(SECRET, data, hashlib.sha256).hexdigest()
        )
        fields = {"X-Hub-Signature-256": signature, "X-GitHub-Event": "workflow_run"}
        fields |= {name.replace("_", "-"): value for name, value in headers.items()}
        with closing(
            http.client.HTTPConnection("127.0.0.1", PORT, timeout=20)
        ) as client:
            client.request("POST", "/github", data, fields)
            return client.getresponse().status

    def approve(self):
        """Prove the lane with a dry run, then make it live."""
        self.repository.open(9)
        self.start()
        self.enqueue(9, record="first-dry-run")
        run = until(lambda: self.world.dispatches)[0]["run"]
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.stop()
        self.world.finish(run)
        self.round()
        self.assertEqual(self.jobs("state"), [("verified",)])
        self.config["lanes"][0] |= dict(live=True, verified_run=run)
        self.world.calls.clear()
        self.world.dispatches.clear()
        return run

    def queued(self):
        """Leave one job of a live lane in the queue before its first dispatch."""
        self.approve()
        tokens = []
        refuse = reply(503)
        self.world.rule(
            "access_tokens",
            lambda *call: tokens.append(1) or (refuse if len(tokens) > 2 else None),
            9,
        )
        self.start()
        self.enqueue()
        until(lambda: self.call("result", 2)["reason"])
        self.stop()
        self.sql("UPDATE queue SET reason='' WHERE id=2")
        self.keep()
        saved = self.world.save()
        self.world.load(saved)
        return saved

    def keep(self):
        shutil.rmtree(WORK / "kept", ignore_errors=True)
        shutil.copytree(STATE, WORK / "kept")

    def rewind(self, saved):
        self.stop()
        shutil.rmtree(STATE)
        shutil.copytree(WORK / "kept", STATE)
        self.world.load(saved)

    def settle(self, rounds=4):
        """Work until the job ends or is held, with every test run passing."""
        for _ in range(rounds):
            for run in self.world.runs:
                self.world.finish(run)
            if not self.sql("SELECT 1 FROM queue WHERE active"):
                break
            self.round()
        (row,) = self.sql("SELECT state, active, reason FROM queue WHERE id=2")
        return dict(
            row, dispatches=len(self.world.dispatches), merges=len(self.world.merges)
        )
