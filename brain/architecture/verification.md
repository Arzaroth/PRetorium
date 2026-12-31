# Verification contracts (planned)

A verification contract records what a candidate must demonstrate, which
sources may attest to it and what invalidates each result. A builder can ask
for stronger checks. Only trusted policy can determine the minimum.

## Identity and evidence

Keep three questions separate.

| Question | Required facts | When facts change |
| --- | --- | --- |
| What did the author propose? | Forge, stable repository ID, target, head commit and tree, plus the backing PR reference | A new head requires a fresh eligibility decision and fresh consent. A PR number alone never identifies the code. |
| What did the reviewer examine? | Issuer, policy version, execution ID, reviewed range, outcome, exclusions, attempt history and findings | Authenticate the report against forge metadata. Reject stale, ambiguous or incomplete evidence. Never present a delta as full coverage. |
| What will land? | Current base, authorized head, integration candidate, expected tree and parents, pinned workflow and actual run identity | If the base moves, discard the integration result and recompute. If feedback or policy changes, recheck consent. |

A shared schema lets the three programs exchange facts. Each consumer verifies
their origin and decides what actions its own authority permits. Keep PRs as
the submission path. Direct ref publication remains a research question.

## Choose work by risk

Apply required repository checks to every change. Add evidence according to
the affected behavior. These are examples to evaluate, not fixed thresholds.

| Change | Additional evidence |
| --- | --- |
| Documentation | Resolve changed links, examples and decision references. |
| Review policy | Run positive and negative fixtures with an independent expected verdict. Mutate the issuer and freshness checks and verify that the tests fail. |
| Queue or credential handling | Replay races, cancellations, crashes and lost replies against isolated state. Check intended writes. Test sensitive candidates alone. |
| Performance-sensitive code | Alternate baseline and candidate runs on the same workload. Record timing, peak memory, variance and cost. Calibrate noise before a regression can block delivery. |

For every required check record expected, selected, executed, skipped and failed
work. Empty, cancelled or unreadable results cannot stand in for success.
Require a trusted explanation for a check that does not apply. If a docs-only
review selects zero files, surface that before spending an attempt.

## Findings and integration

Give findings a reproducible test, trace, counterexample or measured difference
where possible. Run proposed reproductions in disposable, resource-limited
environments without credentials or publisher access. Preserve serious concerns
that resist reproduction for explicit human judgment. Inability to run a
reproducer is an unknown result.

Mergeval rechecks the head, target, consent, trusted CI and review evidence
at the point of action. The GitHub PR path tests a candidate and verifies the
actual result's tree and expected parents. The final merge commit can have a
different SHA. Reconcile an uncertain response with reads before allowing any
further write. A speculative preview cannot authorize integration.

## Sources

- [Candidate evidence decision](../decisions/DEC-20261231-229250-candidate-evidence.md) and [fixture matrix](../migration.md)
- [Existing comparison workload](../../.repo/evidence.py) and [PR checks](../../.github/workflows/evidence.yml)
- [Reference merge behavior](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/engine/queue.blood) and [race tests](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/tests/test_queue.py)
