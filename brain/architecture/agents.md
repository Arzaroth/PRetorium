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

- [Engineering principles](../../VISION.md) and [component boundaries](platform.md)
- [Candidate evidence decision](../decisions/DEC-20261231-229250-candidate-evidence.md) and [recovery rehearsal](../migration.md)
