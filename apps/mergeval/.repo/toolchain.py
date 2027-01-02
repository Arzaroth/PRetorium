import hashlib
import subprocess
import sys
import urllib.request
from pathlib import Path

VERSION = "0.0.28"
SHA256 = "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b"
url = f"https://github.com/anomalyco/blood/releases/download/v{VERSION}/blood-{VERSION}-linux-x86_64.tar.gz"
dest = Path(sys.argv[1])
archive = dest / "compiler.tar.gz"
with urllib.request.urlopen(url, timeout=60) as response:
    archive.write_bytes(response.read())
if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
    raise SystemExit("Unexpected Blood archive checksum")
subprocess.run(["tar", "-xzf", archive, "-C", dest, "--no-same-owner"], check=True)
