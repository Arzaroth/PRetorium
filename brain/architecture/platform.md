# Component boundaries (Planned)

[Milestones M0 and M1](../../ROADMAP.md) put the contracts beside their implementations. One change to a review record can then exercise its producer and consumers together.

| Component | Input | Output | Boundary |
| --- | --- | --- | --- |
| sOCRates | PR snapshot, trusted policy and review attempts | Review evidence tied to a head | Workers assess the change. Only the publisher can post the result. |
| Mergeval | Trusted forge state, evidence, approvals and queue state | A merge decision and a verified integration | Own App, merge policy, queue, recovery ledger and credentials. |
| Gitruvius | Trusted desired state and observed Git objects | Explainable differences and an exit status | No service identity or merge power. A future repair mode would need explicit, scoped access. |

## One change through the system

A contributor updates a PR. sOCRates reviews that head and publishes a result. Mergeval reads the actual PR and authenticates the result, rechecks approvals, required CI, policy, current head and target, then decides whether it may merge. A new push invalidates old evidence for that decision. Gitruvius can flag a missing workflow in the same repository without participating in the merge.

## What to share

Start with fixtures. Extract repository IDs, PR references, commit identities, read-only Git operations, evidence decoding and pure policy predicates when two consumers use the same semantics. Keep the callers responsible for authorization and side effects. A repository's current name is a display value. Use the forge and stable repository ID for identity.

Build three separate executables. Pin the toolchain at the root. Give each component its own tests, deployment manifest, change history and independently reversible version. Run every affected suite when shared code changes. Keep signing keys, installation tokens, writable state, queues and deployment jobs separate. Review workers must never receive publisher or merge credentials.

A candidate layout is `apps/socrates`, `apps/mergeval`, `cmd/gitruvius` and `contracts`. Confirm it against real build paths in the rehearsal. Share dashboard controls only if both Vue frontends benefit. Keep their authentication and data access separate.

## Sources

[Project scope](../../README.md), [delivery order](../../ROADMAP.md) and [migration evidence](../migration.md).
