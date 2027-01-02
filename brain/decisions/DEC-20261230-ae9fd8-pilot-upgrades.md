# DEC-20261230-ae9fd8 Pilot upgrades

**Kind** Rule

**Status** active

**Who** The operator upgrading the existing pilot.

**When** 2026-12-30

**What** Compare every job and dispatch permit on drained queues with the same columns before admitting new work. Ignore transient heartbeats. Keep a separate check for the first Blood migration.

**Why** Completed runs leave permits behind. An empty permit table is expected only on the first migration. Later upgrades must preserve dispatch history, review counts and verification evidence.

**Where** `apps/mergeval/.repo/verify_upgrade.py`, `apps/mergeval/OPERATIONS.md`

**Tests** `apps/mergeval/tests/test_recovery.py`

**Evidence** The offline restore clears heartbeats. The recovery tests compare both directions and reject an outstanding permit, an active job or a change to stored evidence.

**Revisit** When changing the queue schema or persisting additional authorization data.
