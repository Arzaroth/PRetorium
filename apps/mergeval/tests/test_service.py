import json
import os
import pwd
import socket
import threading
from unittest.mock import Mock

import pytest

from mergeval import service
from mergeval.policy import Stop
from mergeval.queue import Queue

from .fake import HEAD, Fake
from .test_policy import policy


def test_local_peer(tmp_path, capsys):
    lane = policy(operators=[pwd.getpwuid(os.getuid()).pw_name])
    api = Fake(lane)
    q = Queue(":memory:")
    address = str(tmp_path / "control")
    with service.Server(address, q, lambda name: {lane.lane: api}[name]) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()

        def call(cmd, *args):
            service.main(["--socket", address, cmd, lane.lane, *args])
            return json.loads(capsys.readouterr().out)

        try:
            proof = call("inspect", "1", HEAD)
            assert (
                call(
                    "enqueue",
                    "1",
                    HEAD,
                    "--review",
                    proof["review"],
                    "--attempts",
                    "1",
                    "--attest",
                    "review-log",
                )["job"]
                == 1
            )
            assert call("queue")[0]["actor"] == lane.operators[0]
            assert call("cancel", "1")["state"] == "cancelled"
            assert call("result", "1")["state"] == "cancelled"
            with pytest.raises(SystemExit):
                call("cancel", "1")
            with socket.socket(socket.AF_UNIX) as sock:
                sock.connect(address)
                sock.sendall(
                    service.message(dict(actor="other", lane=lane.lane, cmd="queue"))
                )
                assert "error" in json.loads(sock.recv(1000))
        finally:
            server.shutdown()
            thread.join()
            q.db.close()


def test_owner_names_are_stricter_than_repository_names():
    lane = vars(policy(repo="Arzaroth/demo.repo"))
    cfg = dict(app=1, lanes=[lane], allowed_owners=["Arzaroth"])
    assert "Arzaroth/demo.repo@master" in service.policies(cfg)
    with pytest.raises(Stop, match="outside rollout"):
        service.policies(cfg | {"allowed_owners": ["Arzaroth", "not.a.user"]})
    with pytest.raises(Stop, match="Invalid repository"):
        service.policies(
            dict(
                app=1,
                lanes=[lane | {"repo": "not.a.user/demo.repo"}],
                allowed_owners=["not.a.user"],
            )
        )


def test_owner_scope():
    lane = vars(policy())
    cfg = {"lanes": [lane], "app": 1}
    with pytest.raises(Stop):
        service.policies(cfg)
    for owners in ([], "Arzaroth", ["Other"], ["Arzaroth", ""], ["*"], [1]):
        with pytest.raises(Stop):
            service.policies(cfg | {"allowed_owners": owners})
    with pytest.raises(Stop, match="globally"):
        service.policies(
            dict(
                app=1,
                allowed_owners=["Other"],
                lanes=[lane | {"allowed_owners": ["Arzaroth"]}],
            )
        )
    second = lane | {"repo": "Other/Example", "repository_id": 3, "installation": 4}
    cfg = dict(app=1, allowed_owners=["Arzaroth"], lanes=[lane, second])
    with pytest.raises(Stop, match="outside rollout"):
        service.policies(cfg)
    result = service.policies(cfg | {"allowed_owners": ["Arzaroth", "Other"]})
    assert result[policy().lane].fingerprint == policy().fingerprint
    assert result["Other/Example@master"].fingerprint != policy().fingerprint
    assert "allowed_owners" not in lane


def test_service(tmp_path, monkeypatch):
    cfg = tmp_path / "config"
    config = {"lanes": [vars(policy())], "app": 1, "allowed_owners": ["Arzaroth"]}
    cfg.write_text(json.dumps(config))
    service.main(["check", str(cfg)])
    with pytest.raises(Stop):
        service.policies(config | {"lanes": config["lanes"] * 2})
    stop = threading.Event()
    work = Mock()
    work.tick.side_effect = lambda api: stop.set()
    service.worker(work, Fake(), stop)
    monkeypatch.setattr(service.Server, "serve_forever", lambda server: None)
    service.serve(config, tmp_path / "key", str(tmp_path / "socket"), tmp_path)
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path))
    fake = Mock()
    monkeypatch.setattr(service, "serve", fake)
    service.main(["serve", str(cfg)])
    fake.assert_called_once()
