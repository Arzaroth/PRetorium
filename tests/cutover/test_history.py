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
    thread = dict(totalCount=THREADS, nodes=[dict(comments=one)])
    node = dict(comments=dict(totalCount=COMMENTS), reviews=one, reviewThreads=thread)
    page = dict(hasNextPage=False)
    answer = dict(issues=dict(totalCount=0, pageInfo=page, nodes=[]), pullRequests=dict(totalCount=1, pageInfo=page, nodes=[node]), releases=dict(totalCount=0))
    print(json.dumps(dict(data=dict(repository=answer))))
elif path.endswith("check-runs"):
    assert sys.argv[-1].startswith(path + "?filter=all&")
    print(json.dumps([dict(total_count=RUNS, check_runs=[dict(id=1)]), dict(total_count=RUNS, check_runs=[])]))
elif path.endswith("releases"):
    print("[[]]")
else:
    print(json.dumps([[pull]]))
"""


class History(unittest.TestCase):
    def export(self, comments, threads=1, runs=1):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (root / "gh").write_text(GH.replace("COMMENTS", str(comments)).replace("THREADS", str(threads)).replace("RUNS", str(runs)))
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

    def test_what_github_leaves_out_stops_the_export(self):
        for limits, message in ((dict(threads=101), "more than 100 review threads"), (dict(runs=3), "has 3 entries and gave 1")):
            with self.assertRaisesRegex(SystemExit, message):
                self.export(1, **limits)

    def test_only_previews_and_peeled_tags_are_skipped(self):
        names = ["HEAD", "refs/heads/merge", "refs/tags/release/merge", "refs/tags/v1", "refs/tags/v1^{}", "refs/pull/1/head", "refs/pull/1/merge"]
        found = history.refs("".join(f"{'a' * 40}\t{name}\n" for name in names))
        self.assertEqual(list(found), ["refs/heads/merge", "refs/tags/release/merge", "refs/tags/v1", "refs/pull/1/head"])


if __name__ == "__main__":
    unittest.main()
