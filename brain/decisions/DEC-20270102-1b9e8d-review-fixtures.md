# DEC-20270102-1b9e8d Judge review readers against independent labels

**Kind** ADR

**Status** active

**Who** The owner approved the freeze and the start of M0. The maintainers chose the fixture format, the replay and the intended differences.

**When** 2027-01-02

**What** Keep one corpus of synthetic review evidence with hand-written expected results. Replay it through the pinned publisher and both readers without copying their source. Explain every disagreement. In M1 read the complete report and its status instead of adding the new heading to the existing search. Spend no attempt when a review selects no files.

**Why** Labels taken from a reader would repeat its mistakes. The frozen merge check blocks genuine reports with the current heading. Under the old heading it accepts truncated, contradictory and quoted ones. Changing only the heading would extend those false approvals to current reports.

**Where** `contracts/review/evidence.json`, `contracts/review/attempts.json`, `contracts/review/sources.json`, `contracts/review/observed.json`, `contracts/review/differences.json`, `tests/contracts/review.py`, `tests/contracts/replay.py`, `tests/contracts/probe.blood` and `mise-tasks/replay`.

**Tests** `tests/contracts/test_review.py` checks the labels against the execution record, requires a replayed result for every case and rejects unexplained or obsolete differences. `mise-tasks/replay` compares the recorded results with the frozen programs.

**Evidence** `contracts/review/observed.json` records the results at the revisions in `contracts/review/sources.json`. `brain/migration.md` has the required matrix.

**Revisit** When the versioned evidence record replaces the comment format, the attempt limit changes or a frozen source moves.

**Alternatives** Copy the upstream tests, which use the old heading and share the reader's assumptions. Fix the heading first and add cases later.

**Consequences** A reader change in M1 has to pass both names and every negative case. The replay needs network access and the pinned compiler, so CI checks the recorded results and an operator runs the replay until the workspace builds the programs itself.
