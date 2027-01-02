import json
import os
import re
from pathlib import Path

from bench import Bench, until
from world import WORK, reply

EXPECTED = Path(__file__).parent / "failures.json"
ROUTES = {
    "token": "POST /app/",
    "pull": "GET .*/pulls/1$",
    "review": "POST /graphql",
    "checks": "GET .*/check-runs",
    "dispatch token": None,
    "dispatch": "POST .*/dispatches",
    "run": "GET .*/actions/runs/101$",
    "jobs": "GET .*/jobs",
    "merge token": None,
    "merge": "PUT ",
    "merged commit": "POST /graphql",
}
WRITES = {"dispatch token": "actions", "merge token": "contents"}
FAULTS = {
    "500": reply(500),
    "403": reply(403),
    "404": reply(404),
    "401": reply(401),
    "429": reply(429, retry_after="120"),
    "secondary limit": reply(
        403, dict(message="You have exceeded a secondary rate limit")
    ),
    "exhausted": reply(403, x_ratelimit_remaining="0", x_ratelimit_reset="4102444800"),
    "redirect": reply(302, location="https://api.github.com/elsewhere"),
    "dropped": (None, {}, None),
    "cut": reply(200, b'{"id": 1', Content_Length="4000"),
    "garbage": reply(200, b"<html>"),
    "empty": reply(200, {}),
    "paged": reply(200, [], Link='<https://api.github.com/x?page=2>; rel="next"'),
}


def worded(outcomes):
    """Python only says that a field is missing, Blood says which one."""
    return re.sub(r"Integration error: KeyError|Missing field \w+", "-", outcomes)


class Failures(Bench):
    maxDiff = None

    def killer(self, after):
        def act(*call):
            if after:
                self.world.serve(*call)
            self.kill()
            return None, {}, None

        return act

    def interrupted(self, act, skip):
        seen = []
        self.world.rule(
            "",
            lambda *call: (
                seen.append(1) or (act(*call) if len(seen) == skip + 1 else None)
            ),
            999,
        )
        self.start()
        until(lambda: self.service.poll() is not None or self.beaten())
        died = self.service.poll() is not None
        self.stop()
        return died

    def test_a_crash_at_any_request_never_repeats_a_write(self):
        saved = self.queued()
        self.round()
        first = list(self.world.calls)
        self.world.finish(101)
        self.round()
        second = self.world.calls[len(first) :]
        self.assertEqual(self.jobs("state")[1], ("merged",))
        for stage, calls in (("queued", first), ("testing", second)):
            self.rewind(saved)
            if stage == "testing":
                self.round()
                self.world.finish(101)
            ready = self.world.save()
            state = self.sql("SELECT * FROM queue WHERE id=2")[0]
            self.assertEqual(state["state"], stage)
            sent = len(self.world.dispatches)
            self.keep()
            for at, call in enumerate(calls):
                for after in (False, True):
                    with self.subTest(stage, call=" ".join(call), at=at, after=after):
                        self.rewind(ready)
                        self.assertTrue(self.interrupted(self.killer(after), at))
                        found = self.settle()
                        found["dispatches"] += sent
                        expected = dict(
                            state="merged", active=0, reason="", dispatches=1, merges=1
                        )
                        if call[1].endswith("/dispatches"):
                            reason = "Interrupted dispatch, inspect Actions before re-enqueue"
                            expected |= dict(
                                state="failed",
                                reason=reason,
                                dispatches=int(after),
                                merges=0,
                            )
                        if call[0] == "PUT" and not after:
                            reason = "Lane held for reconciliation: Uncertain merge outcome, check PR and audit log"
                            expected |= dict(
                                state="merging", active=1, reason=reason, merges=0
                            )
                        self.assertEqual(found, expected)

    def test_a_failed_request_has_the_recorded_outcome(self):
        saved = self.queued()
        self.round()
        self.world.finish(101)
        testing = self.world.save()
        kept = self.sql("SELECT * FROM queue WHERE id=2")[0]
        self.assertEqual(kept["state"], "testing")
        found = {}
        late = ("run", "jobs", "merge token", "merge", "merged commit")
        for stage in ("queued", "testing"):
            if stage == "testing":
                self.rewind(saved)
                self.round()
                self.world.finish(101)
                self.keep()
            for route, pattern in ROUTES.items():
                if (route in late) != (stage == "testing"):
                    continue
                for name, fault in FAULTS.items():
                    self.rewind(saved if stage == "queued" else testing)
                    found[f"{route}: {name}"] = self.failed(route, pattern, fault)
        if os.environ.get("RECORD"):
            (WORK / "failures.json").write_text(
                "{\n"
                + ",\n".join(
                    f"{json.dumps(k)}: {json.dumps(v)}" for k, v in found.items()
                )
                + "\n}\n"
            )
            return
        self.assertEqual(
            worded(json.dumps(found)),
            worded(json.dumps(json.loads(EXPECTED.read_text()))),
        )

    def failed(self, route, pattern, fault):
        def act(method, path, token, body):
            if route in WRITES and body["permissions"] != {WRITES[route]: "write"}:
                self.world.rules[0][2] += 1
                return None
            if route == "merged commit" and "mergeCommit" not in body["query"]:
                self.world.rules[0][2] += 1
                return None
            return fault

        self.world.rule(pattern or "POST /app/", act)
        self.round()
        (row,) = self.sql("SELECT state, active, reason FROM queue WHERE id=2")
        blocked = self.sql(
            "SELECT blocked > strftime('%s', 'now') AS blocked FROM heartbeat"
        )[0]["blocked"]
        self.world.rules.clear()
        return [*row.values(), bool(blocked), *self.settle().values()]
