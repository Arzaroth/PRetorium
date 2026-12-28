import hashlib
import subprocess
import sys
import urllib.request
from pathlib import Path

VERSION = "0.0.25"
SHA256 = "0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84"
url = f"https://github.com/anomalyco/blood/releases/download/v{VERSION}/blood-{VERSION}-linux-x86_64.tar.gz"
dest = Path(sys.argv[1])
archive = dest / "compiler.tar.gz"
with urllib.request.urlopen(url, timeout=60) as response:
    archive.write_bytes(response.read())
if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
    raise SystemExit("Unexpected Blood archive checksum")
subprocess.run(["tar", "-xzf", archive, "-C", dest, "--no-same-owner"], check=True)
