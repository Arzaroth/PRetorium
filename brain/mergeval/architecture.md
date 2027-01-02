# How a merge is authorized

The Unix socket authenticates the peer UID. A lane allowlist limits which local
accounts can inspect, enqueue or cancel. Policy fixes the owner, repository ID,
target, installation, workflow blob, check producers and review gates.
[Owner policy](../decisions/DEC-20261229-cd3eb8-owner-policy.md) requires every lane
to match the deployment's top-level `allowed_owners` list. A missing list, a
malformed owner anywhere in the list, an unauthorized owner or a lane-level
override blocks startup. A dot is valid in a repository name only. Review and merge
recovery queries use the exact owner and repository in that lane. The optional
loopback webhook listener only wakes workers. The control socket is never proxied.
Treat operator accounts and repository administrators as trusted.

The agent's digest binds the operator, mode, policy, PR, head and feedback snapshot.
Re-evaluate it at enqueue and before dispatch and merge. GitHub reviews, threads,
comments and approvals must be readable in full. Over 100 results fail closed.
Local OCR and findings resolution require an operator attestation. The queue checks
the declared attempt ceiling and rejects decreases. It cannot count reviews performed
outside it. Hosted OCR additionally requires the publisher's statuses and a
complete report that agrees with them, as decided by the
[shared reader](../../contracts/review/README.md#the-shared-reader). A follow-up counts
only if the commit it starts from belongs to the PR and has a full review. If the report
has a [record](../../contracts/review/README.md#the-record), the PR must not contain commits older than the reviewed range.
CodeRabbit requires an explicit head verdict when configured, in
[either layout](../decisions/DEC-20270102-5690cb-coderabbit-layout.md) of its reviews. A corrective head
without current evidence stays out of automated merging. GitHub enforces branch rules
again. The App must never have a bypass.

## Integration

Obtain the [GitHub test merge](https://docs.github.com/en/rest/pulls/pulls#get-a-pull-request)
from `refs/pull/<number>/merge` and confirm the ordered base and head parents.
Read GraphQL `mergeCommit.oid` to reconcile completed writes. The
[2026 REST API](https://docs.github.com/en/rest/about-the-rest-api/breaking-changes)
omits the merge SHA from PR responses. Dispatch the pinned target workflow
by branch. The [dispatch response](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)
must identify a single run. Its [event SHA](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch)
is the target. The workflow verifies the exact candidate and tree, then tests it
in a container on an ephemeral runner. The daemon checks the run ID, attempt,
event, title, path, branch, target and actual job conclusion. Never infer success
from a green branch or the latest run. A changed target invalidates the integration.

The [PR merge endpoint](https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request)
accepts a head SHA precondition only. The last read cannot lock the target, review
state or PR base selection. Other writers can still move a branch, retarget a PR
or revoke a review between reads and the merge. An external merge may be
indistinguishable from recovery after an ambiguous response. Require all writers
to respect the queue. A mismatch after a write is detected, never rolled back.
Merge and squash have different expected parent lists. Stacks, native GitHub merge
queues, rebase merges and automatic branch updates are unsupported.

## Storage

SQLite commits each reservation before a network write. A process file lock and
per-lane workers serialize operations. Compare-and-set transitions protect against
cancellation. Lost dispatch responses leave an untrusted orphan run. Reconcile
uncertain merges read-only. Terminal failures unblock subsequent jobs. Wait up to 24 hours for admission and allow two hours from dispatch reservation to final validation. The worker rechecks consent and evidence before dispatch and again before merge. Retain the queue
history on local disk. App tokens are [scoped to one repository and operation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app).
Only read credentials are reused. The service never receives PR code.

## Blood engine and host

[DEC-20261228-330cc1](../decisions/DEC-20261228-330cc1-blood.md) separates
the coordinator from system I/O. The socket handler sends authenticated
commands to a fresh native child. Workers hold the lane lock throughout a
tick. Only ticks receive dispatch and merge operations. Each operation consumes
a reservation created by that tick and the host checks the reserved inputs.
The host hashes canonical JSON and enforces the deadline inside the SQLite lock.

A pipe carries alternating JSON lines, capped at 64 MiB per frame. The host
limits a child to ten minutes. The protocol distinguishes definitive GitHub
refusals from transient errors and ambiguous writes. An interrupted write keeps its durable reservation.
The next tick reconciles a merge or rejects an interrupted dispatch. No secret
is supplied as an argument or environment variable. The process boundary
provides fault containment, with no privilege separation.

The Blood policy digest includes an engine version. Old consent and verification
cannot enable a new merge. Only read-only recovery accepts a matching legacy
digest. See [cutover](../../apps/mergeval/OPERATIONS.md#switching-to-blood).

## Coordination under load

[DEC-20261229-cdbb66](../decisions/DEC-20261229-cdbb66-queue-capacity.md) adds an installation-wide request budget and durable admission before either kind of dispatch. The host tracks REST and GraphQL windows separately, reserves the last five percent for active validation and reconciliation, and applies installation backoff on throttling. Local commands share the same budget. Worker timers reconcile lost events. A signed completion can shorten a wait but cannot supply a verdict.

Ready requests compete by least recent repository grant and then job ID. Each lane still has a single authoritative candidate. SQLite records occupancy before network I/O. Cancellation cannot return a busy slot early. Interrupted dispatches without a run ID quarantine a slot for a day. Known detached runs are reaped after observed completion. The limit controls Mergeval dispatches only, not the capacity of GitHub or unrelated workflows.

With a pinned preview workflow, Blood rechecks both heads, consent snapshots, predecessor and workflow blob. A second isolated run can test the next head against the predecessor's synthetic merge. The preview has no merge capability. Leaving the predecessor's testing state invalidates its predictions. The real parent SHA is unknown until integration, so full validation on the new base remains mandatory. This trades spare runner time for earlier failure feedback, without increasing the rate of final merges on one branch.

## Sources

- [Lane admission](../../apps/mergeval/engine/commands.blood), [review queries](../../apps/mergeval/engine/review.blood), [configuration tests](../../apps/mergeval/tests/test_service.py) and [routing tests](../../apps/mergeval/tests/test_github.py)

- [Capacity](../../apps/mergeval/mergeval/capacity.py), [pressure tests](../../apps/mergeval/tests/test_capacity.py), [budgets](../../apps/mergeval/mergeval/budget.py) and [throttling tests](../../apps/mergeval/tests/test_budget.py)
- [Signed events](../../apps/mergeval/mergeval/events.py), [listener tests](../../apps/mergeval/tests/test_events.py), [health and recovery](../../apps/mergeval/mergeval/recovery.py) and [restore tests](../../apps/mergeval/tests/test_recovery.py)
- [Preview policy](../../apps/mergeval/engine/preview.blood), [host](../../apps/mergeval/mergeval/preview.py), [disposable workflow](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/.github/workflows/mergeval-preview.yml) and [invalidation tests](../../apps/mergeval/tests/test_preview.py)


- [Peer identity and workers](../../apps/mergeval/mergeval/service.py), [persistence](../../apps/mergeval/mergeval/queue.py) and [host protocol](../../apps/mergeval/mergeval/engine.py)
- [Commands](../../apps/mergeval/engine/commands.blood), [state transitions](../../apps/mergeval/engine/queue.blood) and [policy](../../apps/mergeval/engine/policy.blood)
- [App API](../../apps/mergeval/mergeval/github.py), [CI](../../apps/mergeval/engine/integration.blood), [reviews](../../apps/mergeval/engine/review.blood) and [workflow](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/.github/workflows/mergeval.yml)
- [Engine failures](../../apps/mergeval/tests/test_engine.py), [queue races](../../apps/mergeval/tests/test_queue.py), [API checks](../../apps/mergeval/tests/test_github.py) and [socket tests](../../apps/mergeval/tests/test_service.py)

The host can [record](../decisions/DEC-20270102-6fb4e8-replayable-events.md) this exchange. Replay answers the
engine's questions from the recording and sends nothing to GitHub. It compares
writes in order. A question without a recorded reply makes the replay incomplete.
Recordings hold review text and job data, never tokens or keys.
