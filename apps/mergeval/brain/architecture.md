# How a merge is authorized

The Unix socket authenticates the peer UID. A lane allowlist limits which local
accounts can inspect, enqueue or cancel. Policy fixes the owner, repository ID,
target, installation, workflow blob, check producers and review gates. The owner
allowlist is deliberately limited to Arzaroth. No webhook or public HTTP endpoint
is needed. Treat operator accounts and repository administrators as trusted.

The agent's digest binds the operator, mode, policy, PR, head and feedback snapshot.
Re-evaluate it at enqueue and before dispatch and merge. GitHub reviews, threads,
comments and approvals must be readable in full. Over 100 results fail closed.
Local OCR and findings resolution require an operator attestation. The queue checks
the declared attempt ceiling and rejects decreases. It cannot count reviews performed
outside it. Hosted OCR additionally requires the publisher's overview and statuses,
and CodeRabbit requires an explicit head verdict when configured. A corrective head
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
uncertain merges read-only. Terminal failures unblock subsequent jobs. Poll every
15 seconds, with a two-hour window before merge reservation. Retain the queue
history on local disk. App tokens are [scoped to one repository and operation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app).
Only read credentials are reused. The service never receives PR code.

## Sources

- [Peer identity and workers](../mergeval/service.py), [state transitions](../mergeval/queue.py) and [policy](../mergeval/policy.py)
- [App API](../mergeval/github.py), [gates](../mergeval/gates.py) and [workflow](../.github/workflows/mergeval.yml)
- [Queue races](../tests/test_queue.py), [API checks](../tests/test_github.py) and [socket tests](../tests/test_service.py)
