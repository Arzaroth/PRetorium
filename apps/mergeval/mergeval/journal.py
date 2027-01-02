import json
import logging
import time
from contextlib import contextmanager
from threading import Lock

from .engine import Retry, Stop, converse, digest, executable, failure

EFFECTS = ("insert", "change", "prepare", "dispatch", "merge")


class Journal:
    def __init__(self, directory, limit):
        self.directory = directory
        self.limit = limit
        self.lock = Lock()

    def prune(self):
        kept = 0
        for path in sorted(self.directory.glob("*.jsonl"), reverse=True):
            kept += path.stat().st_size
            if kept > self.limit:
                path.unlink()

    def create(self, op):
        with self.lock:
            self.directory.mkdir(mode=0o700, exist_ok=True)
            self.prune()
            path = self.directory / f"{time.time_ns()}-{op}.jsonl"
            path.touch(mode=0o600, exist_ok=False)
            return path.open("a")

    @contextmanager
    def trace(self, request):
        stream = None

        def note(**line):
            nonlocal stream
            if stream is None:
                return
            try:
                stream.write(json.dumps(line) + "\n")
                stream.flush()
            except OSError as error:
                lost(error)
                stream = None

        try:
            stream = self.create(request["op"])
        except OSError as error:
            lost(error)
        opened = stream
        try:
            note(trace=1, service="mergeval", request=request)
            yield note
        finally:
            if opened:
                try:
                    opened.close()
                except OSError as error:
                    lost(error)


def lost(error):
    logging.error("Journal unavailable %s", type(error).__name__)


class Diverged(Exception):
    pass


class Unrecorded(Exception):
    pass


def load(path):
    first, *lines = [json.loads(line) for line in path.read_text().splitlines()]
    if first.get("trace") != 1 or first.get("service") != "mergeval":
        raise ValueError("Not a Mergeval trace")
    calls = []
    end = None
    for line in lines:
        if "ask" in line:
            calls.append([line["ask"], None])
        elif "reply" in line:
            calls[-1][1] = line["reply"]
        else:
            end = line["end"]
    return first["request"], calls, end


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
                raise (Diverged if end else Unrecorded)(f"New effect {ask}")
            expected, reply = effects.pop(0)
            if ask != expected:
                raise Diverged(f"Effect {ask} instead of {expected}")
        else:
            replies = answers.get(json.dumps(ask))
            if not replies:
                raise Unrecorded(f"No recorded reply to {ask}")
            reply = replies.pop(0)
        if reply is None:
            raise Unrecorded(f"Recording stops at {ask}")
        return reply

    try:
        try:
            actual = {"ok": converse(engine, request, answer)}
        except (Stop, Retry) as error:
            actual = {"error": str(error), "kind": failure(error)}
        if effects:
            raise Diverged(f"Missing effect {effects[0][0]}")
        if end is None:
            raise Unrecorded("Recording has no outcome")
        if actual != end:
            raise Diverged(f"Outcome {actual} instead of {end}")
    except Diverged as error:
        return "different", str(error)
    except Unrecorded as error:
        return "incomplete", str(error)
    return "same", ""


def replay(paths, engine=None):
    results = []
    for path in paths:
        result, detail = compare(path, engine or executable()[0])
        results.append(dict(trace=path.name, result=result, detail=detail))
    print(json.dumps(results, indent=2))
    if any(row["result"] != "same" for row in results):
        raise SystemExit(1)
