# DEC-20270102-6fb4e8 Replayable events

**Kind** Rule

**Status** active

**Who** The owner approved the coordinated cutover. The maintainers chose what to record.

**When** 2027-01-02

**What** Mergeval can keep a journal of every decision: the request, each question the engine asked, each reply and the outcome. `mvq replay` gives the recorded replies to an engine and compares its writes and outcome. The journal is off by default and limited in size. A journal failure never stops a merge or changes it.

**Why** The cutover has to compare the old and new versions on the same input. Live GitHub state changes between two runs, so only recorded replies make the comparison fair.

**Where** `apps/mergeval/mergeval/journal.py`, `apps/mergeval/mergeval/engine.py`, `apps/mergeval/mergeval/service.py` and `apps/mergeval/mergeval/github.py`.

**Tests** `apps/mergeval/tests/test_journal.py` records a dry run and a merge, replays them and requires a different result for changed evidence, writes and outcomes. An interrupted recording is incomplete, never the same. It also covers a full disk.

**Evidence** An engine built from the frozen Mergeval source repeated all nine recorded decisions of the test merge, because both versions use the same protocol.

**Revisit** When M3 replaces the Python adapter, which has to write the same format. Also when sOCRates gets its journal.
