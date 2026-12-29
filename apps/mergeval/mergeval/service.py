import argparse
import fcntl
import json
import os
import pwd
import socket
import socketserver
import struct
import threading
from pathlib import Path

from .budget import Budget
from .github import GitHub
from .policy import Policy, Retry, Stop, require, sha
from .queue import Queue

SOCKET = "/run/mergeval/control"
STATE = "/var/lib/mergeval"


def policies(config):
    lanes = {}
    for parameters in config["lanes"]:
        policy = Policy(**parameters)
        require(policy.lane not in lanes, "Duplicate lane")
        lanes[policy.lane] = policy
    require(lanes and config["app"], "Missing lanes or App ID")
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

    def __init__(self, address, queue, factory):
        self.queue = queue
        self.factory = factory
        Path(address).unlink(missing_ok=True)
        super().__init__(address, Handler)
        os.chmod(address, 0o660)


def worker(queue, api, stop):
    while not stop.is_set():
        queue.tick(api)
        stop.wait(15)


def serve(config, key, address=SOCKET, state=STATE):
    lanes = policies(config)

    budgets = {p.installation: Budget() for p in lanes.values()}

    def factory(lane):
        p = lanes[lane]
        return GitHub(p, config["app"], key, budgets[p.installation])

    with (Path(state) / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        queue = Queue(
            Path(state) / "queue.sqlite",
            config.get("slots", 4),
            config.get("reserved", 1),
            config.get("previews"),
        )
        stop = threading.Event()
        threads = [
            threading.Thread(target=worker, args=(queue, factory(lane), stop))
            for lane in lanes
        ]
        with Server(address, queue, factory) as server:
            for thread in threads:
                thread.start()
            try:
                server.serve_forever()
            finally:
                stop.set()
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
    args = vars(parser.parse_args(argv))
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
