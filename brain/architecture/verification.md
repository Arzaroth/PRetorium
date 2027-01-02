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

A shared schema lets the four programs exchange facts. Each consumer verifies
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

## Plan and run checks

Gitruvius shows the operator which policy applies. TarsCI maps that policy
and the proposed change to a plan. For each check, explain what triggered
it, where it can run, the expected cost and whether a previous result still
applies. Let the caller choose among eligible workers within its budget.
If none qualifies, report the missing evidence. Resource limits cannot
turn a required check into an optional one.

| When | What to verify |
| --- | --- |
| During development | Give the builder fast feedback on affected code and a way to replay failures. |
| Before submission | Account for required checks, including results that need an independent executor. |
| Before integration | Mergeval requests verification of the candidate against the current target. It checks the plan and results against independently loaded requirements. |
| Periodically | Run the full suite independently of selection and caches. Explore additional schedules, platforms and performance regressions. |
| Before release | Check actual artifacts, supported version combinations and reproducible scenarios. The release workflow separately verifies human acceptance and permission to publish. |

An ordinary local run helps the author. A trusted local worker can also
satisfy a requirement if an approved collector controls the run, isolates
candidate code and protects its records from the builder. Apply the same
rules to remote workers. A self-reported green status cannot establish
independence. Keep existing required CI checks in force until a separate
policy decision approves a replacement.

## Reuse a result

Keep the original run record intact. Record the repository, candidate,
check definition, policy version, input digests, executor identity and trust
level, execution time, observed work, outcome and artifact digests. For each
reuse, link that run to the new candidate and explain why it applies.
Report reused work separately from fresh execution.

Consider a dashboard edit. Rerun its interaction tests. A deterministic
queue test may still count if all its inputs match, including transitive
dependencies, fixtures, toolchain, configuration and execution environment.
Changing a shared parser invalidates results for every dependent workload.
If the dependency map is incomplete, run the full suite fresh.

Use a content digest to locate a result. Independently validate the issuer,
scope, integrity, current policy, freshness and complete execution before
accepting it. Reject missing artifacts, untrusted cache writes, stale inputs
and unknown formats. Recompute when a check depends on mutable external
state or requires a fresh run. Never carry consent, review eligibility or
integration decisions across revisions through the cache.

Before enabling an optimization, run it alongside fresh exhaustive checks
on the same revisions. Seed a missing dependency and a stale result. Require
the comparison to expose both misses. Repeat periodically and suspend the
affected optimization on disagreement. Preserve the failing case, identify
other affected results and rerun before relying on them. Route a confirmed
defect to the caller for investigation or a normal corrective PR.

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

- [TarsCI commands](../../apps/tarsci/README.md) that exist today
- [Expected answers](../../contracts/verification/README.md) for selection, results and checker qualification
- [Candidate evidence decision](../decisions/DEC-20261231-229250-candidate-evidence.md) and [fixture matrix](../migration.md)
- [TarsCI decision](../decisions/DEC-20270102-bff0c0-tarsci.md) and [trusted checker rehearsal](platform.md#how-pretorium-checks-itself)
- [Existing comparison workload](../../.repo/evidence.py) and [PR checks](../../.github/workflows/evidence.yml)
- [Reference merge behavior](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/engine/queue.blood) and [race tests](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/tests/test_queue.py)
