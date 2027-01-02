import time

from bench import Bench
from world import reply

SPENT = dict(errors=[dict(type="RATE_LIMITED", message="limit")])


class Limits(Bench):
    def outcome(self):
        return self.sql("SELECT state, reason FROM queue WHERE id=2")[0]

    def test_an_answer_that_asks_for_patience_is_asked_again(self):
        saved = self.queued()
        for pattern, fault, reason in (
            ("GET .*/pulls/1$", reply(408), "returned HTTP 408"),
            ("GET .*/pulls/1$", reply(200, b"<html>"), "malformed response"),
            ("POST /graphql", reply(200, SPENT), "GitHub GraphQL rate limit"),
        ):
            with self.subTest(reason):
                self.rewind(saved)
                self.world.rule(pattern, fault)
                self.round()
                self.assertEqual(self.outcome()["state"], "queued")
                self.assertIn(reason, self.outcome()["reason"])
                self.assertEqual(self.world.dispatches, [])

    def test_the_last_requests_of_the_hour_are_for_operators(self):
        reset = str(int(time.time()) + 3000)
        left = iter(range(251, 0, -1))

        def act(*call):
            code, headers, data = self.world.serve(*call)
            if call[1].startswith("/app/"):
                return code, headers, data
            budget = dict(
                x_ratelimit_remaining=str(next(left)),
                x_ratelimit_limit="5000",
                x_ratelimit_reset=reset,
            )
            return code, headers | reply(0, **budget)[1], data

        self.queued()
        self.world.rule("", act, 999)
        self.round()
        self.assertEqual(self.outcome()["state"], "queued")
        self.assertIn("GitHub budget exhausted", self.outcome()["reason"])

    def test_a_refused_merge_ends_the_job(self):
        self.queued()
        self.round()
        self.world.finish(101)
        self.world.rule("PUT ", reply(405))
        self.round()
        self.assertEqual(self.outcome()["state"], "failed")
        self.assertIn("returned HTTP 405", self.outcome()["reason"])
