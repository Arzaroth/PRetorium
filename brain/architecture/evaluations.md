# Evaluating engineering practices (planned)

A shorter skill, a larger test suite or a second model can all cost more
without improving decisions. Test each against the same question. Which
mistakes does it prevent, and what good work does it delay?

## Turn verified failures into cases

1. Collect confirmed escaped defects, failures caught at integration, false
   alarms and valid changes. Include mutations that survive the test suite
   only after verifying that they change observable behavior. Discard equivalent
   mutations. A surviving mutation is a question for the reviewer, not proof
   that a real change is defective.
2. Record the expected outcome, independent reproducer and reason. Keep private
   material within its authorized scope. Use synthetic, cleared examples for
   shared fixtures. Never relay raw findings between repositories.
3. Keep regression tests and held-out evaluation cases separate. Split by
   failure family so that near copies cannot appear on both sides. Retire a
   disclosed evaluation case into the regression suite and replenish the
   hidden set.
4. Run offline with disposable state. No experiment can publish a review,
   spend a live PR attempt, authorize a merge or change production policy.

For example, pair a trace in which a retry duplicates an accepted write with
a valid recovery that only reads the result. A reviewer that blocks both has
detected the defect and produced a false alarm. Record both outcomes.

## Compare one change at a time

| Experiment | Comparison | Evidence to keep |
| --- | --- | --- |
| Skill edit | Current skill, proposed edit and a version with the rule removed | Task success, missed defects, unnecessary interventions and context cost |
| Reviewer | Blind independent reviewers versus one reviewer at the same budget | Confirmed catches, misses and false blockers by defect class |
| Domain knowledge | Automate testable rules first. Give a general reviewer and a specialist the same checks, domain examples and budget. | Confirmed catches beyond the shared checks, false blocks and time spent verifying claims |
| Competing builders | Independent implementations versus a single builder at equal total cost | Correctness on held-out tasks, rework and time to an acceptable result |
| Mechanical check | Existing gate and proposed gate in parallel on recorded cases | Newly caught violations, valid changes blocked and added runtime |
| TarsCI selection and reuse | Proposed plan versus a fresh full run of the same revision, bypassing selection and caches | Missed failures, stale hits, runner minutes saved and time to first useful failure |

Before removing a slow or flaky test, check which faults only it detects.
Replay confirmed failures and meaningful mutations without it. Preserve
rare but mandatory protections even when no recent change triggered them.
Distinguish fixing a flaky fixture from dropping the behavior it covers.

Fix the task, tool versions, model settings and budget. Randomize order,
blind the judge to the variant and repeat variable runs. Record sample size
and uncertainty. Decide the meaningful improvement and unacceptable regressions
before seeing the results. An inconclusive trial is a reason to collect more
evidence. Review changes to skills and gates through normal PRs. Never delete
a mandatory invariant because the sample contained no violations.

## Measure the result in use

Compare similar kinds of work over a fixed observation window. Track human
minutes per accepted change, escaped defects by severity, false blocks,
abandoned attempts, rework, model cost, runner minutes and time waiting for
review, queue admission and integration separately. State the denominator
and include costs from failed attempts. A rise in catches can also mean more
defects were introduced. Check downstream outcomes before crediting a gate.

Count interruptions separately from minutes. A ten-minute planning session
and twenty thirty-second questions take the same time. Only one scatters
interruptions throughout the day. Track repeated decisions, time blocked on a human, longest
uninterrupted run and rework after a late discovery of misunderstood intent.

Replay the same workload with and without [quota pacing](agents.md#keep-capacity-for-urgent-work).
Inject an urgent request late in the week. Measure its wait, reserve breaches,
background tasks completed or abandoned and unused capacity at reset. Include
the cost of retries and resuming paused work. A system that stops all background
work would protect the reserve while delivering nothing.

## Sources

- [Engineering principles](../../VISION.md), [verification contracts](verification.md) and [agent workflow](agents.md)
- [Current comparison runner](../../.repo/evidence.py) and [planned trials](../../ROADMAP.md)
