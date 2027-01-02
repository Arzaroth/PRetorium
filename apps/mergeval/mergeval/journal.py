import json
import logging
import subprocess
import time
from contextlib import contextmanager
from threading import Lock

from .engine import Lost, Retry, Stop, converse, digest, executable, failure

JAIL = ("/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/", "/")
EFFECTS = ("insert", "change", "prepare", "dispatch", "merge")


class Journal:
    def __init__(self, directory, limit):
        self.directory = directory
        self.limit = limit
        self.lock = Lock()
        self.active = set()

    def reserve(self, size):
        files = sorted(self.directory.glob("*.jsonl"))
        used = sum(path.stat().st_size for path in files)
        for path in files:
            if used + size <= self.limit:
                return
            if path not in self.active:
                used -= path.stat().st_size
                path.unlink()
        if used + size > self.limit:
            raise OSError("Journal is full")

    def append(self, path, line):
        data = (json.dumps(line) + "\n").encode()
        with self.lock:
            self.reserve(len(data))
            with path.open("ab") as stream:
                stream.write(data)

    def create(self, op):
        with self.lock:
            self.directory.mkdir(mode=0o700, exist_ok=True)
            path = self.directory / f"{time.time_ns()}-{op}.jsonl"
            path.touch(mode=0o600, exist_ok=False)
            self.active.add(path)
            return path

    @contextmanager
    def trace(self, request):
        path = None

        def note(**line):
            nonlocal path
            if path is None:
                return
            try:
                self.append(path, line)
            except OSError as error:
                lost(error)
                path = None

        try:
            path = self.create(request["op"])
        except OSError as error:
            lost(error)
        opened = path
        try:
            note(trace=1, service="mergeval", request=request)
            yield note
        finally:
            self.active.discard(opened)


def lost(error):
    logging.error("Journal unavailable %s", type(error).__name__)


class Diverged(Exception):
    pass


class Unrecorded(Exception):
    pass


def answered(value):
    if not isinstance(value, dict):
        return False
    if list(value) == ["ok"]:
        return True
    return sorted(value) == ["error", "kind"] and all(
        isinstance(text, str) for text in value.values()
    )


def asked(value):
    return (
        isinstance(value, list)
        and len(value) == 2
        and isinstance(value[0], str)
        and isinstance(value[1], list)
    )


def load(path):
    try:
        lines = [json.loads(line) for line in path.read_text().splitlines()]
    except ValueError:
        raise Unrecorded("Recording is damaged") from None
    if not lines or not all(isinstance(line, dict) for line in lines):
        raise Unrecorded("Recording is empty or damaged")
    first, *lines = lines
    if (
        first.get("trace") != 1
        or first.get("service") != "mergeval"
        or not isinstance(first.get("request"), dict)
    ):
        raise Unrecorded("Not a Mergeval recording")
    if not lines or not answered(lines[-1].get("end")):
        raise Unrecorded("Recording has no outcome")
    *lines, end = lines
    asks = [line.get("ask") for line in lines[::2]]
    replies = [line.get("reply") for line in lines[1::2]]
    if (
        len(asks) != len(replies)
        or not all(map(asked, asks))
        or not all(map(answered, replies))
    ):
        raise Unrecorded("Recording has a gap")
    return first["request"], list(zip(asks, replies, strict=True)), end["end"]


def same(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def compare(path, engine):
    request, calls, end = load(path)
    effects = [call for call in calls if call[0][0] in EFFECTS]
    answers: dict[str, list] = {}
    for ask, reply in calls:
        if ask[0] not in EFFECTS:
            answers.setdefault(json.dumps(ask), []).append(reply)

    def answer(action, args):
        ask = [action, args]
        if action == "digest":
            return {"ok": digest(*args)}
        if action in EFFECTS:
            if not effects:
                raise Diverged(f"New effect {ask}")
            expected, reply = effects.pop(0)
            if not same(ask, expected):
                raise Diverged(f"Effect {ask} instead of {expected}")
            return reply
        replies = answers.get(json.dumps(ask))
        if not replies:
            raise Unrecorded(f"No recorded reply to {ask}")
        return replies.pop(0)

    try:
        actual = {"ok": converse([*JAIL, engine.resolve(), "engine"], request, answer)}
    except Lost:
        raise Unrecorded("The engine did not finish") from None
    except (Stop, Retry) as error:
        actual = {"error": str(error), "kind": failure(error)}
    if effects:
        raise Diverged(f"Missing effect {effects[0][0]}")
    if not same(actual, end):
        raise Diverged(f"Outcome {actual} instead of {end}")


def judge(path, engine):
    try:
        compare(path, engine)
    except Diverged as error:
        return "different", str(error)
    except Unrecorded as error:
        return "incomplete", str(error)
    return "same", ""


def replay(paths, engine=None):
    subprocess.run([*JAIL, "true"], check=True)
    results = []
    for path in paths:
        result, detail = judge(path, engine or executable()[0])
        results.append(dict(trace=path.name, result=result, detail=detail))
    print(json.dumps(results, indent=2))
    if any(row["result"] != "same" for row in results):
        raise SystemExit(1)
