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
2. **Check locally.** Gitruvius shows the [verification plan](verification.md)
   TarsCI derives from policy and affected code. The builder gets the smallest failing
   schedule, including when the acknowledgement was lost.
3. **Submit a revision.** With explicit permission, Gitruvius opens or updates
   the backing PR, checks scope and review eligibility, and reports the candidate
   identity. It reuses existing state after interruptions. Checking status never
   requests a review, retries a write or grants consent.
4. **Assess independently.** sOCRates asks TarsCI to replay a suspected fault
   on both builds. A second write gives the author a trace. A fix changes the head, so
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
or reconstruct eligibility from a sequence of shell commands. [Gitruvius](../../apps/gitruvius/README.md)
already answers this way for a checkout and for a PR.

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
checkpoint at a safe boundary when it gets ahead of that pace.

Before each step, verify who can draw on the reserve. In every applicable
window subtract outstanding commitments absent from the usage reading,
including parallel builders, retries and reviews. Withhold the reserve from
background work. Authorized urgent work can draw on it up to the remaining
uncommitted allowance. Require the step's maximum cost to fit every window.
A short window resetting does not replenish the weekly allowance.

A guarantee requires exclusive control over spending or a provider-enforced
partition. Reserve capacity atomically across callers and windows. Reconcile
actual usage before returning unused capacity. If another client can spend
the same allowance outside that control, the cost is unbounded or usage is
stale or unknown, report advisory status. Pause unattended steps that require
a guarantee. Save progress and recheck before resuming.
Quota pressure never relaxes a mandatory check or increases a review budget.

In a rehearsal, leave 30 units in the weekly allowance and reserve 20 for
urgent work. Give the short window enough capacity for both kinds of work.
Two background callers each request 8. Admit one and hold the other.
Verify that an authorized urgent task can still use 20 after the short
window resets. Restart during a reservation without losing or counting it
twice. Repeat with a stale reading and with another client spending between
readings. In both cases require advisory status and hold work that needs a
guaranteed reserve.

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
