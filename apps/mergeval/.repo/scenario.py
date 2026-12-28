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
        """from mergeval.policy import Policy
for i in range(1000):
    Policy("Arzaroth/demo","master",1,2,"a"*40,["operator"],{"ci":1},{},0,"local",False).fingerprint
""",
    ]
