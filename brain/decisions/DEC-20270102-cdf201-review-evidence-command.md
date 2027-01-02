# DEC-20270102-cdf201 Review evidence command

**Kind** Rule

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the copy and the exit statuses.

**When** 2027-01-02

**What** Add `review evidence`. It judges the hosted review of a PR's head with the shared reader and follows the same three steps as Mergeval: the report, the review before a follow-up, and the merge base. Gitruvius holds a byte-identical copy of the reader.

**Why** The frozen helper reads the report with its own rules. It misses the current report name and accepts truncated, quoted and contradictory reports. An agent and Mergeval must agree on whether a PR is reviewed. Gitruvius is outside the Blood workspace, and Blood refuses a path to a package outside it. Inside the workspace, every build of another program would fetch Gitruvius's packages.

**Where** `apps/gitruvius/src/evidence.blood`, `apps/gitruvius/src/reader.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_evidence.py` sends every review fixture through the command under both published names. It fails if the copy differs from `libs/review/reader.blood`.

**Evidence** On 57 of 60 public PRs the command and the frozen helper agree. The other three are follow-ups without a reviewable file, which count since [DEC-20270102-fd0cba](DEC-20270102-fd0cba-empty-review.md).

**Revisit** When Gitruvius joins the Blood workspace or Blood accepts a package from outside it. Then the copy goes away.
