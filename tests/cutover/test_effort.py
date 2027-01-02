import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import effort

GH = """#!/usr/bin/env python3
import json, re, sys
pull = dict(title="Revert it", createdAt="2026-12-01T10:00:00Z", mergedAt="2026-12-01T12:00:00Z", commits=dict(totalCount=3), reviewThreads=dict(totalCount=4))
run = dict(id=7, run_started_at="2026-12-01T10:00:00Z", updated_at="2026-12-01T10:30:00Z", conclusion="success", run_attempt=2)
if "graphql" in sys.argv:
    print(json.dumps([dict(data=dict(search=dict(issueCount=PULLS, nodes=[pull])))]))
elif sys.argv[-1].endswith("/attempts/1"):
    print(json.dumps([run | dict(updated_at="2026-12-01T10:10:00Z")]))
elif "runs" not in sys.argv[-1]:
    print(json.dumps([dict(visibility="VISIBILITY")]))
else:
    since, until = re.search(r"created=(.+)[.][.](.+)", sys.argv[-1]).groups()
    rows = [run, run | dict(conclusion="failure")]
    print(json.dumps([dict(total_count=2 if since == until else 1001, workflow_runs=rows)]))
"""


class Effort(unittest.TestCase):
    def measure(self, pulls, listing, visibility="public"):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "gh").write_text(GH.replace("PULLS", str(pulls)).replace("VISIBILITY", visibility))
        (root / "gh").chmod(0o755)
        (root / "list.json").write_text(json.dumps(listing))
        with patch.dict(os.environ, PATH=f"{root}:{os.environ['PATH']}"):
            return effort.main("2026-12-01", "2026-12-04", root / "list.json")

    def test_long_lists_are_read_in_parts(self):
        found = self.measure(1, {"owner/name": {}})["repositories"]
        self.assertEqual(found, [{
            "repository": "owner/name", "merged": 1, "hours open, median": 2.0, "commits, median": 3, "review threads per PR": 4.0,
            "check minutes per PR": 320, "failed runs": 4, "passed on a rerun": 4, "reverts": 1,
        }])

    def test_an_incomplete_or_private_list_gives_no_result(self):
        with self.assertRaisesRegex(SystemExit, "1 of 2 PRs of owner/name"):
            self.measure(2, {"owner/name": {}})
        with self.assertRaisesRegex(SystemExit, "public inventories only"):
            self.measure(1, {"private": {"owner/name": {}}})
        with self.assertRaisesRegex(SystemExit, "owner/name is not public"):
            self.measure(1, {"owner/name": {}}, "private")


if __name__ == "__main__":
    unittest.main()
