import json
import os
import shutil

from bench import STATE, Bench
from world import WORK, oid


class Journal(Bench):
    def record(self):
        self.config["journal_mib"] = 1
        self.queued()
        self.round()
        self.world.finish(101)
        self.round()
        self.assertEqual(self.jobs("state")[1], ("merged",))
        return sorted((STATE / "journal").iterdir())

    def replay(self, *paths, options=()):
        done = self.program("replay", *options, *paths)
        return done.returncode, json.loads(done.stdout)

    def altered(self, path, change):
        lines = [json.loads(line) for line in path.read_text().splitlines()]
        target = WORK / "altered.jsonl"
        target.write_text("".join(json.dumps(line) + "\n" for line in change(lines)))
        return target

    def judged(self, path, result, detail):
        code, (row,) = self.replay(path)
        self.assertEqual(
            (code, row["trace"], row["result"]),
            (int(result != "same"), path.name, result),
        )
        self.assertIn(detail, row["detail"])

    def test_every_recorded_decision_can_be_repeated(self):
        paths = self.record()
        kinds = {path.name.split("-", 1)[1] for path in paths}
        self.assertLessEqual({"command.jsonl", "tick.jsonl"}, kinds)
        code, rows = self.replay(*paths)
        self.assertEqual(
            (code, {row["result"] for row in rows}, len(rows)),
            (0, {"same"}, len(paths)),
        )
        merge = next(
            path
            for path in paths
            if '"ask":["merge"' in path.read_text().replace(" ", "")
        )
        text = merge.read_text()

        def at(lines, name):
            return next(
                i for i, line in enumerate(lines) if line.get("ask", [""])[0] == name
            )

        def swap(old, new):
            return lambda lines: json.loads(json.dumps(lines).replace(old, new))

        extra = [{"ask": ["merge", [9, oid("x")]]}, {"reply": {"ok": oid("x")}}]
        self.judged(merge, "same", "")
        self.judged(
            self.altered(merge, swap('"clean"', '"dirty"')), "different", "dirty"
        )
        self.judged(
            self.altered(merge, lambda x: x[:-1] + extra + x[-1:]),
            "different",
            "Missing effect",
        )
        self.judged(
            self.altered(merge, lambda x: x[: at(x, "merge")] + x[-1:]),
            "different",
            "New effect",
        )
        self.judged(
            self.altered(merge, lambda x: [*x[:-1], {"end": {"ok": 1}}]),
            "different",
            "Outcome",
        )
        self.judged(self.altered(merge, lambda x: x[:-1]), "incomplete", "no outcome")
        self.judged(self.altered(merge, lambda x: x[:2] + x[3:]), "incomplete", "gap")
        self.judged(
            self.altered(merge, lambda x: x[:1] + x[3:]),
            "incomplete",
            "No recorded reply",
        )
        self.judged(
            self.altered(merge, lambda x: [x[0] | {"trace": 2}, *x[1:]]),
            "incomplete",
            "Not a Mergeval recording",
        )
        self.judged(self.altered(merge, lambda x: []), "incomplete", "empty")
        cut = WORK / "cut.jsonl"
        cut.write_text(text[: len(text) // 2])
        self.judged(cut, "incomplete", "damaged")
        self.judged(
            self.altered(merge, swap('["merge", [1,', '["merge", [1.0,')),
            "different",
            "Effect",
        )

    def test_a_recorded_refusal_can_be_repeated(self):
        self.config["journal_mib"] = 1
        self.start()
        reason = "Repository, branch or reviewed head changed"
        self.refuses(reason, "inspect", 1, "a" * 40)
        self.stop()
        paths = list((STATE / "journal").glob("*-command.jsonl"))
        code, rows = self.replay(*paths)
        self.assertEqual((code, [row["result"] for row in rows]), (0, ["same"]))

    def test_another_engine_can_judge_a_recording(self):
        path = self.record()[-1]
        stuck = WORK / "engine"
        shutil.copy("/usr/bin/true", stuck)
        code, (row,) = self.replay(path, options=["--engine", stuck])
        self.assertEqual(
            (code, row["result"], row["detail"]),
            (1, "incomplete", "The engine did not finish"),
        )
        end = json.loads(path.read_text().splitlines()[-1])["end"]["ok"]
        for extra, result in (([], "different"), ([1], "incomplete")):
            frame = json.dumps(["done", end, *extra])
            stuck.write_text(f"#!/bin/sh\nread -r line\necho '{frame}'\n")
            self.assertEqual(
                self.replay(path, options=["--engine", stuck])[1][0]["result"], result
            )
        near = os.path.relpath(stuck)
        code, (row,) = self.replay(path, options=["--engine", near])
        self.assertEqual(row["detail"], "The engine did not finish")

    def test_the_journal_drops_the_oldest_recording_first(self):
        self.record()
        folder = STATE / "journal"
        for path in folder.iterdir():
            path.unlink()
        for name in ("1-tick.jsonl", "2-tick.jsonl"):
            (folder / name).write_bytes(b"x" * 524_288)
        self.start()
        self.call("queue")
        self.stop()
        names = sorted(path.name for path in folder.iterdir())
        self.assertNotIn("1-tick.jsonl", names)
        self.assertIn("2-tick.jsonl", names)
        self.assertLessEqual(
            sum(path.stat().st_size for path in folder.iterdir()), 1 << 20
        )

    def test_a_broken_journal_never_stops_the_queue(self):
        self.config["journal_mib"] = 1
        self.start()
        self.stop()
        (STATE / "journal").write_text("not a directory")
        self.start()
        self.enqueue()
        self.stop()
        self.round()
        self.assertIn("Journal unavailable", self.journal())
        self.assertEqual(self.jobs("state"), [("testing",)])

    def test_a_recording_that_cannot_go_on_never_stops_the_queue(self):
        self.config["journal_mib"] = 1
        folder = STATE / "journal"

        def act(*call):
            shutil.rmtree(folder)

        for name in ("a large answer", "a lost folder"):
            with self.subTest(name):
                self.start()
                if name == "a large answer":
                    self.repository.pulls[1]["comments"] = [dict(body="x" * (1 << 20))]
                else:
                    self.repository.pulls[1]["comments"] = []
                    self.world.rule("POST /graphql", act)
                self.call("inspect", 1, self.head)
                self.assertIn("Journal unavailable", self.journal())
                self.stop()
