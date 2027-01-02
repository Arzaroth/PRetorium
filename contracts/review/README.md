# Review evidence fixtures

These synthetic cases define when a hosted review counts and what it costs.
Write the expected result from the [review matrix](../../brain/migration.md#m0---freeze-and-capture),
never from what a reader returns.

| File | Contents |
| --- | --- |
| [evidence.json](evidence.json) | Statuses and comments on a PR, the executions behind them and the expected reading. Every case runs under both published reviewer names. |
| [attempts.json](attempts.json) | Earlier results on a PR and what the next request may run. |
| [sources.json](sources.json) | The frozen revisions of the two readers and the publisher. |
| [observed.json](observed.json) | What those revisions did. Written by the replay, never by hand. |
| [differences.json](differences.json) | Each disagreement with the expected result, its cause and the intended change. |

In a case, `executions` is the true history. `recognized` asks whether the
evidence is genuine, current and complete. `eligible` asks whether it
satisfies the review requirement once every other merge gate has passed.
Findings do not change either answer. Open discussions, consent and CI are
separate gates. `attempts_used` counts model executions, including failures.
A case with `producer` set to `workspace` holds text that only the publisher in this
repository writes. Values such as `$HEAD` resolve from the `values` table. Statuses are
listed newest first, as GitHub returns them.

Run `mise run replay` to fetch the frozen revisions into a temporary directory
and repeat the comparison. It needs public network access and no credentials.
The readers receive recorded forge responses. The publisher also has to
reproduce the report text in the fixtures exactly. The same run covers the
[operator cases](../operations/README.md). Add `--write` to record a
change in observed.json, then explain any new difference.

## The record

The last line of a report is a comment for programs.

```html
<!-- ocr-record-v1 {"version":1,"forge":"github.com","repository":1,"pull":1,"head":"…","ranges":[["…","…"]],"attempt":1,"files":3,"excluded":1,"findings":0} -->
```

`repository` is the forge's stable ID. `ranges` lists what the reviews of this PR cover, from
the first merge base to the head. Each range starts where the previous one ends. `attempt` is the number of
attempts used, or 0 if this report used none. Forge, repository, PR and attempt identify
an execution, so a replayed event cannot count twice. The record repeats facts. Its author and
the commit status authenticate it. A reader refuses a version it does not know. It still accepts a report without a
record, as the live service writes them.

## The shared reader

[libs/review](../../libs/review/reader.blood) reads the whole report and answers with a
full review, a delta or the reason for rejection. It compares the report with
the commit status and performs no network access. A delta only names the
commit it starts from. The caller has to fetch that commit's statuses and ask
`published` whether they show a full review. If the answer has an `origin`, the
caller also has to check that the PR contains nothing older. Mergeval and `gitruvius review evidence` do all three.
[One test](../../tests/contracts/test_reader.py) gives every case to the reader and
[another](../../apps/mergeval/tests/system/test_reviews.py) sends them through Mergeval's merge gate.
[One more](../../apps/gitruvius/tests/test_evidence.py) gives them to `gitruvius review evidence`.
[The last](../../tests/contracts/test_producer.py) checks that the sOCRates in this repository
writes the reports they expect.

## Old and new versions

| Report | Reader | Result |
| --- | --- | --- |
| Live publisher | Shared reader | Accepted. The replay proves that the fixtures match the live report text. |
| This repository | Live skills reader | Accepted for reviews with files. It ignores the record. |
| This repository | Live Mergeval | Blocked, like every report under the current name. |

The [recorded differences](differences.json) list every case where an old reader is wrong.
The new Mergeval reads the reports of both publishers, so switch it first.

## Limits

- The replay calls the publisher's reservation, planning and report code.
  [The probe](../../tests/contracts/probe.blood) repeats the ledger writes around
  them because the original needs a live forge.
- A report without a record names no owner, forge or base. It cannot be told apart
  from one of a namesake repository. If its PR moves to another base, it keeps counting for
  the same head. Mergeval accepts both until the cutover.
- After a retarget sOCRates waits for a new commit before it reviews again.
