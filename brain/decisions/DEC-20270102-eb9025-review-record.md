# DEC-20270102-eb9025 End a review report with a record of its range

**Kind** ADR

**Status** active

**Who** The owner approved the evidence record in M1. The maintainers chose its fields and where it lives.

**When** 2027-01-02

**What** End every hosted report with one hidden, versioned line for programs. It names the forge, the stable repository ID, the PR, the head, every reviewed range since the first merge base, the attempt and the counts. The shared reader compares it with the report and the subject. Mergeval refuses a review if the PR now contains commits below the first range. sOCRates then uses a remaining attempt for a full review instead of a delta. It does the same when an older ledger cannot tell where the first review started. Accept a report without a record until the cutover.

**Why** A comment could not show which base a review started from. A PR reviewed against another branch kept its approval after moving to the default branch, with commits nobody had reviewed. The name alone could not tell two repositories apart.

**Where** `apps/socrates/src/report.blood`, `apps/socrates/src/policy.blood`, `apps/socrates/src/controller.blood`, `apps/socrates/src/worker.blood`, `apps/socrates/src/github.blood`, `libs/review/reader.blood` `apps/mergeval/engine/review.blood` and `apps/mergeval/engine/integration.blood`.

**Tests** The record cases in `contracts/review/evidence.json` run through `tests/contracts/test_reader.py` with `tests/contracts/reader/main.blood`, `tests/contracts/test_producer.py` and `apps/mergeval/tests/system/test_reviews.py`. `apps/socrates/src/policy_tests.blood` joins the ranges. `apps/socrates/testkit/integration.blood` and `apps/socrates/testkit/fixture.blood` cover the published record, the ledger and the full review after a retarget. `tests/contracts/replay.py` writes `contracts/review/observed.json`, explained in `contracts/review/differences.json`.

**Evidence** The frozen readers ignore the line, so both generations can read a new report. The replay shows that they also accept every contradiction in it.

**Revisit** At the cutover, when reports without a record can be refused. Also when a second forge publishes reviews or a field needs a new meaning, which requires version 2.

**Alternatives** Store records in a separate service, which adds something to run and authenticate. Use a commit status, which is limited to 140 characters. Trust GitHub to dismiss reviews on a retarget, which does not cover comments.

**Consequences** The record proves nothing alone. Its author and the commit status authenticate it. A squash merge of the lower PR in a stack blocks the upper PR until a new full review, because its own branch still holds the original commits. Mergeval makes one or two more read requests per check.
