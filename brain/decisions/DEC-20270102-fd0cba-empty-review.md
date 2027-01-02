# DEC-20270102-fd0cba Spend nothing on a review without files

**Kind** Rule

**Status** active

**Who** The owner approved the M1 correction. The maintainers chose how an empty follow-up counts.

**When** 2027-01-02

**What** When no file in the range can be reviewed, give the attempt back, record no reviewed commit and say so in the report. Do not check the same head and base again. The next commit gets what it would have got before: a full review, or a delta from the last reviewed commit. Accept an empty follow-up as merge evidence when it starts from a full review of the same PR. Never accept an empty first review.

**Why** The live publisher counts an empty selection as a review. A PR that starts with documentation loses its full review and gets only a delta. A documentation commit after a review used the last attempt and left no evidence the merge gate could accept.

**Where** `apps/socrates/src/controller.blood`, `apps/socrates/src/policy.blood`, `apps/socrates/src/report.blood`, `apps/socrates/src/dashboard.blood`, `libs/review/reader.blood`, and the empty cases in `contracts/review/evidence.json` with their `contracts/review/differences.json`.

**Tests** `apps/socrates/src/policy_tests.blood` covers the next step. `apps/socrates/testkit/integration.blood` checks the ledger, report and dashboard after an empty first review and an empty follow-up. `tests/contracts/test_producer.py` compares the report text of this repository with the fixtures. `tests/contracts/test_reader.py` rejects damaged empty reports. `tests/contracts/test_review.py` ties an empty follow-up to a full review. `tests/contracts/replay.py` runs the frozen programs on the new cases and writes `contracts/review/observed.json`.

**Evidence** The replay records that the frozen publisher spends the attempt and both frozen readers refuse the empty follow-up.

**Revisit** When the evidence record states the reviewed range, or if a file type excluded from review can change behaviour.
