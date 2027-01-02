from bench import COVER, STATE, Bench, until
from world import READS


class Lifecycle(Bench):
    def test_a_dry_run_never_asks_for_merge_rights(self):
        self.start()
        self.assertEqual(self.enqueue(), {"job": 1, "live": False})
        sent = until(lambda: self.world.dispatches)[0]
        candidate = self.repository.candidate(1)
        self.assertEqual(
            {key: sent[key] for key in ("head", "base", "candidate", "tree")},
            dict(
                head=self.head,
                base=self.repository.base,
                candidate=candidate,
                tree=self.repository.pulls[1]["tree"],
            ),
        )
        until(lambda: self.call("result", 1)["state"] == "testing")
        self.stop()
        self.round()
        self.assertEqual(self.jobs("state", "run"), [("testing", sent["run"])])
        self.world.finish(sent["run"])
        self.round()
        self.assertEqual(
            self.jobs("state", "active", "reason"), [("verified", 0, "Dry run only")]
        )
        self.round()
        issued = [token["permissions"] for token in self.world.tokens.values()]
        writes = [p for p in issued if p != dict.fromkeys(READS, "read")]
        self.assertEqual(writes, [{"actions": "write"}])
        self.assertEqual((len(self.world.dispatches), self.world.merges), (1, []))

    def test_a_live_lane_merges_the_tested_commit(self):
        for method in ("merge", "squash"):
            with self.subTest(method):
                if method == "squash":
                    self.doCleanups()
                    self.setUp()
                self.config["lanes"][0]["method"] = method
                self.approve()
                base = self.repository.base
                self.start()
                self.assertEqual(self.enqueue(), {"job": 2, "live": True})
                run = until(lambda: self.world.dispatches)[0]["run"]
                until(lambda: self.call("result", 2)["state"] == "testing")
                self.world.finish(run)
                self.assertEqual(self.hook(self.world.event(run)), 204)
                until(lambda: self.call("result", 2)["state"] == "merged")
                (merge,) = self.world.merges
                self.assertEqual((merge["head"], merge["method"]), (self.head, method))
                self.assertEqual(self.call("result", 2)["result"], self.repository.base)
                self.assertNotEqual(self.repository.base, base)
                self.assertEqual(self.call("result", 2)["active"], 0)
                self.stop()
                names = {path.name for path in STATE.iterdir()}
                self.assertEqual(
                    names - {"queue.sqlite-shm", "queue.sqlite-wal"},
                    {"lock", "queue.sqlite", *(["journal"] if COVER else [])},
                )
