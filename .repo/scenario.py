import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

APPS = ("apps/socrates", "apps/mergeval")
PATHS = tuple(
    f"{APPS[0]}/{name}" for name in ("src/", "testkit/measure.blood", "package.blood", "package.lock")
) + tuple(f"{APPS[1]}/{name}" for name in ("mergeval/", "engine/"))
NODE = False
WORKLOAD = "1,000 added-line checks in sOCRates, then 1,000 dry-run policies in Mergeval"
SCENE = None
VERSION = "0.0.28"
DIGEST = "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b"
PATCH = "@@ -1 +1,2 @@\n-old\n+one\n+two\n@@ -9 +10 @@\n-a\n+b\n"
POLICIES = """from mergeval.service import policies
lane = dict(repo="example-owner/demo", branch="master", repository_id=1, installation=2,
            workflow_blob="a"*40, operators=["operator"], checks={"ci":1}, statuses={},
            approvals=0, ocr="local", coderabbit=False)
config = dict(app=1, allowed_owners=["example-owner"], lanes=[lane])
for i in range(1000):
    policies(config)["example-owner/demo@master"].fingerprint
"""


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


def prepare(root):
    global WORKLOAD
    socrates, mergeval = (root / app for app in APPS)
    script = []
    if socrates.is_dir():
        workload = Path(__file__).resolve().parents[1] / APPS[0] / "testkit" / "measure.blood"
        (socrates / "testkit").mkdir(exist_ok=True)
        shutil.copyfile(workload, socrates / "testkit" / workload.name)
        subprocess.run(
            ["blood", "build", "socrates.measure.main", "-o", str(root / "measure")],
            cwd=socrates, check=True, env={**os.environ, "BLOOD_CPU": "x86-64"},
        )
        script.append('./measure "$1"')
    if mergeval.is_dir():
        subprocess.run(["bash", ".repo/build-engine"], cwd=mergeval, check=True)
        script.append(f'cd {APPS[1]} && exec "$2" -c "$3"')
    if len(script) < len(APPS):
        WORKLOAD += f". The {root.name} revision has {len(script)} of the two programs"
    return ["bash", "-ec", "\n".join(script), "measure", PATCH, sys.executable, POLICIES]
