# Agent guide

## Arzaroth/Mergeval pilot

Use the queue for every merge to this repository's master branch. Coordinate
with other writers before enqueueing. GitHub checks the head SHA during the
merge but cannot lock the target or reviews. Do not retarget a queued PR.
Cancel before changing a queued head and review the new commit separately.

For the first live PR, confirm the verified dry run is still in the queue
history. Inspect the new PR and check that `live` is true before authorizing
a merge. After completion, match the recorded merge SHA, ordered parents
and tree against GitHub. Verify the default branch checks and the read-only
mirror before expanding the rollout. If the record remains in `merging`,
follow [Recovery](#recovery) and leave the lane paused.

## Request a merge

Run the CLI as an authorized Unix user on the coordinator host, over an existing
trusted SSH connection if needed. Use a protected client install. Never run PR code
under an operator account. Keep the signing key and state directory private to the service.

1. Check the actual PR and latest target on GitHub. Verify the review scope, all findings,
   excluded files, approvals and local gate results. Resolve every thread and escalation.
   Review the full head. A walkthrough, baseline or green publication status alone is insufficient.
   Check the complete OCR history, including failures, with a ceiling of two attempts per PR.
   Never request a bot pass from Mergeval.
2. Inspect the intended head. Substitute real values for the shell variables.

```sh
mvq() { python3 -I /usr/local/lib/mergeval.pyz "$@"; }
lane=Arzaroth/Mergeval@master
mvq inspect "$lane" "$pr" "$head"
```

3. Check the returned mode, head's integration, target and review policy. Copy the
   `review` digest only after verifying the evidence. In live mode this next command
   explicitly authorizes a merge of that head into that branch. The target may advance
   before integration. The actor attests that the review history is complete, the stated
   count includes failures and every required finding is addressed. Supply a durable,
   non-secret reference to that review record. Do not retry blindly after a timeout.

```sh
mvq enqueue "$lane" "$pr" "$head" --review "$review" --attempts "$attempts" --attest "$record"
mvq queue "$lane"
mvq result "$lane" "$job"
mvq cancel "$lane" "$job"
```

Queue output includes all pending entries and the last 50 jobs. Use the job ID for older
results. Cancellation withdraws consent before the merge reservation, including during
dispatch. An already started Actions run may finish. Terminal records remain available.
A failed candidate requires a fresh inspection and evidence reference. Investigate the
reason and any orphaned run first. Never rebase, dismiss reviews or retry bots automatically.

## Enrollment

1. Install the App only on approved repositories. Disable webhooks. Give it Actions write,
   Pull requests read, Checks read, Commit statuses read and Contents read for dry runs.
   Metadata read is implicit. Contents write is needed only for approved live operation.
   Do not assign bypass privileges. Store the PEM outside the repository. The daemon
   reads it from the systemd credential `github.pem`. Use a separate installation ID
   per owner and a numeric repository ID for every lane.
2. Land a reviewed workflow at `.github/workflows/mergeval.yml` through a PR on the
   default and target branches. Pin the target workflow blob from
   `git rev-parse 'origin/master:.github/workflows/mergeval.yml'`. Enforce a single
   unconditional job named `validate`, its exact run title and all four SHA inputs.
   Keep the runner ephemeral, permissions read-only, checkout credentials disabled and
   candidate code isolated from the host, caches, secrets and Docker socket.
   Audit the repository's other workflows and caches too. Do not authorize untrusted
   code on persistent runners.
3. Build a JSON configuration like the following. All IDs, logins and the blob are
   illustrative. Pin every required check by App ID and every commit status by creator.
   Set the human approval floor to at least the repository requirement. Use
   `"ocr": "hosted"` only where enrolled, with both `OCR / review` and `OCR / baseline`
   in `statuses` mapped to the verified publisher. Set `coderabbit` to true where required.
   Review the policy with the repository owners. Unknown review formats fail closed.

```json
{
  "app": 123,
  "lanes": [{
    "repo": "Arzaroth/Mergeval", "branch": "master",
    "repository_id": 456, "installation": 789,
    "workflow_blob": "0123456789abcdef0123456789abcdef01234567",
    "operators": ["operator"], "checks": {"test": 15368, "baseline": 15368},
    "statuses": {}, "approvals": 1, "ocr": "local",
    "coderabbit": false, "live": false, "method": "merge"
  }]
}
```

4. Validate with `python3 -I /usr/local/lib/mergeval.pyz check /etc/mergeval.json`.
   Run `serve /etc/mergeval.json` under a dedicated Linux service user with a private
   writable `/var/lib/mergeval`, a group-accessible `/run/mergeval` and systemd LoadCredential.
   Only trusted operators should have socket group access. Use one process and local disk.
   Policies load on startup. Stop the service and revoke access before changing credentials.
5. Dry-run an explicitly reviewed test PR. Confirm the job is `verified`, the run URL
   `https://github.com/OWNER/REPO/actions/runs/RUN` shows the exact checkout, and GitHub
   has not merged. Exercise failures, cancellation, target drift and restart. A separate
   authorized change may set `live` to true with `verified_run` equal to that numeric
   Actions run ID. The worker checks the same lane and policy fingerprint in SQLite.
   Re-inspect and enqueue separately. A verified dry run never turns into a merge.

## Switching to Blood

Keep the existing pilot running until a separately approved cutover. Drain all
lanes and reconcile uncertain writes first. Stop the old service and back up the
state directory and previous archive. Never run two writers. Use the existing
deployment playbook with a reviewed bundle built for the host and a dry policy
(`live: false`, `verified_run: 0`). Check the config under the service account and
verify the native child can run in its private temporary directory.

Historical jobs stay visible. A new fingerprint invalidates previous consent and
dry-run proofs. Legacy `merging` rows allow read-only reconciliation under the
original policy. Repeat the dry-run procedure above with fresh evidence before
seeking live approval. If rolling back, first drain or reconcile with the engine
that reserved the write. Keep the current database, including OCR history, and
restore the previous archive with writes disabled. Never restore an old snapshot
over unresolved work.

## Recovery

Stop the service before backing up or restoring the full state directory. Keep a single
writer. Inspect any `merging` record against the PR, its actual parents, target history,
tree and audit log. Reconciliation is automatic for a matching merge. An unknown
outcome or mismatch holds only that lane. Never send another merge or edit the database
to clear it without establishing what happened. Quarantine the lane and investigate
any mismatch as an incident. The first implementation has no remote override.
Monitor service health, queue age and reasons. Restart only after correcting configuration
or storage failures. The CLI reports GitHub errors without dumping tokens or response bodies.
