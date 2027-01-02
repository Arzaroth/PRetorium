import argparse
import fcntl
import json
import logging
import os
import pwd
import socket
import socketserver
import struct
import threading
from pathlib import Path

from .budget import Budget
from .events import completion, listener
from .github import GitHub
from .journal import Journal, replay
from .policy import Policy, Retry, Stop, require, sha
from .queue import Queue
from .recovery import beat, copy_drained, health

SOCKET = "/run/mergeval/control"
STATE = "/var/lib/mergeval"


def policies(config):
    lanes = {}
    for parameters in config["lanes"]:
        require("allowed_owners" not in parameters, "Owners must be set globally")
        policy = Policy(allowed_owners=config.get("allowed_owners"), **parameters)
        require(policy.lane not in lanes, "Duplicate lane")
        lanes[policy.lane] = policy
    require(lanes and config["app"], "Missing lanes or App ID")
    slots = config.get("slots", 4)
    reserved = config.get("reserved", 1)
    port = config.get("webhook_port", 0)
    require(
        type(slots) is int and type(reserved) is int and 1 <= reserved <= slots <= 64,
        "Invalid runner limits",
    )
    require(
        type(port) is int and (port == 0 or 1024 <= port <= 65535),
        "Invalid webhook port",
    )
    size = config.get("journal_mib", 0)
    require(type(size) is int and 0 <= size <= 65536, "Invalid journal size")
    for lane, blob in config.get("previews", {}).items():
        require(lane in lanes and sha(blob) == blob, "Invalid preview pin")
    return lanes


def message(value):
    return json.dumps(value).encode() + b"\n"


class Handler(socketserver.StreamRequestHandler):
    server: "Server"

    def handle(self):
        self.request.settimeout(30)
        try:
            _, uid, _ = struct.unpack(
                "3i", self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
            )
            actor = pwd.getpwuid(uid).pw_name
            data = json.loads(self.rfile.readline(4096))
            api = self.server.factory(data.pop("lane"))
            result = {"ok": self.server.queue.command(api, actor, **data)}
            if self.server.wake and data["cmd"] in ("enqueue", "cancel"):
                self.server.wake[api.policy.lane].set()
        except (Retry, Stop) as error:
            result = {"error": str(error)}
        except Exception as error:
            result = {
                "error": "Invalid request or integration failure: "
                + type(error).__name__
            }
        self.wfile.write(message(result))


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, address, queue, factory, wake=None):
        self.wake = wake
        self.queue = queue
        self.factory = factory
        Path(address).unlink(missing_ok=True)
        super().__init__(address, Handler)
        os.chmod(address, 0o660)


def worker(queue, api, stop, wake=None):
    signal = wake or threading.Event()
    delay = 15
    lane = api.policy.lane
    while not stop.is_set():
        signal.clear()
        try:
            queue.tick(api)
            if stop.is_set():
                break
            beat(queue, lane, api.budget.blocked if getattr(api, "budget", None) else 0)
            rows = queue.rows("lane=? AND active ORDER BY id LIMIT 1", lane)
            if rows and rows[0]["state"] == "queued":
                delay = 5 if not rows[0]["reason"] else min(45, delay * 2)
            else:
                delay = min(180, delay * 2) if rows else 60
        except Exception as error:
            logging.error("Worker failure %s %s", lane, type(error).__name__)
            delay = 30
        if signal.wait(delay):
            delay = 5


def serve(config, key, address=SOCKET, state=STATE):
    lanes = policies(config)

    budgets = {p.installation: Budget() for p in lanes.values()}

    size = config.get("journal_mib", 0)
    journal = Journal(Path(state) / "journal", size << 20) if size else None

    def factory(lane):
        p = lanes[lane]
        return GitHub(p, config["app"], key, budgets[p.installation], journal)

    with (Path(state) / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        queue = Queue(
            Path(state) / "queue.sqlite",
            config.get("slots", 4),
            config.get("reserved", 1),
            config.get("previews"),
        )
        stop = threading.Event()
        with queue.db:
            queue.db.execute("DELETE FROM heartbeat")
            queue.db.executemany(
                "INSERT INTO heartbeat VALUES(?,0,0)", [(lane,) for lane in lanes]
            )
        wake = {lane: threading.Event() for lane in lanes}

        def notify(event):
            completion(event, lanes, queue, wake)

        threads = [
            threading.Thread(
                target=worker, args=(queue, factory(lane), stop, wake[lane])
            )
            for lane in lanes
        ]
        with (
            listener(config.get("webhook_port"), key, notify),
            Server(address, queue, factory, wake) as server,
        ):
            for thread in threads:
                thread.start()
            try:
                server.serve_forever()
            finally:
                stop.set()
                for signal in wake.values():
                    signal.set()
                for thread in threads:
                    thread.join()
                queue.db.close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="mergeval")
    parser.add_argument("--socket", default=SOCKET)
    actions = parser.add_subparsers(dest="cmd", required=True)
    for name in ("serve", "check", "inspect", "enqueue", "queue", "result", "cancel"):
        sub = actions.add_parser(name)
        if name in ("serve", "check"):
            sub.add_argument("config", type=Path)
            continue
        sub.add_argument("lane")
        if name in ("inspect", "enqueue"):
            sub.add_argument("number", type=int)
            sub.add_argument("head")
        if name == "enqueue":
            sub.add_argument("--review", required=True)
            sub.add_argument("--attempts", type=int, required=True)
            sub.add_argument(
                "--attest",
                dest="evidence",
                required=True,
                help="Evidence reference certifying actual reviews and resolved feedback",
            )
        if name in ("cancel", "result"):
            sub.add_argument("job", type=int)
    for name in ("backup", "restore", "health"):
        action = actions.add_parser(name)
        action.add_argument("state", type=Path)
        if name != "health":
            action.add_argument("destination", type=Path)
    action = actions.add_parser("replay")
    action.add_argument("--engine", type=Path)
    action.add_argument("traces", type=Path, nargs="+")
    args = vars(parser.parse_args(argv))
    if args["cmd"] == "replay":
        replay(args["traces"], args["engine"])
        return
    if args["cmd"] == "health":
        health(args["state"])
        return
    if "destination" in args:
        copy_drained(args["state"], args["destination"])
        return
    address = args.pop("socket")
    if "config" in args:
        config = json.loads(args["config"].read_text())
        policies(config)
        if args["cmd"] == "serve":
            serve(
                config,
                Path(os.environ["CREDENTIALS_DIRECTORY"]) / "github.pem",
                address,
            )
        return
    with socket.socket(socket.AF_UNIX) as client:
        client.connect(address)
        client.sendall(message(args))
        with client.makefile("rb") as stream:
            reply = json.loads(stream.readline())
    if "error" in reply:
        raise SystemExit(reply["error"])
    print(json.dumps(reply["ok"], indent=2))
