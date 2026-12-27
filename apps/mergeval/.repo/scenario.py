import sys

NODE = False
SCENE = None
PATHS = ("mergeval/",)
WORKLOAD = "Validate 1000 dry-run repository policies"


def prepare(root):
    return [
        sys.executable,
        "-c",
        """from mergeval.policy import Policy
for i in range(1000):
    Policy("Arzaroth/demo","master",1,2,"a"*40,["operator"],{"ci":1},{},0,"local",False).fingerprint
""",
    ]
