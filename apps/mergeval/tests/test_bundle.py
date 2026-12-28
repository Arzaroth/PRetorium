import hashlib
import runpy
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
