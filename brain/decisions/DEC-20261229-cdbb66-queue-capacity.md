# DEC-20261229-cdbb66 Queue capacity

**Kind** ADR

**Status** active

**Who** The user requested six safeguards before expansion. The agent chose resource limits, timing and a one-PR lookahead.

**When** 2026-12-29

**What** Share API budgets per installation. Authenticate optional wakeups, reconcile on a timer and reserve integration slots across repositories. Separate waiting time from the two-hour execution clock. Run disposable speculative tests only as early feedback. Monitor progress and rehearse offline recovery.

**Why** Head-only merge preconditions cannot promote a predicted parent. Preserve the exact CI, approval, feedback and recovery rules while bounding shared work.

**Where** `apps/mergeval/src/**`, `apps/mergeval/engine/**`

**Tests** `apps/mergeval/tests/system/test_queue.py`, `apps/mergeval/tests/system/test_limits.py`, `apps/mergeval/engine/**`

**Evidence** User request before expansion and [GitHub merge preconditions](https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request).

**Revisit** Before admitting another owner, using shared runner pools, or sharing test results across commits.

**Alternatives** Unbounded speculation competes with authoritative CI. Multiple active coordinators require external fencing.

**Consequences** The host remains a single writer. A failed preview cannot reject a PR or authorize a merge. New deployments require a drained queue, backup and dry verification.
