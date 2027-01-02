import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from replay import producer
from review import ROOT, evidence, load


class Producer(unittest.TestCase):
    def test_the_workspace_publisher_writes_the_labelled_reports(self):
        target = ROOT / "apps/socrates/target"
        target.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target) as temp:
            app = Path(temp) / "socrates"
            shutil.copytree(ROOT / "apps/socrates/src", app / "src")
            for name in ("package.blood", "package.lock"):
                shutil.copy(ROOT / "apps/socrates" / name, app)
            (app / "testkit").mkdir()
            shutil.copy(Path(__file__).with_name("probe.blood"), app / "testkit")
            probe = Path(temp) / "probe"
            build = ["blood", "build", "socrates.probe.main", "--dev", "--frozen", "-o", probe]
            subprocess.run(build, cwd=app, check=True, capture_output=True)
            cases = [c for c in evidence("sOCRates") if "report" in c]
            cases = [c for c in cases if not c["report"].get("skipped") or "producer" in c]
            made = producer(probe, load("evidence"), cases)
        self.assertGreater(len(cases), 5)
        for case, report in zip(cases, made["reports"], strict=True):
            with self.subTest(case["id"]):
                self.assertEqual(report["body"], case["comments"][0]["body"])
                self.assertEqual(report["description"], case["statuses"][0]["description"])


if __name__ == "__main__":
    unittest.main()
