# DEC-20261231-efc5fa Autonomous work

**Kind** ADR

**Status** active

**Who** The owner requested paired demonstrations, checks for drift over long tasks and enough quota for urgent work. The maintainers proposed the division of responsibilities.

**When** 2026-12-31

**What** Preserve the agreed outcome and comparison baseline across PRs. Verify the combined behavior against both. Expose quota constraints to callers so they can pace autonomous work while preserving a reserve for the operator.

**Why** A builder can change the implementation and its tests together. A fresh reviewer needs an independent reference. Even correct background work can consume a shared weekly allowance before an urgent request arrives.

**Where** `brain/architecture/agents.md`, `brain/architecture/acceptance.md`, `brain/architecture/evaluations.md` and `ROADMAP.md`.

**Tests** Rehearse a weakened assertion, an approved change of intent and concurrent requests for the last available background allowance in `brain/architecture/agents.md`. Compare matched builds and reject misleading comparisons as described in `brain/architecture/acceptance.md`. These are planned trials.

**Evidence** The owner already compares recordings before and after a change. The task recap decision DEC-20261231-3d45d5 leaves the choice of baseline implicit. DEC-20261231-229250 keeps coordination with the caller.

**Revisit** Before adopting a shared quota service, granting access to provider accounts or allowing a task amendment to change a mandatory repository check.

**Alternatives** Rely on each conversation to retain the plan and estimate remaining capacity. Concurrent callers can lose decisions and spend the same allowance twice.

**Consequences** Callers keep their own planning formats and schedulers. Only a system that controls spending can enforce a reserve. Task approval never grants merge or release permission.
