# DEC-20270102-dc22b6 Read a hosted review in one shared library

**Kind** ADR

**Status** active

**Who** The owner approved the M1 compatibility fix. The maintainers chose the library boundary.

**When** 2027-01-02

**What** Decode a published review in one Blood library that compares the whole report with its commit status and returns a full review, a delta or a reason for rejection. Let the caller fetch the evidence. Accept a delta only when the commit it starts from belongs to the PR and its own status shows a full review.

**Why** The merge gate looked for the old heading anywhere in the comment. It blocked genuine reports under the new name and accepted truncated, contradictory and quoted ones under the old. Gitruvius will need the same answer, and two parsers would drift apart again.

**Where** `libs/review/reader.blood`, `libs/review/package.blood`, `workspace.blood`, `apps/mergeval/engine/review.blood`, `apps/mergeval/engine/package.blood` and `.repo/scenario.py`.

**Tests** `tests/contracts/test_reader.py` and its driver `tests/contracts/reader/main.blood`, declared in `tests/contracts/reader/package.blood`, run every labelled case, damaged reports and weak ancestors with a 98% line floor. `apps/mergeval/tests/test_hosted.py` sends the same cases through the merge gate. `apps/mergeval/tests/test_github.py` uses a complete report. `tests/contracts/test_comparison.py` checks that a library change measures Mergeval.

**Evidence** `contracts/review/differences.json` lists what the frozen gate got wrong. The new gate agrees with every label under both names.

**Revisit** When the versioned evidence record replaces the comment, Gitruvius adopts the reader or the publisher changes its report text.

**Alternatives** Add the new heading to the existing search, which extends the false approvals to current reports. Keep a parser in each program.

**Consequences** Any change to the published report text needs a matching reader change first. A PR whose first reviewed commit is beyond the first 100 commits is refused. The frozen service keeps its old reader until the cutover.
