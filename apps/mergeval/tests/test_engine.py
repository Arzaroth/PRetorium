import json
import subprocess
import sys
import zipfile

import pytest

from mergeval import engine

from .test_policy import policy


def test_native_bundle(tmp_path, monkeypatch):
    cfg = tmp_path / "policy"
    cfg.write_text(json.dumps({"app": 1, "lanes": [vars(policy())]}))
    target = tmp_path / "mergeval.pyz"
    subprocess.run(["mise-tasks/bundle", target], check=True)
    subprocess.run([sys.executable, "-I", target, "check", cfg], check=True)
    monkeypatch.setattr(engine, "__file__", str(target / "mergeval" / "engine.py"))
    path, private = engine.executable.__wrapped__()
    with private:
        assert path.stat().st_mode & 0o777 == 0o500
        with zipfile.ZipFile(target) as bundle:
            assert path.read_bytes() == bundle.read("engine")
    assert not path.exists()


@pytest.mark.parametrize("output", ["", '["done",true]'])
def test_bad_engine(monkeypatch, tmp_path, output):
    path = tmp_path / "bad"
    emit = f"echo '{output}'" if output else ":"
    path.write_text(f"#!/bin/sh\nread line\n{emit}\nexit 1\n")
    path.chmod(0o700)
    monkeypatch.setattr(engine, "executable", lambda: (path, None))
    with pytest.raises(engine.Stop, match="engine"):
        engine.invoke("policy")
