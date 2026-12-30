# Roadmap

Work in delivery order. [TODO](TODO.md) contains the next changes. The [migration runbook](brain/migration.md) defines what can move, how to prove parity and when to turn back. Each milestone needs evidence before its box is checked.

## M0 - Agree on evidence

- [x] Record the [three components](brain/architecture/platform.md), [decisions](brain/decisions/README.md) and source revisions.
- [ ] Reproduce the review heading mismatch. Agree on positive and negative fixtures across the producer, both readers and the merge gate.
- [ ] Accept both legitimate formats in the readers. Prove a forged or stale result still blocks a merge.
- [ ] Resolve source rights, import history, component paths and release identifiers before importing code.

## M1 - Establish the Blood workspace

- [ ] Build and test one component at a time from a clean checkout. Use one root baseline and isolated packaging, configuration and release jobs.
- [ ] Import sOCRates with its tests and separate worker and publisher roles. Compare reports offline against the pinned source.
- [ ] Import Mergeval with its existing adapter and recovery tests. Replay the same events into an isolated state copy. Require identical eligibility and intended writes.
- [ ] Share only proven contracts. Keep the two applications independently releasable at every step.

## M2 - Make Gitruvius useful without write access

- [ ] Compare one repository at an explicit revision against a trusted baseline. Explain file, tool pin and workflow differences.
- [ ] Compare the same repository set and revisions as the current weekly audit. Account for every difference before switching schedules.
- [ ] Extract the deterministic checks used by skills incrementally. Keep existing consumers working throughout.

## M3 - Switch ownership one component at a time

- [ ] Rehearse restore and compare read-only runs. Switch the audit schedule, review publisher and merge coordinator separately, in that order. Record the operator and rollback result privately.
- [ ] Confirm the old writers are idle and each new writer has reconciled its state. Keep the previous builds and sources recoverable.
- [ ] Redirect contributors only after the switch. Retain issue, release and commit history.

## M4 - Retire compatibility code

- [ ] Replace the Mergeval adapter boundary by boundary after parity tests pass.
- [ ] Retire copied checks only after downstream consumers can run the pinned replacement offline. Remove the old reader only after its evidence has expired.

## Later

Consider explicit repair PRs, expiring exceptions, rollout cohorts, release verification and rollback reports. Reuse Vue components if the dashboards grow common views. Decide each expansion from observed maintenance costs.

## Not planned

A single privileged GitHub App, machine provisioning, an embedded public inventory, a new Python distribution, an unrelated Lua rewrite or an automatic merge policy change.
