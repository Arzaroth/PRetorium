# Roadmap

The [vision](VISION.md) describes the intended experience. [Next changes](TODO.md)
lists the immediate acceptance checks. Use the [migration runbook](brain/migration.md)
for the source ledger, parity cases, cutover sequence and rollback.

## M0 - Freeze and capture

- [x] Record the engineering direction, the three [program boundaries](brain/architecture/platform.md) and the [coordinated cutover decision](brain/decisions/DEC-20261231-f0a0a4-coordinated-cutover.md).
- [ ] Confirm frozen revisions and inventory consumers, external references, tool contracts, permissions and baseline variants. Resolve source and artwork rights and rehearse history preservation.
- [ ] Capture review fixtures, expected authorization decisions and sanitized examples of agent friction, missed defects and false alarms. Reproduce the heading mismatch and the full review on the last attempt.

## M1 - Establish the Blood workspace

- [ ] Build each program from a clean checkout through one root toolchain and CI. Import the engines, adapters, dashboards and tests in independently reviewable parts.
- [ ] Implement the review compatibility fix inside PRetorium. Exercise producer, readers and merge gate against the same independently labelled fixtures.
- [ ] Record candidate identity, evidence provenance, reviewed ranges and replayable events. Verify isolated packaging and compatible combinations of independently versioned programs.

## M2 - Complete Gitruvius

- [ ] Cover all [18 helper responsibilities](brain/languages.md#helper-inventory), baseline assets and associated regression tests. Compare GitHub and GitLab behavior with the frozen implementations.
- [ ] Give callers structured answers about required work, missing evidence and next permitted actions. Prove that observation cannot mutate a repository and unauthorized operations fail.
- [ ] Produce the same audit classifications for a fixed private inventory. Exercise clean installation and offline use on disposable consumers.

## M3 - Complete the Blood implementation

- [ ] Replace the Mergeval adapter with tested system interfaces. Demonstrate equivalent persistence, authentication, credential isolation and recovery under deterministic failure schedules.
- [ ] Verify a clean build and operation of all three programs without production Python. Qualify proposed checkers against trusted references, including the [missing-test case](brain/architecture/platform.md#how-pretorium-checks-itself).

## M4 - Rehearse the complete cutover

- [ ] Prepare artifacts, state transfers, the skills cleanup and every consumer change. Test against disposable copies. Rehearse rollback, including a partially completed rollout.
- [ ] Record baseline human effort, false blocks, escaped defects, latency and verification cost where observable. Mark gaps as unknown. Validate historical exports and independence from legacy URLs.

## M5 - Coordinated cutover

- [ ] Execute the [approved sequence](brain/migration.md#m5---coordinated-cutover) in one window. Verify each writer, the private audit, installed skills and all downstream baselines.
- [ ] Prove recovery and retain evaluation evidence. Remove obsolete implementations and request explicit deletion authorization only after all retirement checks pass.

## Beyond migration

These product milestones describe work to evaluate. Their order can change with
measured results. None is a prerequisite for M5.

### M6 - Enforce delivery rules

- [ ] Automate candidate submission, review budgets, slot allocation, evidence freshness and zero-work detection. Remove redundant procedure from skills once invalid actions are reliably refused.
- [ ] Demonstrate the [agent workflow](brain/architecture/agents.md) with a human and different harnesses using the same operations.

### M7 - Detect defects earlier

- [ ] Expand mutation, property and replay tests. Investigate formal proofs for consent invalidation and recovery without duplicate writes.
- [ ] Compare interleaved timing and memory measurements against known regressions and noise. Evaluate blocking thresholds per workload.

### M8 - Evaluate independent engineering

- [ ] Test blinded review and isolated reproductions. Compare independent builders and reviewers against one of each at equal total cost, by risk class.

### M9 - Evaluate and improve the rules

- [ ] Build a [held-out corpus](brain/architecture/evaluations.md) of verified defects, meaningful surviving mutations, false alarms and valid changes. Run blinded skill comparisons, remove one rule at a time and measure its contribution.
- [ ] Track human minutes, cost, misses, false blocks and recurrence over comparable work. Keep mandatory safety rules independent of experimental scores.

### M10 - Scale integration if the queue limits throughput

- [ ] Compare small adaptive batches and failure isolation with individual runs. Keep sensitive changes solo. Revalidate after splitting and measure the cost of speculation.
- [ ] Research publication of the exact tested commit without a PR. Require a separate decision on consent, branch protection, atomic target updates and recovery before changing the approved merge path.

## Outside the scope

A single privileged App, machine provisioning, public operational inventory,
a built-in agent orchestrator and automatic changes to merge policy.
