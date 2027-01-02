import json
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

from test_packages import PATH

ROOT = Path(__file__).resolve().parents[2]
LOADER = SourceFileLoader("kit", str(ROOT / "mise-tasks/kit"))
kit = module_from_spec(spec_from_loader("kit", LOADER))
LOADER.exec_module(kit)
RETIRED = re.compile(r"\.repo/(scan\b|\w+\.py)")


class Files(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Kit(unittest.TestCase):
    """A project that moves from copied scripts to the pinned programs, with nothing installed beforehand."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(tempfile.TemporaryDirectory())).resolve()
        cls.kit = cls.root / "kit"
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Files, directory=cls.root))
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.address = f"http://127.0.0.1:{server.server_port}"
        cls.made = kit.kit(cls.kit, "HEAD", f"{cls.address}/kit/releases/")
        cls.program = next(cls.kit.glob("releases/gitruvius-*/*"))

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.home / "project"
        self.repo.mkdir()
        folders = {f"MISE_{name}_DIR": str(self.home / name.lower()) for name in ("DATA", "CACHE", "STATE", "CONFIG")}
        self.env = {"PATH": PATH, "HOME": str(self.home), "MISE_TRUSTED_CONFIG_PATHS": str(self.home), **folders}
        self.run_in("git", "init", "-q")
        self.sync("previous/baseline", "--apply")
        self.before = self.tree()

    def run_in(self, *command, code=0, sandbox=()):
        result = subprocess.run([*sandbox, *map(str, command)], cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def sync(self, templates, *args):
        return self.run_in(self.program, "baseline", "sync", "--from", self.kit / templates, *args)

    def tree(self):
        files = [path for path in self.repo.rglob("*") if path.is_file() and ".git" not in path.relative_to(self.repo).parts]
        return {str(path.relative_to(self.repo)): (path.stat().st_mode, path.read_bytes()) for path in files}

    def offline(self, *command, code=0):
        sandbox = ["bwrap", "--unshare-net", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp"]
        sandbox += ["--bind", self.home, self.home, "--chdir", self.repo]
        return self.run_in("mise", "x", "http:gitruvius", "http:tarsci", "--", *command, code=code, sandbox=sandbox)

    def test_a_project_moves_to_the_pinned_programs_and_back(self):
        self.sync("baseline", "--apply")
        self.assertEqual(json.loads((self.repo / ".repo/baseline.json").read_text())["tools"], self.made["tools"])
        self.assertFalse([name for name in self.tree() if name.startswith(".repo/") and RETIRED.match(name)])
        self.run_in("mise", "install", "http:gitruvius", "http:tarsci")
        self.offline("gitruvius", "baseline", "check")
        installed = next(self.home.glob("data/installs/http-tarsci/0.*.*/tarsci")).resolve()
        installed.chmod(0o755)
        with installed.open("ab") as program:
            program.write(b"changed")
        self.assertIn("is not the reviewed build", self.offline("gitruvius", "baseline", "check", code=1))
        self.sync("previous/baseline", "--rollback", "--apply")
        self.assertEqual(self.tree(), self.before)

    def test_the_approved_files_are_the_installed_ones(self):
        pins = json.loads((self.kit / "pins.json").read_text())
        self.sync("baseline", "--apply")
        action = self.repo / ".github/actions/pr-test/action.yml"
        action.parent.mkdir(parents=True)
        action.write_text("mine")
        for profile, grouping in (("pinned", "--no-group-pr-checks"), ("pinned-grouped", "--group-pr-checks")):
            self.sync("baseline", "--apply", grouping)
            self.run_in("git", "add", "-A", ":!.github/actions")
            rows = (row.split("\t") for row in self.run_in("git", "ls-files", "-s").splitlines())
            found = {name: entry[:-2].replace(" ", " blob ") for entry, name in rows}
            self.assertEqual(found, {name: entry for name, entry in pins[profile].items() if entry})
            self.assertEqual({name for name, entry in pins[profile].items() if not entry}, {name for name in self.before if RETIRED.match(name)})
        self.assertNotEqual(*pins.values())

    def test_one_program_changes_at_a_time(self):
        source, folders = self.home / "source", [self.kit / "baseline"]
        subprocess.run(["git", "clone", "-q", ROOT, source], check=True)
        for name in kit.TOOLS:
            for path, before, after in (("package.blood", '"0.1.0"', '"0.2.0"'), ("src/main.blood", "Usage: ", "Usage of 0.2.0: ")):
                file = source / "apps" / name / path
                self.assertIn(before, file.read_text())
                file.write_text(file.read_text().replace(before, after, 1))
            identity = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false")
            subprocess.run(["git", *identity, "commit", "-qam", name], cwd=source, check=True)
            target = self.root / f"with-{name}"
            subprocess.run([source / "mise-tasks/kit", target, "HEAD", f"{self.address}/{target.name}/releases"], check=True, capture_output=True)
            folders.append(target / "baseline")
        seen = []
        for folder in (*folders, *folders[-2::-1]):
            self.sync(folder, "--apply")
            if len(seen) < len(folders):
                self.run_in("mise", "install", "http:gitruvius", "http:tarsci")
            self.offline("gitruvius", "baseline", "check")
            usage = [self.offline(name, code=2).split("Usage")[1][:9] for name in kit.TOOLS]
            seen.append([text == " of 0.2.0" for text in usage])
        self.assertEqual(seen, [[False, False], [True, False], [True, True], [True, False], [False, False]])

    def test_a_changed_download_is_not_installed(self):
        self.sync("baseline", "--apply")
        config = self.repo / ".config/mise/conf.d/baseline.toml"
        config.write_text(re.sub(r"sha256:\w{8}", "sha256:00000000", config.read_text()))
        self.assertIn("hecksum", self.run_in("mise", "install", "http:gitruvius", code=1))

    def test_the_templates_leave_the_scripts_behind(self):
        for path in filter(Path.is_file, (self.kit / "baseline").rglob("*")):
            with self.subTest(path.name):
                self.assertIsNone(RETIRED.search(path.read_text()))
                self.assertFalse(path.is_symlink())
        scan = (self.kit / "baseline/mise-tasks/scan").read_text()
        tools = re.search(r"mise x (.+?) --", scan)[1]
        self.assertIn(f"install_args: {tools}\n", (self.kit / "baseline/.github/workflows/baseline.yml").read_text())
        self.assertEqual(tools.split()[:-2], re.search(r"mise x (.+?) --", (self.kit / "previous/baseline/.repo/scan").read_text())[1].split())

    def test_an_existing_folder_stays(self):
        with self.assertRaisesRegex(SystemExit, "exists already"):
            kit.kit(self.kit)


if __name__ == "__main__":
    unittest.main()
