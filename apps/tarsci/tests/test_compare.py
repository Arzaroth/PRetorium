import base64
import io
import json
import os
import shlex
import shutil
import sys
import time
import uuid
from pathlib import Path

from test_scan import Repository

HOST = Path(__file__).resolve().parents[1] / "src/host.blood"
PYTHON = """#!{python}
import atexit, os, pathlib, runpy, sys
seen, log = set(), pathlib.Path({log!r})
def trace(frame, event, _):
    if frame.f_code.co_filename.endswith("/evidence.py"):
        seen.add(frame.f_lineno)
        return trace
if sys.argv[1] == "-m":
    print(*sys.argv[1:], file=open({calls!r}, "a"))
    sys.exit()
sys.argv, sys.executable = sys.argv[2:], __file__
sys.path[0] = os.path.dirname(sys.argv[0])
atexit.register(lambda: log.with_name(f"{{log.name}}.{{os.getpid()}}").write_text(" ".join(map(str, seen))))
sys.settrace(trace)
runpy.run_path(sys.argv[0], run_name="__main__")
"""
TOOL = """#!/bin/sh
echo "$(basename "$0")" "$@" >> {calls}
{body}
"""
PLAIN = """
import os
PATHS, NODE, WORKLOAD, SCENE = ("app",), False, "sample", None
def prepare(root):
    return ["sh", "-c", "exit 0"]
"""


def unreached(work):
    """Lines of the scenario host that no test ran."""
    source = HOST.read_text().split('r##"', 1)[1].rsplit('"##', 1)[0]
    codes, lines = [compile(source, "evidence.py", "exec")], set()
    while codes:
        code = codes.pop()
        lines |= {line for _, _, line in code.co_lines() if line}
        codes += [item for item in code.co_consts if hasattr(item, "co_lines")]
    for log in work.glob("python*"):
        lines -= {int(line) for line in log.read_text().split()}
    return sorted(lines)


class Project(Repository):
    def __init__(self, test, scenario=PLAIN):
        super().__init__(test)
        self.tools = Path(self.env["PATH"])
        self.log = self.outer / "log"
        self.log.touch()
        for name in ("tar", "env", "sleep", "cat", "basename"):
            (self.tools / name).symlink_to(shutil.which(name))
        trace = str(Path(test.work.name) / f"python{uuid.uuid4().hex}")
        self.tool("python3", PYTHON.format(python=sys.executable, log=trace, calls=str(self.log)))
        self.start = self.commit({".repo/scenario.py": scenario, "app": "old", "other": ""})

    def tool(self, name, text):
        (self.tools / name).write_text(text)
        (self.tools / name).chmod(0o755)

    def fake(self, name, body=""):
        self.tool(name, TOOL.format(calls=shlex.quote(str(self.log)), body=body))

    def calls(self):
        rows = self.log.read_text().splitlines()
        self.log.write_text("")
        return rows

    def ask(self, command, base="HEAD^", head="HEAD", **env):
        result = self.test.run_program(command, base, head, cwd=self.root, env=self.env | env)
        self.test.assertEqual(result.returncode, 0, result.stderr)
        self.test.assertEqual(list((self.outer / "temp").iterdir()), [])
        return json.loads(result.stdout)

    def refuse(self, command, message, *args, **env):
        self.test.unusable(command, *(args or ("HEAD^", "HEAD")), message=message, cwd=self.root, env=self.env | env)
        self.test.assertEqual(list((self.outer / "temp").iterdir()), [])


class Compare:
    def test_what_needs_a_comparison(self):
        repo = Project(self)
        cases = [
            ({"other": "1"}, False), ({"app": "new"}, True), ({"a": ""}, False), ({".repo/evidence.py": ""}, True), ({".repo/scenes/a.qml": ""}, True),
            ({".github/workflows/evidence.yml": ""}, True), ({".repo/scenario.py": PLAIN + "# new\n"}, True), ({"src/app": ""}, False),
        ]
        for files, run in cases:
            with self.subTest(files=list(files)):
                head = repo.commit(files)
                self.assertEqual(repo.ask("scope"), {"version": 1, "run": run, "base": repo.git("rev-parse", "HEAD^"), "head": head})
        (repo.root / "app").unlink()
        repo.commit()
        self.assertTrue(repo.ask("scope")["run"])
        repo.commit({".repo/scenario.py": PLAIN.replace('("app",)', "1")})
        repo.refuse("scope", "The scenario failed")
        repo.commit({".repo/scenario.py": PLAIN.replace('("app",)', "(1,)")})
        repo.refuse("scope", "The scenario is not valid")
        (repo.root / ".repo/scenario.py").unlink()
        repo.commit()
        self.assertFalse(repo.ask("scope")["run"])
        repo.refuse("compare", "The project has no .repo/scenario.py")
        repo.refuse("scope", "Unknown commit none", "none", "HEAD")
        repo.refuse("scope", "Usage: tarsci plan", "HEAD", "--all")
        repo.git("switch", "--quiet", "--orphan", "alone")
        repo.commit({"x": ""})
        repo.refuse("scope", "Cannot compare: unrelated-history", "main", "HEAD")

    def test_the_node_version(self):
        repo = Project(self, PLAIN.replace("False", "True"))
        repo.commit({"app": "new"})
        self.assertEqual(repo.ask("scope")["node_version"], "22")
        for name, pin, version in (("mise.toml", '"20"', "20"), (".mise.toml", '"24.22.2"', "24.22.2"), (".mise.toml", '{version = "24.22.2"}', "24.22.2")):
            (repo.root / name).write_text(f"[tools]\nnode = {pin}\n")
            self.assertEqual(repo.ask("scope")["node_version"], version)
        for pin in (r'"22\nrun=yes"', '"lts"', "22", "{}"):
            (repo.root / ".mise.toml").write_text(f"[tools]\nnode = {pin}\n")
            repo.refuse("scope", "Expected a numeric Node version")
        repo.commit({"other": "1"})
        self.assertNotIn("node_version", repo.ask("scope"))

    def test_both_revisions_run_in_turns(self):
        repo = Project(self)
        scenario = f"""
import os
from pathlib import Path
PATHS, NODE, WORKLOAD, SCENE = ("app",), False, "later", None
TIP = os.environ["HEAD"][:4]
os.environ["ODD"] = "\\udcff"
def install():
    os.environ["INSTALLED"] = "yes"
def prepare(root):
    global WORKLOAD
    WORKLOAD = "sample " + os.environ["BASE"][:4]
    os.environ.pop("GONE", None)
    print("::warning::noise")
    (root / "run").write_text('#!/bin/sh\\necho $(cat app) $INSTALLED $GONE $1 $HEAD | cut -c-20 >> {repo.log}\\n' + ("sleep 0.1\\n" if root.name == "head" else ""))
    (root / "run").chmod(0o755)
    return ["./run", Path(root.name)]
"""
        base = repo.commit({".repo/scenario.py": scenario})
        (repo.root / "link").symlink_to("app")
        head = repo.commit({"app": "new", ".mise.toml": "[broken"})
        (repo.tools / "cut").symlink_to(shutil.which("cut"))
        shadow = repo.outer / "shadow"
        shadow.mkdir()
        (shadow / "scenario.py").write_text("raise SystemExit('the wrong scenario')")
        found = repo.ask("compare", GITHUB_ACTIONS="true", GONE="gone", HEAD="stale", PYTHONPATH=str(shadow))
        tip = head[:7]
        self.assertEqual(repo.calls(), [f"old yes base {tip}", f"new yes head {tip}", f"new yes head {tip}", f"old yes base {tip}"] * 6)
        metrics = found.pop("metrics")
        self.assertEqual(found, {"version": 1, "base": base, "head": head, "workload": f"sample {base[:4]}", "samples": 11, "measured_base": base})
        for median, late, memory in metrics:
            self.assertLessEqual(median, late)
            self.assertTrue(0 < memory < 100)
            self.assertEqual([median, late, memory], [round(value, 3) for value in (median, late, memory)])
        self.assertGreater(metrics[1][0], max(100, metrics[0][0]))
        repo.git("switch", "--quiet", "-c", "target", base)
        tip = repo.commit({"unrelated": ""})
        repo.git("switch", "--quiet", "main")
        found = repo.ask("compare", tip)
        self.assertEqual((found["base"], found["measured_base"], found["workload"]), (tip, base, f"Measured from {base[:12]}. sample {tip[:4]}"))
        self.assertEqual(repo.calls()[:2], [f"old base {head[:11]}", f"new head {head[:11]}"])

    def test_nothing_survives_a_sample(self):
        repo = Project(self)
        child = repo.outer / "child"

        def sample(script, limit=60_000_000_000):
            result = self.run_program("sample", str(limit), "sh", "-c", f"sleep 30 & echo $! > {child}; {script}", env=repo.env)
            stat = Path("/proc", child.read_text().strip(), "stat")
            for _ in range(100):
                try:
                    if stat.read_text().split()[2] == "Z":
                        return result
                except OSError:
                    return result
                time.sleep(0.02)
            self.fail("A child survived the sample")

        # kcov reports the child it saw being killed after the answer.
        self.assertGreater(json.loads(sample("exit 0").stdout.splitlines()[0])["kib"], 0)
        self.assertIn("The workload did not finish", sample("wait", 500_000_000).stderr)
        self.assertIn("The workload failed", sample("exit 3").stderr)
        result = self.run_program("sample", "60000000000", sys.executable, "-c", "x = bytearray(80 << 20)")
        self.assertGreater(json.loads(result.stdout)["kib"], 80 << 10)
        self.unusable("sample", "1", "./missing", message="Cannot run ./missing")
        self.unusable("sample", "soon", "true", message="Usage: tarsci plan")

    def test_a_failure_gives_no_comparison(self):
        repo = Project(self)
        for before, after, message in (("exit 0", "exit 1", "A measurement failed"), ('["sh", "-c", "exit 0"]', "[]", "The scenario is not valid"), ('"sh", "-c", "exit 0"', "1", "The scenario failed"), ('"sample"', "1", "The scenario is not valid")):
            repo.commit({".repo/scenario.py": PLAIN.replace(before, after)})
            repo.refuse("compare", message)
        for name, message in (("tar", "tar failed"), ("python3", "The scenario gave no answer")):
            (repo.tools / name).unlink()
            repo.tool(name, "#!/bin/sh\nexit " + ("1" if name == "tar" else "0") + "\n")
            repo.refuse("compare" if name == "tar" else "scope", message)
        (repo.tools / "python3").unlink()
        repo.refuse("scope", "python3 is unavailable")
        (repo.tools / "mktemp").unlink()
        repo.refuse("scope", "mktemp is unavailable")
        repo.tool("mktemp", "#!/bin/sh\nexit 1\n")
        repo.refuse("scope", "Cannot create a temporary folder")

    def test_scenes_are_compared(self):
        from PIL import Image

        scenario = """
from PIL import Image
PATHS, NODE, WORKLOAD, SCENE = ("app",), False, "sample", "Window"
def install(): pass
def prepare(root): return ["sh", "-c", "exit 0"]
def capture(root):
    kind, size = (root / "app").read_text().split()
    image = Image.new("RGB", (int(size), 700))
    if kind != "blank":
        image.putdata([(x % 256, y % 256, 0) for y in range(700) for x in range(int(size))])
    if kind == "dot":
        image.paste((0, 0, 255), (10, 20, 40, 60))
    image.save(root / "shot.png")
    return root / "shot.png"
"""
        repo = Project(self, scenario)
        repo.commit({"app": "plain 1000"})
        repo.commit({"app": "dot 1000"})
        found = repo.ask("compare", GITHUB_ACTIONS="true")
        self.assertEqual(repo.calls(), ["-m pip install Pillow==12.2.0"])
        self.assertEqual((found["scene"], found["pixels"], found["changed"]), ("Window", 700_000, 1200))
        images = [Image.open(io.BytesIO(base64.b64decode(text))) for text in found["images"]]
        self.assertEqual([(image.format, image.size) for image in images], [("PNG", (800, 560))] * 3)
        colours = [image.convert("RGB").getpixel((20, 32)) for image in images]
        self.assertGreater(colours[1][2], 128)
        self.assertGreater(colours[2][0], 200)
        repo.commit({"other": "same"})
        self.assertEqual(repo.ask("compare")["changed"], 0)
        for app in ("plain 900", "blank 1000", "plain 6000"):
            repo.commit({"app": app})
            repo.refuse("compare", "The scenario failed")

    def test_the_helpers_for_scenarios(self):
        scenario = """
from pathlib import Path
from evidence import install_qt, node_install, qml_scene, rust_example, run
PATHS, NODE, WORKLOAD, SCENE = ("app",), False, "sample", None
def install(): install_qt()
def prepare(root):
    node_install(root / "web")
    for gl in (False, True):
        assert qml_scene(root, Path(__file__).parent / "scenes/a.qml", gl) == root / "scene.png"
    run("sh", "-c", "exit 0")
    return rust_example(root, Path(__file__).parent / "measurement.rs")
"""
        repo = Project(self, scenario)
        repo.commit({"web/package.json": '{"packageManager": "pnpm@11.1.0+sha512.abc"}', ".repo/scenes/a.qml": "Item {}", ".repo/measurement.rs": "fn main() {}"})
        repo.commit()
        for name in ("sudo", "npx", "qml6"):
            repo.fake(name)
        repo.fake("xvfb-run", 'shift; exec "$@"')
        repo.fake("cargo", "mkdir -p target/release/examples; printf '#!/bin/sh\\n' > target/release/examples/measurement; chmod +x target/release/examples/measurement")
        for name in ("mkdir", "chmod"):
            (repo.tools / name).symlink_to(shutil.which(name))
        repo.ask("compare", GITHUB_ACTIONS="true")
        qml, gl = "qml6 -I tests/qml/stubs Scene.qml", "xvfb-run -a env QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 QML_XHR_ALLOW_FILE_READ=1 QT_FORCE_STDERR_LOGGING=1 TZ=UTC"
        calls = ["npx --yes pnpm@11.1.0 install --frozen-lockfile", qml, f"{gl} {repo.tools}/{qml}", qml, "cargo build --locked --release --example measurement"]
        self.assertEqual(repo.calls(), ["sudo apt-get update -qq", "sudo apt-get install -y qml-qt6 ^qml6-module-qtqml ^qml6-module-qtquick", *calls, *calls])

    def test_a_rust_test_can_be_the_workload(self):
        scenario = PLAIN + 'RUST = ("src/", "app", "fast", "one test")\n'
        scenario = scenario.replace('"src/"', '("src/",)')
        repo = Project(self, scenario)
        repo.commit({"web/package.json": '{"packageManager": "pnpm@11.1.0"}'})
        repo.commit({"src/main.rs": ""})
        self.assertEqual(repo.ask("scope")["node_version"], "22")
        program = repo.outer / "program"
        program.write_text(f'#!/bin/sh\necho "$@" >> {repo.log}\n[ "$1" = --exact ] || printf "a::fast: test\\na::breakfast: test\\n"\n')
        program.chmod(0o755)
        rows = [{"reason": "x"}, {"executable": None, "target": {"name": "app"}}, {"executable": str(program), "target": {"name": "app"}}]
        repo.fake("cargo", "\n".join(f"echo {shlex.quote(json.dumps(row))}" for row in rows))
        repo.fake("npx")
        self.assertEqual(repo.ask("compare", GITHUB_ACTIONS="true")["workload"], "one test")
        calls = repo.calls()
        self.assertEqual(calls[:3], ["npx --yes pnpm@11.1.0 install --frozen-lockfile", "cargo test --locked --bin app --no-run --message-format=json", "--list --format=terse"])
        self.assertEqual(calls.count("--exact a::fast"), 24)
        repo.commit({"src/main.rs": "1", "app": "1"})
        self.assertEqual(repo.ask("compare")["workload"], "sample")
