import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

INPUTS = {
    "apps/socrates": tuple(
        f"apps/socrates/{name}" for name in ("src/", "testkit/measure.blood", "package.blood", "package.lock")
    ),
    "apps/mergeval": ("apps/mergeval/src/", "apps/mergeval/engine/", "apps/mergeval/package.blood", "package.lock", "libs/review/"),
}
PATHS = tuple(name for names in INPUTS.values() for name in names)
NODE = False
TITLES = {
    "apps/socrates": "1,000 added-line checks in sOCRates",
    "apps/mergeval": "1,000 dry-run policies in Mergeval",
}
WORKLOAD = ", then ".join(TITLES.values())
SCENE = None
VERSION = "0.0.28"
DIGEST = "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b"
PATCH = "@@ -1 +1,2 @@\n-old\n+one\n+two\n@@ -9 +10 @@\n-a\n+b\n"
LANE = dict(
    branch="master", repository_id=1, installation=2, workflow_blob="a" * 40, operators=["operator"],
    checks={"ci": 1}, statuses={}, approvals=0, ocr="local", coderabbit=False,
)


def install():
    if shutil.which("blood"):
        return
    folder = Path(tempfile.mkdtemp())
    url = f"https://github.com/anomalyco/blood/releases/download/v{VERSION}/blood-{VERSION}-linux-x86_64.tar.gz"
    archive = folder / "blood.tar.gz"
    urllib.request.urlretrieve(url, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected Blood archive")
    with tarfile.open(archive) as source:
        source.extractall(folder, filter="data")
    os.environ["PATH"] = str(next(folder.rglob("blood")).parent) + os.pathsep + os.environ["PATH"]


def affected():
    span = f"{os.environ['BASE']}...{os.environ['HEAD']}"
    files = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", span], text=True).split("\0")
    hit = [
        app for app, names in INPUTS.items()
        if any(f.startswith(names) for f in files)
    ]
    return hit or list(INPUTS)


def socrates(root, app):
    workload = Path(__file__).resolve().parents[1] / "apps/socrates/testkit/measure.blood"
    (app / "testkit").mkdir(exist_ok=True)
    shutil.copyfile(workload, app / "testkit" / workload.name)
    subprocess.run(
        ["blood", "build", "socrates.measure.main", "-o", str(root / "measure")],
        cwd=app, check=True, env={**os.environ, "BLOOD_CPU": "x86-64"},
    )
    return './measure "$1"'


def mergeval(root, app):
    lanes = [LANE | dict(repo=f"example-owner/demo{i}") for i in range(1000)]
    (root / "policies.json").write_text(json.dumps(dict(app=1, allowed_owners=["example-owner"], lanes=lanes)))
    if not (app / "package.blood").exists():
        subprocess.run(["bash", ".repo/build-engine"], cwd=app, check=True)
        return 'PYTHONPATH=apps/mergeval "$2" -m mergeval check policies.json'
    subprocess.run(["blood", "pkg", "fetch"], cwd=app, check=True)
    subprocess.run(
        ["blood", "build", "--frozen", "-o", str(root / "mergeval")],
        cwd=app, check=True, env={**os.environ, "BLOOD_CPU": "x86-64"},
    )
    return "./mergeval check policies.json"


def prepare(root):
    global WORKLOAD
    apps = affected()
    WORKLOAD = ", then ".join(TITLES[app] for app in apps)
    steps = [{"apps/socrates": socrates, "apps/mergeval": mergeval}[app](root, root / app) for app in apps]
    return ["bash", "-ec", "\n".join(steps), "measure", PATCH, sys.executable]
