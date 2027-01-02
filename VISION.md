# PRetorium

PRetorium is engineering infrastructure for people and coding agents working
in parallel. Our goal is to **reduce the human attention required per trustworthy
change**. A change that ships faster and leaves somebody else to find the
regression a week later has cost us time.

## What good looks like

Imagine asking an agent to fix a queue that loses the response to a merge.
The important part of the request is that the queue must never repeat an
uncertain write. The agent should spend its time reasoning about recovery.
It should be able to ask what proof is required, submit a candidate and see
why it is blocked without reconstructing the delivery procedure from prose.

Gitruvius explains which checks apply and why. TarsCI simulates a successful
write followed by a lost response and a restart. sOCRates can use the trace
to show the author exactly when a second write occurred. The author fixes
the defect and keeps the trace as a regression case. Mergeval checks the
authorized revision against the actual target before it lands. The next
author gets the same protection even if they have never read the incident report.

Before publishing a GitHub Release, you can see which tasks still need your
attention. Open the [recap](brain/architecture/acceptance.md) for the queue
fix and watch recovery after a lost response. To try a different failure,
open the same test queue just before the write and interrupt it yourself.
You should never have to rebuild the agent's test environment. The release
record distinguishes what you tried, what you watched and what went untested.

If the fix takes several days, you should be able to leave it running and
still have quota for an urgent incident. When you return, you can see which
decisions need you and compare the same failure on the original and fixed
builds, even if a different agent finished the work.

This is the experience we want, including when the proposed change is to
PRetorium itself. The [roadmap](ROADMAP.md) tracks what exists.

## Principles

1. **Make deterministic rules executable.** Refuse an invalid action at the
   point of use. Explain what failed and what evidence would resolve it.
2. **Reserve skills for judgment.** Record tradeoffs, design preferences and
   investigation strategies. Remove instructions the tools already enforce.
3. **Verify independently.** An author can supply tests. The author cannot
   choose which trusted checks count or certify their own change.
4. **Make findings inspectable.** Prefer a failing test, trace, counterexample
   or measurement. Escalate serious concerns that resist reproduction.
5. **Catch defects early.** Offer the same check during development and in
   CI. Repeat any check whose inputs have changed.
6. **Match effort to risk.** A spelling fix and a change to write recovery
   deserve different tests. Both must meet the repository's required gates.
7. **Give one writer responsibility for integration.** Bind consent to a
   revision, test it against its target and reconcile uncertain outcomes.
8. **Test our own advice.** Use confirmed misses and false alarms to evaluate
   checks, reviewers and skills. Revise them when the evidence warrants it.
9. **Keep the workflow portable.** Humans and different agent harnesses use
   the same operations. Keep forge-specific details in adapters.
10. **Measure outcomes.** Track human minutes, escaped defects, false blocks,
    verification cost and time to land for comparable work. Count rework
    and abandoned attempts so that dropping difficult tasks cannot look like progress.

## Where to start

Read the [component boundaries](brain/architecture/platform.md) for who can
act, the [handbook](brain/BRAIN.md) for design decisions and the
[next changes](TODO.md) for the immediate work.
