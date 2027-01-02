import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
LOADER = SourceFileLoader("package", str(ROOT / "mise-tasks/package"))
package = module_from_spec(spec_from_loader("package", LOADER))
LOADER.exec_module(package)

OLDEST_CPU = [shutil.which("qemu-x86_64"), "-cpu", "qemu64"] if shutil.which("qemu-x86_64") else []
ANSWERS = {
    "gitruvius": ([], 2, "Usage: gitruvius"),
    "mergeval": (["--help"], 0, "usage: mergeval"),
    "socrates": ([], 1, "expected worker, scan, smoke or draft-evidence"),
    "tarsci": ([], 2, "Usage: tarsci plan"),
}
# A machine or a project can have both programs installed.
PATH = ":".join(folder for folder in os.environ["PATH"].split(":") if not any(Path(folder, name).exists() for name in ("gitruvius", "tarsci")))


class Packages(unittest.TestCase):
    def test_every_program_builds_from_its_own_sources(self):
        programs = {path.name for path in (ROOT / "apps").iterdir() if path.is_dir()}
        self.assertEqual(programs, set(package.PROGRAMS))
        for name in package.PROGRAMS:
            with self.subTest(name), tempfile.TemporaryDirectory() as temp:
                command = [ROOT / "mise-tasks/package", name]
                made = [
                    json.loads(subprocess.check_output([*command, Path(temp, turn)], text=True, stderr=subprocess.PIPE))
                    for turn in ("first", "second")
                ]
                self.assertEqual(made[0]["sha256"], made[1]["sha256"])
                artifact = Path(made[0]["artifact"])
                self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), made[0]["sha256"])
                self.assertEqual(artifact.name, f"{name}-{made[0]['version']}-linux-x86_64")
                args, code, text = ANSWERS[name]
                result = subprocess.run([*OLDEST_CPU, artifact, *args], cwd=temp, env={}, capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIn(text, result.stdout + result.stderr)

    def test_a_commit_from_before_a_source_existed_still_builds(self):
        older = {**package.PROGRAMS["tarsci"], "sources": [*package.PROGRAMS["tarsci"]["sources"], "apps/tarsci/package.lock"]}
        self.assertFalse((ROOT / "apps/tarsci/package.lock").exists())
        with tempfile.TemporaryDirectory() as temp, patch.dict(package.PROGRAMS, tarsci=older):
            made = package.package("tarsci", temp)
            self.assertTrue(Path(made["artifact"]).exists())

    def test_programs_share_only_libraries(self):
        for name, program in package.PROGRAMS.items():
            for source in program["sources"]:
                with self.subTest(name, source=source):
                    self.assertTrue((ROOT / source).exists())
                    self.assertTrue(source == "package.lock" or source.startswith((f"apps/{name}/", "libs/")))

    def test_an_unknown_program_builds_nothing(self):
        result = subprocess.run([ROOT / "mise-tasks/package", "other", "dist"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Programs: gitruvius, mergeval, socrates, tarsci", result.stderr)

    def test_another_platform_builds_nothing(self):
        for host in (("Darwin", "arm64"), ("Linux", "aarch64")):
            with (
                self.subTest(host),
                patch("platform.system", return_value=host[0]),
                patch("platform.machine", return_value=host[1]),
                self.assertRaisesRegex(SystemExit, "Linux x86-64 only"),
            ):
                package.package("tarsci", "dist")


if __name__ == "__main__":
    unittest.main()
