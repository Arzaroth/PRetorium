# DEC-20270102-6fb4e8 Replayable events

**Kind** Rule

**Status** active

**Who** The owner approved the coordinated cutover. The maintainers chose what to record.

**When** 2027-01-02

**What** Mergeval and sOCRates can each keep a journal of their input, every question and reply, and the outcome. A replay gives the recorded replies to a chosen build and compares its writes and outcome. The journals are off by default and limited in size. A journal failure never stops a merge or a review, and never changes one.

**Why** The cutover has to compare the old and new versions on the same input. Live GitHub state changes between two runs, so only recorded replies make the comparison fair.

**Where** `apps/mergeval/mergeval/journal.py`, `apps/mergeval/mergeval/engine.py`, `apps/mergeval/mergeval/service.py`, `apps/mergeval/mergeval/github.py`, `apps/socrates/src/journal.blood`, `apps/socrates/src/io.blood`, `apps/socrates/src/comparison.blood`, `apps/socrates/src/controller.blood`, `apps/socrates/testkit/replay.blood`, `apps/socrates/tests/replay`, `apps/socrates/tests/sandbox` and `apps/socrates/check`.

**Tests** `apps/mergeval/tests/test_journal.py` records a dry run and a merge, replays them and requires a different result for changed evidence, writes and outcomes. `apps/socrates/tests/run` replays every scan of `apps/socrates/testkit/integration.blood`, and `apps/socrates/testkit/replay_tests.blood` checks the verdicts. A damaged, interrupted or incomplete recording is never the same. The replayed program has no network access.

**Evidence** Builds of both frozen sources replayed recordings of the new versions. The Mergeval engine repeated all nine decisions of the test merge. sOCRates repeated 21 of 48 scans exactly. The other 27 have different report or request text, or show the new free empty review.

**Revisit** When M3 replaces the Python adapter, which has to write the same format. Also if a comparison needs a part of the system outside these recordings.
