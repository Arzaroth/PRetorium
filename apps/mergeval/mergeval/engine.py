import hashlib
import json
import subprocess
import tempfile
import threading
import zipfile
from contextlib import contextmanager, nullcontext
from functools import cache
from pathlib import Path


class Stop(Exception):
    pass


class Retry(Exception):
    pass


class Refused(Stop):
    pass


class Lost(Stop):
    pass


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


@cache
def executable():
    root = Path(__file__).parent.parent
    if root.is_dir():
        return root / ".engine", None
    private = tempfile.TemporaryDirectory()
    path = Path(private.name) / "engine"
    with zipfile.ZipFile(root) as bundle:
        path.write_bytes(bundle.read("engine"))
    path.chmod(0o500)
    return path, private


@contextmanager
def process(command):
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={}
    ) as child:
        timer = threading.Timer(600, child.kill)
        timer.start()
        try:
            yield child
        finally:
            timer.cancel()
            if child.poll() is None:
                child.kill()


def converse(command, request, answer):
    with process(command) as child:
        assert child.stdin and child.stdout
        reply = request
        while True:
            child.stdin.write(json.dumps(reply, allow_nan=False).encode() + b"\n")
            child.stdin.flush()
            frame = child.stdout.readline(67108865)
            if not frame.endswith(b"\n"):
                child.kill()
                raise Lost("Blood engine stopped or exceeded the frame limit")
            action, args = json.loads(frame)
            if action == "error":
                kind, reason = args
                raise {"retry": Retry, "refused": Refused}.get(kind, Stop)(reason)
            if action == "done":
                if child.wait():
                    raise Lost("Blood engine exited unsuccessfully")
                return args
            reply = answer(action, args)


def failure(error):
    return {Retry: "retry", Refused: "refused"}.get(type(error), "stop")


def invoke(op, api=None, handlers=None, **data):
    actions = {"digest": digest}
    if api is not None:
        data.update(policy=vars(api.policy), fingerprint=api.policy.fingerprint)
        actions["read"] = api.read
    actions.update(handlers or {})
    request = dict(data, op=op)
    journal = getattr(api, "journal", None)

    with journal.trace(request) if journal else nullcontext(discard) as note:

        def answer(action, args):
            note(ask=[action, args])
            try:
                reply = {"ok": actions[action](*args)}
            except (Stop, Retry) as exc:
                reply = {"error": str(exc), "kind": failure(exc)}
            except Exception as exc:
                reply = {
                    "error": "Integration error: " + type(exc).__name__,
                    "kind": "stop",
                }
            note(reply=reply)
            return reply

        try:
            result = converse([executable()[0], "engine"], request, answer)
        except Lost:
            raise
        except (Stop, Retry) as exc:
            note(end={"error": str(exc), "kind": failure(exc)})
            raise
        note(end={"ok": result})
        return result


def discard(**line):
    pass
