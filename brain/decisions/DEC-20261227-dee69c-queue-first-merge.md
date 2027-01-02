# DEC-20261227-dee69c Route master merges through Mergeval

**Kind** ADR

**Status** active

**Who** The owner authorized the first live pilot on Arzaroth/Mergeval. Codex selected this operating procedure as the first change.

**When** 2026-12-27

**What** Require an authorized operator to enqueue an explicitly reviewed head for master. All writers use the same queue. Other repositories require separate verification and approval.

**Why** GitHub can check the PR head but cannot reserve the target during a merge. Competing writes can invalidate the tested tree.

**Where** `apps/mergeval/OPERATIONS.md`

**Tests** `apps/mergeval/tests/test_queue.py#test_live_activation_requires_new_consent_and_an_independent_run`, `apps/mergeval/tests/fake.py#start_next_run`, `apps/mergeval/tests/test_dry_run.py`

**Evidence** [Pilot PR](https://github.com/Arzaroth/Mergeval/pull/2) and its [verified integration](https://github.com/Arzaroth/Mergeval/actions/runs/52166718311).

**Revisit** Before expanding to another repository or introducing another writer.

**Alternatives** GitHub branch rules would need separate authorization.

**Consequences** Queue availability gates delivery. An uncertain write requires reconciliation before the next PR. Manual writers can still bypass this operating procedure.
