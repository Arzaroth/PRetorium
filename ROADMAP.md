# Roadmap

The [vision](VISION.md) describes the intended experience. [Next changes](TODO.md)
lists the immediate acceptance checks. Use the [migration runbook](brain/migration.md)
for the source ledger, parity cases, cutover sequence and rollback.

## M0 - Freeze and capture

- [x] Record the engineering direction, the four [program boundaries](brain/architecture/platform.md) and the [coordinated cutover decision](brain/decisions/DEC-20261231-f0a0a4-coordinated-cutover.md).
- [x] Define TarsCI's [verification contract](brain/architecture/verification.md) and its [fixtures](contracts/verification/README.md). Specify workload inputs, executor trust, observed work and invalidation independently of candidate identity and consent.
- [x] Confirm the [frozen revisions](brain/migration.md#source-ledger).
- [x] Resolve source and artwork rights. Rehearse [history preservation](brain/migration.md#m1---import-in-reviewable-parts).
- [x] Define the [operator commands, permissions and baseline format](contracts/operations/README.md).
- [x] Inventory consumers, external references and baseline variants privately. Repeat it at M4.
- [x] Capture [review fixtures](contracts/review/README.md) and expected authorization decisions. Reproduce the heading mismatch and the full review on the last attempt.
- [x] Capture sanitized examples of [agent friction, missed defects and false alarms](contracts/evaluation/README.md).

## M1 - Establish the Blood workspace

- [ ] Build each program from a clean checkout through one root toolchain and CI. Import the engines, adapters, dashboards and tests in independently reviewable parts.
- [ ] Establish TarsCI in the workspace with its own packaging and shared fixtures. Check producer and consumer compatibility before wiring it into Gitruvius.
- [ ] Implement the review compatibility fix inside PRetorium. Exercise producer, readers and merge gate against the same independently labelled fixtures.
- [ ] Record candidate identity, evidence provenance, reviewed ranges and replayable events. Verify isolated packaging and compatible combinations of independently versioned programs.

## M2 - Complete Gitruvius and TarsCI parity

- [ ] Cover all [18 helper responsibilities](brain/languages.md#helper-inventory), baseline assets and associated regression tests. Compare GitHub and GitLab behavior with the frozen implementations.
- [ ] Preserve Gitruvius commands while TarsCI runs comparisons and scans. Prove offline parity, including refusal of missing or incompatible results.
- [ ] Give callers structured answers about required work, missing evidence and next permitted actions. Prove that observation cannot mutate a repository and unauthorized operations fail.
- [ ] Produce the same audit classifications for a fixed private inventory. Exercise clean installation and offline use on disposable consumers.

## M3 - Complete the Blood implementation

- [ ] Replace the Mergeval adapter with tested system interfaces. Demonstrate equivalent persistence, authentication, credential isolation and recovery under deterministic failure schedules.
- [ ] Verify all four programs build cleanly, work with existing CI and run without production Python. Qualify proposed checkers against trusted references, including the [missing-test case](brain/architecture/platform.md#how-pretorium-checks-itself).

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

- [ ] Have TarsCI explain what must run, where and why. Run the same workload locally and remotely. Distinguish trusted execution from author feedback. Compare proposed [result reuse](brain/architecture/verification.md#reuse-a-result) with fresh runs before allowing it to count.
- [ ] Automate candidate submission, review budgets, slot allocation, evidence freshness and zero-work detection. Remove redundant procedure from skills once invalid actions are reliably refused.
- [ ] Demonstrate the [agent workflow](brain/architecture/agents.md) with a human and different harnesses using the same operations.
- [ ] Exercise repository protections in disposable copies with representative identities. Prove a builder cannot publish a trusted review, relax its own checks, write the protected branch or publish a release.
- [ ] Evaluate narrowly delegated merge authority offline. Let reviewers require more scrutiny. Preserve every mandatory check and explicit operator consent for each head until a separate decision changes that rule.

#### Let long tasks run without losing intent or exhausting quota

- [ ] [Preserve the agreed outcome](brain/architecture/agents.md#preserve-intent-across-prs), excluded work, decisions and acceptance cases across PRs and agent restarts. Show what changed since the operator last looked, what needs a decision and which work can continue independently.
- [ ] Give callers a [quota check](brain/architecture/agents.md#keep-capacity-for-urgent-work) across short and weekly windows. Let them pace background work, checkpoint and resume while protecting an operator-defined reserve for urgent tasks. Demonstrate where enforcement ends when usage is estimated or shared outside the system.

#### Require human acceptance before a GitHub Release

- [ ] Review the combined result of every in-scope task against its original goal. In one [recap issue](brain/architecture/acceptance.md) across all its PRs, show the same scenario before and after the task. Pair videos, screenshots, traces or measurements. Identify both builds and disclose gaps.
- [ ] Put **Try it yourself** beside the recordings. Let reviewers switch between the reference and candidate with sample data ready at the step worth testing. Prove they can change inputs and reset without preparing a checkout, services or fixtures.
- [ ] Let an authorized human record what they tested personally, what they reviewed from the agent and what remains untested. Support requesting changes. Require a reason for accepting a testing gap where policy permits it.
- [ ] Have Gitruvius list outstanding decisions for the exact component release. Block publication if even one covered change lacks current human acceptance. Demonstrate that a later fix invalidates stale acceptance and that accepting a task cannot publish a release.

### M7 - Detect defects earlier

- [ ] Select tests by dependency and risk. Run mandatory checks before integration and schedule independent exhaustive runs to detect misses. Reproduce failures and route confirmed defects for correction.
- [ ] Catch drift in scope, decisions and tests before task completion. Demonstrate that independent replay detects a regression when a later PR weakens the assertion. Distinguish an authorized change of requirements.
- [ ] Expand mutation, property and replay tests. Investigate formal proofs for consent invalidation and recovery without duplicate writes.
- [ ] Compare interleaved timing and memory measurements against known regressions and noise. Evaluate blocking thresholds per workload.

### M8 - Evaluate independent engineering

- [ ] Let sOCRates submit a counterexample to TarsCI. Replay it in isolation on both builds and turn confirmed defects into regression cases.
- [ ] Test blinded review and isolated reproductions. Compare independent builders and reviewers against one of each at equal total cost, by risk class.
- [ ] Express domain rules as checks where possible. Give general reviewers the remaining domain context. Test whether a dedicated specialist adds enough verified findings to justify the cost.

### M9 - Evaluate and improve the rules

- [ ] Measure selection misses, invalid cache hits, runner time saved, flakiness and unique defects caught. Compare test retirement proposals against known faults and mandatory invariants before changing the suite.
- [ ] Build a [held-out corpus](brain/architecture/evaluations.md) of verified defects, meaningful surviving mutations, false alarms and valid changes. Run blinded skill comparisons, remove one rule at a time and measure its contribution.
- [ ] Track human minutes, cost, misses, false blocks and recurrence over comparable work. Keep mandatory safety rules independent of experimental scores.
- [ ] Measure interruptions, repeated decisions, time awaiting input and rework due to drift. Test whether an urgent task can start late in the quota window while background work still progresses.
- [ ] Measure time to first interaction, setup failures, abandoned trials, defects found at acceptance and escapes after release. Separate hands-on tests, evidence reviews and accepted testing gaps.

### M10 - Scale integration if the queue limits throughput

- [ ] If verification dominates wait time, compare distributed TarsCI workers with local execution at equal cost. Account for transfer time, worker trust and urgent work before increasing parallelism.
- [ ] Compare small adaptive batches and failure isolation with individual runs. Keep sensitive changes solo. Revalidate after splitting and measure the cost of speculation.
- [ ] Research publication of the exact tested commit without a PR. Require a separate decision on consent, branch protection, atomic target updates and recovery before changing the approved merge path.

## Outside the scope

A single privileged App, machine provisioning, public operational inventory,
a built-in agent orchestrator and automatic changes to merge policy.
