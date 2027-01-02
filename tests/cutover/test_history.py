import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import history

GH = """#!/usr/bin/env python3
import json, sys
path, pull = sys.argv[-1].split("?")[0], dict(number=1, head=dict(sha="a" * 40), merge_commit_sha="b" * 40, merged_at="2027-01-01")
if "graphql" in sys.argv:
    one = dict(totalCount=1)
    thread = dict(totalCount=1, nodes=[dict(comments=one)])
    node = dict(comments=dict(totalCount=COMMENTS), reviews=one, reviewThreads=thread)
    page = dict(hasNextPage=False)
    answer = dict(issues=dict(totalCount=0, pageInfo=page, nodes=[]), pullRequests=dict(totalCount=1, pageInfo=page, nodes=[node]), releases=dict(totalCount=0))
    print(json.dumps(dict(data=dict(repository=answer))))
elif path.endswith("check-runs"):
    print(json.dumps([dict(check_runs=[dict(id=1)]), dict(check_runs=[])]))
elif path.endswith("releases"):
    print("[[]]")
else:
    print(json.dumps([[pull]]))
"""


class History(unittest.TestCase):
    def export(self, comments):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (root / "gh").write_text(GH.replace("COMMENTS", str(comments)))
        (root / "gh").chmod(0o755)
        source = root / "owner/name"
        source.mkdir(parents=True)
        for command in (["init", "-q", "-b", "main"], ["-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "one"], ["update-ref", "refs/pull/1/head", "HEAD"]):
            subprocess.run(["git", *command], cwd=source, check=True)
        (root / "out").mkdir()
        with patch.dict(os.environ, PATH=f"{root}:{os.environ['PATH']}"):
            report = history.export("owner/name", root / "out", f"{root}/")
        return report, root / "out/owner-name"

    def test_a_complete_export(self):
        report, folder = self.export(1)
        self.assertEqual((report["problems"], report["references"]), ([], 2))
        self.assertEqual(report["saved"]["statuses"], 2)
        self.assertEqual(json.loads((folder / "check-runs.json").read_text()), [{"id": 1}, {"id": 1}])
        subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=folder, check=True)

    def test_a_missing_comment_is_reported(self):
        self.assertEqual(self.export(3)[0]["problems"], ["comments: 1 saved, 3 on GitHub"])


if __name__ == "__main__":
    unittest.main()
