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

1. Install the App only on approved repositories. Keep webhooks off unless the authenticated listener below is configured. Give it Actions write,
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
   illustrative. Set `allowed_owners` at the top level, including on upgrades.
   Use exact GitHub owner names with matching case. The list accepts ASCII letters,
   digits, underscores and hyphens. Only the repository part may contain dots.
   Keep the pilot restricted to the single owner shown here.
   Each lane needs its own explicit policy.
   Pin every required check by App ID and every commit status by creator.
   Set the human approval floor to at least the repository requirement. Use
   `"ocr": "hosted"` only where enrolled, with both `OCR / review` and `OCR / baseline`
   in `statuses` mapped to the verified publisher. Set `coderabbit` to true where required.
   Review the policy with the repository owners. Unknown review formats fail closed.

```json
{
  "app": 123,
  "allowed_owners": ["Arzaroth"],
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

## Capacity and notifications

Use the following optional top-level settings alongside `app` and `lanes`. Defaults are four concurrent Mergeval runs, one slot reserved for authoritative CI, no previews and no network listener. Choose from one to 64 slots. Set `reserved` between one and the slot count. This limits dispatches. Physical runner guarantees require separately provisioned capacity.

```json
{
  "slots": 4,
  "reserved": 1,
  "previews": {"Arzaroth/Mergeval@master": "0123456789abcdef0123456789abcdef01234567"},
  "webhook_port": 8787
}
```

Replace the example pin with the reviewed blob of [mergeval-preview.yml](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/.github/workflows/mergeval-preview.yml) on the target. Adapt its test step to the repository before pinning. Predictions use only spare capacity. Inspect `preview`, `preview_run` and `predecessor` in the job result. Failure is an early warning. A changed predecessor, other stale data or a missing prediction never substitutes for exact CI. Remove the pin to stop new predictions.

For event delivery, provision a separate high-entropy secret of at least 32 bytes as systemd credential `webhook`. Proxy HTTPS POST requests for `/github` only to the loopback port, preserving the raw body and GitHub headers. Limit requests to 1 MiB, rate limit at the proxy and keep it separate from the control socket. Configure the GitHub App for JSON workflow_run deliveries with the same secret. [GitHub signature verification](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) covers the body. The last 4096 signed bodies are deduplicated in memory. Irrelevant or missed events need no replay. Reconciliation backs off up to three minutes. Set port zero to use timers alone.

Budget is shared by installation, including token requests. Follow [GitHub throttling guidance](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) and inspect reset times before adding load. Waiters expire after 24 hours. Execution has a separate two-hour deadline. Reinspect expired jobs without resetting the OCR count. Never retry a write with an unknown outcome.

## Compare two versions

Set the optional top-level `journal_mib` to keep recent decisions in `journal` inside the state directory. It is zero by default, which records nothing. The oldest recordings go first when the total would pass the limit. A recording that cannot fit stops early and counts as incomplete. The files contain PR comments and reviews, so only the service account can read them. Keep them out of Git.

```sh
mvq replay --engine /private/other-engine /var/lib/mergeval/journal/*.jsonl
```

Without `--engine`, the command replays against its own engine. The engine runs in Bubblewrap without network access, and the command stops if Bubblewrap is unavailable. It needs no credentials. It exits with zero only if every result is `same`. `different` means another write or outcome, so explain it before switching versions. `incomplete` means the recording is damaged, has a gap or ends early, or the engine asked something new. Check that case by hand.

Replay covers the engine's decisions. It does not cover the database, GitHub access or runner slots.

## Upgrading the pilot queue

When upgrading from the first Blood worker, drain the queue, stop the service
and take a protected offline copy of the complete state directory, policy and
previous archive. The old database predates the backup command. On a private
copy, compare all historical job fields before and after the migration, reopen
the database and confirm no permits or active jobs appeared. Run
`python3 -I .repo/verify_upgrade.py BEFORE.sqlite AFTER.sqlite` on the host
using the reviewed tool before admitting the first dry job. It opens both
files read-only. It expects a first migration with no prior permits. The
[migration test](tests/test_recovery.py) covers this transition.

For later upgrades with unchanged queue and permit columns, drain and stop the
worker and take the same protected copy. Run the new archive's offline restore
into a fresh private directory. Compare that drill with the original backup
using the reviewed tool. Repeat against the upgraded queue before admitting
work.

```sh
python3 -I .repo/verify_upgrade.py --current BEFORE.sqlite AFTER.sqlite
```

This mode checks every job and dispatch permit, including completed runs.
Restore clears heartbeats, so verify their freshness separately after startup.
If either database has an active job or a busy permit, reconcile it before
proceeding. A column change requires a migration-specific check.

Verify the archive digest before changing the service. Start one dry worker,
confirm the authorized operator can inspect the queue and verify a reviewed
head against fresh integration CI. Check the stored parents, tree, workflow
run and absence of a merge. Restart and confirm that history, heartbeat and
the verified job survive. Use that run for the approved live policy and
require a separate inspection and enqueue for the live head. Check the
installed digest and service health again after removing any temporary override.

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


## Alerts and offline recovery drill

Run `mvq health /var/lib/mergeval` as the service user every minute from the host monitor. Alert on nonzero exit, missing service or missing samples. The JSON reports occupancy and per-lane queue age, failure counts, rate limits and heartbeat age. Check the service journal for individual failures. Investigate stale workers after ten minutes, pending merges immediately, jobs waiting over an hour and unknown dispatches older than ten minutes. Verify detached runs directly in Actions. Keep their lane configured until they finish.

1. Pause new submissions. Drain all lanes and reconcile outstanding writes against GitHub. If a write is uncertain, freeze the service and preserve the original disk for investigation. Never clear a reservation, hand-merge or start another writer.
2. Stop the service and confirm no alternate worker exists. With the new binary, run `mvq backup /var/lib/mergeval /private/new-backup` under the service identity. Use a protected parent directory. The tool takes the writer lock and rejects active jobs and occupied slots. Retain the matching binary and policy separately.
3. Run `mvq restore /private/new-backup /private/new-drill` into a fresh directory, isolated from production credentials. The command checks SQLite integrity, copies history and clears old heartbeats. Compare jobs, proofs and OCR counts. A backup can be stale. Reconcile all later activity against GitHub and the current ledger before considering any replacement. Keep live writes disabled if state cannot be proved current.
4. For a real recovery, preserve the original state, restore ownership and permissions, start one writer in dry mode and check its heartbeat, queue and CI before restoring independently authorized live policy. Never restore an old snapshot to retry a merge.
