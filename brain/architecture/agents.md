# Working with agents (planned)

People and agent harnesses should be able to ask three questions through
Gitruvius. What must I prove? Can I submit this revision? What needs attention
now? The caller should get the same answer whether it is a terminal, an IDE
or a coordinator managing several builders.

## One change through the system

Consider a fix for a merge response lost after the forge accepted the write.

1. **Define the outcome.** A human or coordinator sets the invariant. Recovery
   may read the forge and reconcile the result, but it must never repeat an
   uncertain write. The agent harness chooses how to investigate and who builds.
2. **Check locally.** Gitruvius derives the [required evidence](verification.md)
   from trusted policy and affected code. The builder gets the smallest failing
   schedule, including when the acknowledgement was lost.
3. **Submit a revision.** With explicit permission, Gitruvius opens or updates
   the backing PR, checks scope and review eligibility, and reports the candidate
   identity. It reuses existing state after interruptions. Checking status never
   requests a review, retries a write or grants consent.
4. **Assess independently.** sOCRates examines the change. A second write in a
   replay gives the author a trace to reproduce. A fix changes the head, so
   the earlier result cannot authorize it. The review budget still applies.
5. **Authorize and observe.** The operator inspects current evidence and
   explicitly authorizes that head. Mergeval tests the integration and reports
   the result. If the response is lost, the caller sees a held queue and the
   recovery action instead of a suggestion to submit again.
6. **Keep the lesson.** Retain the confirmed failure as a regression test.
   Evaluate whether a matching skill reminder still helps on unfamiliar cases.

Expose structured status alongside the human explanation. Include the revision,
missing or stale evidence, reason, next permitted action and who can take it.
Distinguish waiting for CI, a reproducible defect, a decision requiring an
operator and an unknown write outcome. Avoid making agents parse PR comments
or reconstruct eligibility from a sequence of shell commands.

## Preserve intent across PRs

Before work starts, record the goal, excluded work, behavior to preserve,
settled decisions and observable acceptance cases. Pin the reference build
and link the agreed plan version to the task. Reuse the caller's plan.
Keep this record available after a restart or a change of agent.

At each PR, show which cases the cumulative change satisfies, contradicts
or leaves open. At milestones and before acceptance, give an independent
reviewer the original plan, approved amendments and combined diff. Flag
scope growth, reversed decisions and weaker checks. Let the designated
human amend the plan explicitly. Keep the reason and prior version, then
recheck affected evidence and acceptance. A builder editing a test cannot
change the agreed outcome.

On return, show the operator what changed since the last checkpoint. Group
related questions by decision. Identify the steps each answer blocks and
leave unrelated work free to proceed. Reading this summary cannot approve
a change or start a new run.

For example, one PR adds a retry. The next replaces "exactly one write"
with "eventually succeeds". Replay the original lost-response case with
an independent count of writes. Report a duplicate even if both PRs pass.
Also test a legitimate change to the expected message. An approved wording
change leaves the single-write rule intact.

## Keep capacity for urgent work

Let the operator reserve capacity in each shared quota window and decide
who can use it. Background work cannot promote itself to urgent. Gitruvius
should report the limiting window, observation time, outstanding commitments,
reserve and earliest useful recheck when known. Keep account details private.

For each fixed window, divide the available background allowance by the
time left until reset to estimate a sustainable rate. For rolling limits,
use the provider's replenishment schedule. Let the caller slow down or
checkpoint at a safe boundary when it gets ahead of that pace. Before
starting another bounded step, check that its cost fits every window after
subtracting the reserve and work already committed but absent from the usage
reading. Include parallel builders, retries and reviews. A short window
resetting does not replenish the weekly allowance.

For a hard limit, all participating callers must reserve capacity atomically
through a trusted spending control. Reconcile actual usage before returning
unused capacity. Estimates, delayed readings and spending outside that control
weaken the guarantee. Mark estimates as advisory. When the cost cannot be
bounded or usage is stale or unavailable, pause unattended spending that
requires a guaranteed reserve. Save progress and recheck before resuming.
Quota pressure never relaxes a mandatory check or increases a review budget.

In a rehearsal, leave 30 units in the weekly allowance and reserve 20 for
urgent work. Two background callers each request 8. Admit at most one.
Verify that an authorized urgent task can still use 20, even after a short
window resets. Repeat with a stale reading and a restart during a reservation.
Do not charge twice or forget the outstanding work.

## What stays with the caller

Skills describe priorities, tradeoffs, investigation and escalation. The
harness owns task selection, scheduling and context isolation. PRetorium
must work with a single human contributor as well as many parallel agents.

When the task spans several PRs, the caller gathers the [task recap](acceptance.md)
after checking the combined result. Gitruvius reports which tasks still need a
human decision before publication. Mergeval's work ends at integration.

Test competing implementations only where there is real design uncertainty.
Give builders the same requirements and separate contexts. Where practicable,
withhold authorship, builder rationale and other reviews until the independent
assessments are recorded. Keep the requirements and relevant code visible.
Compare against a single builder at equal total cost in [offline trials](evaluations.md).
A second model or service name alone does not establish independence.

## Sources

- [Autonomous work decision](../decisions/DEC-20261231-efc5fa-autonomous-work.md)
- [Engineering principles](../../VISION.md) and [component boundaries](platform.md)
- [Candidate evidence decision](../decisions/DEC-20261231-229250-candidate-evidence.md) and [recovery rehearsal](../migration.md)
