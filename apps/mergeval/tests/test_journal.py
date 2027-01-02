import json
import subprocess
from contextlib import closing
from pathlib import Path

import pytest

from mergeval import service
from mergeval.engine import Stop, invoke
from mergeval.journal import JAIL, Journal
from mergeval.policy import Retry
from mergeval.queue import Queue

from .fake import HEAD, Fake
from .test_policy import policy
from .test_queue import enqueue, result, verified


@pytest.fixture
def merged(tmp_path):
    api = Fake()
    api.journal = Journal(tmp_path / "journal", 1 << 20)
    queue = Queue(":memory:")
    with closing(queue.db):
        verified(queue, api)
        queue.tick(api)
        assert result(queue, api, 2)["state"] == "merged"
    return sorted((tmp_path / "journal").iterdir())


def outcome(capsys, *paths):
    try:
        service.main(["replay", *map(str, paths)])
        code = 0
    except SystemExit as error:
        code = error.code
    return code, json.loads(capsys.readouterr().out)


def rewrite(path, change):
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    path.write_text("".join(json.dumps(line) + "\n" for line in change(lines)))


def merging(paths):
    return next(p for p in paths if '"ask": ["merge"' in p.read_text())


def test_replay_repeats_every_decision(merged, capsys):
    assert {p.name.split("-")[1] for p in merged} == {"command.jsonl", "tick.jsonl"}
    assert merged[0].stat().st_mode & 0o777 == 0o600
    assert merged[0].parent.stat().st_mode & 0o777 == 0o700
    code, rows = outcome(capsys, *merged)
    assert code == 0 and {row["result"] for row in rows} == {"same"}
    assert len(rows) == len(merged)


def test_refusal_is_recorded_and_repeated(tmp_path, capsys):
    api = Fake()
    api.journal = Journal(tmp_path, 1 << 20)
    api.pr["draft"] = True
    queue = Queue(":memory:")
    with closing(queue.db), pytest.raises(Stop, match="draft"):
        queue.command(api, "alice", "inspect", 1, HEAD)
    (path,) = tmp_path.iterdir()
    assert json.loads(path.read_text().splitlines()[-1])["end"]["kind"] == "stop"
    assert outcome(capsys, path)[0] == 0


def test_changed_evidence_changes_the_decision(merged, capsys):
    path = merging(merged)
    rewrite(path, lambda lines: json.loads(json.dumps(lines).replace("clean", "dirty")))
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "different" and "dirty" in row["detail"]


def test_missing_merge_is_a_difference(merged, capsys):
    path = merging(merged)
    extra = [{"ask": ["merge", [9, HEAD]]}, {"reply": {"ok": HEAD}}]
    rewrite(path, lambda lines: lines[:-1] + extra + lines[-1:])
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "different" and "Missing" in row["detail"]


def test_unexpected_effect_is_a_difference(merged, capsys):
    path = merging(merged)

    def drop(lines):
        at = next(i for i, x in enumerate(lines) if x.get("ask", [""])[0] == "merge")
        return lines[:at] + lines[-1:]

    rewrite(path, drop)
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "different" and "New effect" in row["detail"]


def test_changed_outcome_is_a_difference(merged, capsys):
    path = merging(merged)
    rewrite(path, lambda lines: lines[:-1] + [{"end": {"ok": "other"}}])
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "different" and "Outcome" in row["detail"]


@pytest.mark.parametrize("kept", ["ask", "reply"])
def test_interrupted_recording_is_incomplete(merged, capsys, kept):
    path = merging(merged)

    def cut(lines):
        at = next(i for i, x in enumerate(lines) if x.get("ask", [""])[0] == "merge")
        return lines[: at + (1 if kept == "ask" else 2)]

    rewrite(path, cut)
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "incomplete"


def test_recording_without_outcome_is_incomplete(merged, capsys):
    rewrite(merged[0], lambda lines: lines[:-1])
    code, (row,) = outcome(capsys, merged[0])
    assert code == 1 and "no outcome" in row["detail"]


def test_read_outside_the_recording_is_incomplete(merged, capsys):
    path = merging(merged)
    rewrite(path, lambda lines: lines[:1] + lines[-1:])
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "incomplete" and "reply" in row["detail"]


def test_lost_reply_is_recorded(tmp_path, capsys):
    api = Fake()
    queue = Queue(":memory:")
    with closing(queue.db):
        verified(queue, api)
        merge = api.merge

        def timeout(*args):
            merge(*args)
            raise Retry("Lost response")

        api.merge = timeout
        api.journal = Journal(tmp_path, 1 << 20)
        queue.tick(api)
    (path,) = tmp_path.iterdir()
    assert "Lost response" in path.read_text()
    assert outcome(capsys, path)[0] == 0
    assert len(api.puts) == 1


def test_damaged_recording_is_incomplete(merged, tmp_path, capsys):
    bad = []
    head = '{"trace": 1, "service": "mergeval"'
    for n, text in enumerate(
        ["", '{"trace": 1', '{"trace": 2}\n', "null\n", head + "}\n"]
    ):
        bad.append(tmp_path / str(n))
        bad[-1].write_text(text)
    code, rows = outcome(capsys, *bad, merged[0])
    assert code == 1
    assert [row["result"] for row in rows] == ["incomplete"] * 5 + ["same"]


@pytest.mark.parametrize("action", ["digest", "read", "merge"])
def test_gap_is_incomplete_even_with_an_outcome(merged, capsys, action):
    path = merging(merged)

    def drop(lines):
        at = next(i for i, x in enumerate(lines) if x.get("ask", [""])[0] == action)
        return lines[: at + 1] + lines[at + 2 :]

    rewrite(path, drop)
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["detail"] == "Recording has a gap"


@pytest.mark.parametrize("line", [None, {"reply": None}, {"reply": {}}, {"ask": []}])
def test_malformed_line_is_incomplete(merged, capsys, line):
    path = merging(merged)
    at = 1 if line and "ask" in line else 2
    rewrite(path, lambda lines: lines[:at] + [line] + lines[at + 1 :])
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "incomplete"


@pytest.mark.parametrize("end", [None, {}, {"ok": None, "error": "x"}, {"error": 1}])
def test_malformed_outcome_is_incomplete(merged, capsys, end):
    rewrite(merged[0], lambda lines: lines[:-1] + [{"end": end}])
    code, (row,) = outcome(capsys, merged[0])
    assert code == 1 and row["detail"] == "Recording has no outcome"


def test_lost_engine_never_counts_as_a_decision(merged, tmp_path, monkeypatch, capsys):
    engine = tmp_path / "engine"
    engine.write_text("#!/bin/sh\nread line\n")
    engine.chmod(0o700)
    with pytest.raises(SystemExit):
        service.main(["replay", "--engine", str(engine), str(merged[0])])
    (row,) = json.loads(capsys.readouterr().out)
    assert row["result"] == "incomplete" and "did not finish" in row["detail"]
    api = Fake()
    api.journal = Journal(tmp_path / "lost", 1 << 20)
    monkeypatch.setattr("mergeval.engine.executable", lambda: (engine, None))
    with pytest.raises(Stop, match="stopped"):
        invoke("snapshot", api, number=1, head=HEAD)
    (path,) = (tmp_path / "lost").iterdir()
    assert '"end"' not in path.read_text()


def test_types_matter(merged, capsys):
    path = merging(merged)

    def retype(lines):
        for line in lines:
            if line.get("ask", [""])[0] == "merge":
                line["ask"][1][0] = True
        return lines

    rewrite(path, retype)
    code, (row,) = outcome(capsys, path)
    assert code == 1 and row["result"] == "different"


def test_replayed_engine_has_no_network(merged, tmp_path):
    engine = tmp_path / "engine"
    seen = tmp_path / "seen"
    engine.write_text("#!/bin/sh\nread line\ncat /proc/net/dev >&2\nexit 1\n")
    engine.chmod(0o700)
    with seen.open("w") as stream:
        command = [*JAIL, engine]
        subprocess.run(command, input=b"{}\n", stderr=stream, check=False)
    devices = [x.split(":")[0].strip() for x in seen.read_text().splitlines()[2:]]
    assert devices == ["lo"]


def test_replay_needs_its_sandbox(merged, monkeypatch):
    monkeypatch.setattr("mergeval.journal.JAIL", ("/bin/false",))
    with pytest.raises(subprocess.CalledProcessError):
        service.main(["replay", str(merged[0])])


def test_one_recording_never_passes_the_limit(tmp_path, caplog):
    journal = Journal(tmp_path, 300)
    with journal.trace({"op": "tick"}) as note:
        for _ in range(9):
            note(ask=["read", ["x" * 40]])
        note(end={"ok": None})
    (path,) = tmp_path.iterdir()
    assert path.stat().st_size <= 300 and "end" not in path.read_text()
    assert "Journal unavailable" in caplog.text


def test_journal_drops_the_oldest(tmp_path):
    journal = Journal(tmp_path, 400)
    for n in range(4):
        with journal.trace({"op": "tick", "n": n, "text": "x" * 60}) as note:
            note(end={"ok": None})
    kept = [json.loads(p.read_text().splitlines()[0]) for p in tmp_path.iterdir()]
    assert sorted(row["request"]["n"] for row in kept)[-1] == 3
    assert 0 not in {row["request"]["n"] for row in kept}


def test_unavailable_journal_never_stops_the_queue(tmp_path, caplog):
    blocked = tmp_path / "file"
    blocked.touch()
    api = Fake()
    api.journal = Journal(blocked / "journal", 1 << 20)
    queue = Queue(":memory:")
    with closing(queue.db):
        enqueue(queue, api)
        queue.tick(api)
        assert result(queue, api)["state"] == "testing"
    assert "Journal unavailable" in caplog.text


def test_full_disk_never_stops_the_queue(tmp_path, caplog, monkeypatch):
    api = Fake()
    api.journal = Journal(tmp_path, 1 << 20)
    monkeypatch.setattr(api.journal, "create", lambda op: Path("/dev/full"))
    queue = Queue(":memory:")
    with closing(queue.db):
        enqueue(queue, api)
        assert result(queue, api)["state"] == "queued"
    assert "Journal unavailable" in caplog.text


@pytest.mark.parametrize("size", [-1, True, "1", 65537])
def test_journal_size(size):
    config = dict(app=1, lanes=[vars(policy())], allowed_owners=["Arzaroth"])
    with pytest.raises(Stop, match="journal"):
        service.policies(config | {"journal_mib": size})
