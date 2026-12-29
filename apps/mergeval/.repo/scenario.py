import subprocess
import sys

NODE = False
SCENE = None
PATHS = ("mergeval/", "engine/")
WORKLOAD = "Validate 1000 dry-run repository policies (interpreter startup only on an empty base)"


def install():
    pass


def prepare(root):
    if (root / "engine").is_dir():
        subprocess.run(["bash", ".repo/build-engine"], cwd=root, check=True)
    if root.name == "base" and not any(root.iterdir()):
        return [sys.executable, "-c", "pass"]

    return [
        sys.executable,
        "-c",
        """from mergeval.service import policies
lane = dict(repo="Arzaroth/demo", branch="master", repository_id=1, installation=2,
            workflow_blob="a"*40, operators=["operator"], checks={"ci":1}, statuses={},
            approvals=0, ocr="local", coderabbit=False)
config = dict(app=1, allowed_owners=["Arzaroth"], lanes=[lane])
for i in range(1000):
    policies(config)["Arzaroth/demo@master"].fingerprint
""",
    ]
