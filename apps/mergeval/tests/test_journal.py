import json
from contextlib import closing

import pytest

from mergeval import service
from mergeval.engine import Stop
from mergeval.journal import Journal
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


def test_only_mergeval_traces(tmp_path):
    path = tmp_path / "trace"
    path.write_text('{"trace": 2, "service": "mergeval"}\n')
    with pytest.raises(ValueError, match="trace"):
        service.main(["replay", str(path)])


def test_journal_drops_the_oldest(tmp_path):
    journal = Journal(tmp_path, 250)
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
    monkeypatch.setattr(api.journal, "create", lambda op: open("/dev/full", "a"))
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
