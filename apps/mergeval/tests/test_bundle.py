import hashlib
import json
import runpy
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest


def test_publish(tmp_path, monkeypatch, capsys):
    target = tmp_path / "mergeval.pyz"
    target.write_bytes(b"old")
    target.chmod(0o600)
    monkeypatch.setattr(sys, "argv", ["bundle", str(target)])
    task = Path("mise-tasks/bundle")
    with monkeypatch.context() as context:

        def fail(*args):
            raise OSError("no space")

        context.setattr(zipfile.ZipFile, "writestr", fail)
        with pytest.raises(OSError):
            runpy.run_path(str(task))
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"old"
    runpy.run_path(str(task))
    assert target.stat().st_mode & 0o777 == 0o600
    assert (
        capsys.readouterr().out.strip()
        == hashlib.sha256(target.read_bytes()).hexdigest()
    )
    with zipfile.ZipFile(target) as app:
        assert app.read("mergeval/queue.py") == Path("mergeval/queue.py").read_bytes()


def test_bundle_does_not_read_another_build(tmp_path, monkeypatch):
    target = tmp_path / "mergeval.pyz"
    monkeypatch.setattr(sys, "argv", ["bundle", str(target)])
    read = Path.read_bytes

    def replaced(path):
        if path.absolute() == Path(".engine").absolute():
            return b"concurrent build"
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", replaced)
    runpy.run_path("mise-tasks/bundle")
    with zipfile.ZipFile(target) as bundle:
        assert bundle.read("engine").startswith(b"\x7fELF")


def test_portable_bundle(tmp_path, monkeypatch):
    target = tmp_path / "mergeval.pyz"
    monkeypatch.setenv("BLOOD_CPU", "x86-64-v3")
    subprocess.run(["mise-tasks/bundle", target], check=True)
    with zipfile.ZipFile(target) as bundle:
        binary = Path(bundle.extract("engine", tmp_path))
    binary.chmod(0o500)
    emulator = shutil.which("qemu-x86_64")
    cmd = [emulator, "-cpu", "qemu64", binary] if emulator else [binary]
    cmd.append("engine")
    head = "a" * 40
    reply = subprocess.run(
        cmd,
        input=json.dumps({"op": "sha", "head": head}) + "\n",
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    assert json.loads(reply.stdout) == ["done", head]
