# Migration runbook

This is a plan. The upstream repositories still own their code, releases and deployments. An import does not authorize a rollout. Keep operational evidence, credentials, backups and target lists outside this repository.

## Source ledger

| Snapshot on 2026-12-30 | Bring across | Leave in place |
| --- | --- | --- |
| [sOCRates, main](https://github.com/Arzaroth/sOCRates/tree/03af8cd354fb3dfbcefa3da92a6e39ad8e20271f) · 110 files | Blood sources, tests, testkit, web UI and portable service definitions after clearance | Live configuration, keys, installation state, queues and caches |
| [Mergeval, master](https://github.com/Arzaroth/Mergeval/tree/23a23b592b3a3df0de883b65e732c4ca75a153fe) · 131 files | Blood engine, current Python adapter, tests, dashboard and [upgrade verification](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/.repo/verify_upgrade.py) | Active queues, approvals, policies, merge ledger and deployment state |
| [skills, master](https://github.com/Arzaroth/skills/tree/e81d8744efffed95d2347619ccab25a4abc94963) | Selected checks, fixtures and baseline comparison behaviour after parity | Agent guidance, install paths, permissions, Pandoc filters and live inventory |

These are comparison points. Refresh them before import, capture the intervening diff and reconcile all commits through a final agreed upstream revision. Preserve authors, original tags, issue and PR references and licence notices. Mergeval has an [MIT notice](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/LICENSE). No top-level licence was found in the sOCRates snapshot. Obtain a grant for the intended use before copying its code or assets. Check dependencies and history separately.

## M0 - Test the review contract first

The [publisher](https://github.com/Arzaroth/sOCRates/blob/03af8cd354fb3dfbcefa3da92a6e39ad8e20271f/src/report.blood#L77) emits `### sOCRates`. See [a public example](https://github.com/Arzaroth/sOCRates/pull/5). The [hosted merge check](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/engine/review.blood#L76) looks for `### Open Code Review` after checking the author and marker. Its [test fixture](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/tests/test_github.py#L108) uses the old name. The [skills reader](https://github.com/Arzaroth/skills/blob/e81d8744efffed95d2347619ccab25a4abc94963/skills/babysit-pr/scripts/ocr.py#L50) recognizes both. The hosted check can miss a legitimate report. This comparison alone cannot establish that a live merge failed.

| Synthetic input | Required result |
| --- | --- |
| Successful current report with either heading, correct issuer, marker and trusted status | Recognize the review. Evaluate all other gates independently. |
| Heading inside quoted or untrusted text, wrong author, repo, PR or head, malformed marker | Reject as evidence. |
| Skipped, missing, failed, incomplete, conflicting or baseline-only result | Block a required review. A failed execution consumes an attempt. |
| Replayed event, delayed result for a previous head, new push during evaluation | Deduplicate by execution ID. Re-read the current head. Never apply stale approval. |
| Second execution after fixes, or a request for a third | Review only the delta on the second. Stop at two attempts per PR across sessions and pushes. |

Implement reader compatibility upstream first. Exercise both readers with the same corpus and the producer with golden outputs. Keep the existing marker while introducing a versioned record with forge and repository ID, PR, base and head, issuer, run identity, outcome and reviewed range. Authenticate it against forge metadata and trusted configuration. A field in a comment cannot authenticate itself. Ignore unknown versions for authorization. Switch the producer only after old and new consumers agree. Preserve the old reader until all in-flight evidence has aged out.

## M1 - Import in reviewable parts

1. Rehearse a history-preserving subtree import into a component directory. Review the reachable history for rights and sensitive data first. If a whole history cannot travel, keep the original immutable repository, import cleared paths at a pinned revision and record the old-to-new commit and path mapping. Decide this per upstream before pushing.
2. Keep a single root baseline. Compare nested workflows, skills, tests and tool pins explicitly. Port required checks into root jobs and keep publishing disabled. Carry no source deployment triggers or inherited credentials into PR jobs. Keep the first source layer mechanical. Change behaviour in later layers.
3. The two full trees together exceed 149 paths. Split by independently testable subsystem and count the actual diff including new fixtures. Check the OCR reviewable count separately. Start with the shared fixtures and build harness, then review service and tests, its UI, merge engine and tests, adapter and recovery, then its UI. Fold a dependency into its consumer if a split would break the build.
4. Build from a clean checkout at the pinned compiler version. Compare CLI output, status names, event ordering, retry behaviour, previous configuration compatibility and packaged entry points. Run upstream suites against the imported versions. Require at least 98% whole-project production line coverage from the first implementation. Report missing instrumentation as a gap. Add a real comparison workload with the first measurable change.
5. Give each component a version namespace and pinned artifact digest. Test that changing only one leaves the others installable at their previous versions. Keep PRs against Mergeval on its existing authorized merge path. Enrolling PRetorium or enabling live merges for a new target requires a separate decision and dry run.

## M2 - Compare without writes

Run Gitruvius on [fixed inventory inputs](inventory.md) in read-only mode. Compare repository by repository. Replay review events and merge requests into separate disposable stores with recorded responses and no production credentials. Cover concurrent pushes, changed bases, expired approvals, timeouts, retries and restart after an ambiguous response. Compare intended effects, never send them. Stop on any unexplained eligibility difference, missing event or duplicate write.

## M3 - Transfer one responsibility

For each switch, designate an operator and a rollback build. Record the old and new revisions and digests, config version, backup, event cursor and expected effects. Rehearse a restore. Freeze upstream edits briefly, replay the last delta and compare again. Stop intake, drain pending work, stop the old writer and checkpoint state before starting its successor. Preserve incoming events for replay. Only one writer may own a responsibility at a time.

| Switch | Acceptance test | Stop and restore if |
| --- | --- | --- |
| Weekly audit | Same revisions, exceptions, classifications, failure status and destination. Disable the old timer before enabling its replacement. | A repository disappears, private information is exposed or the old schedule still runs. |
| sOCRates | Retain App identity, installation scope, attempt ledger, pinned policy and publisher isolation. Reconcile one authorized canary through both readers. | A result is duplicated, attributed to the wrong head or missing after restart. |
| Mergeval | Run upgrade verification, confirm the approved artifact digest, restart and dry-run one authorized lane. Re-read target, head, approvals, discussions and CI immediately before a live action. Verify ordered parents and expected tree for a merge commit and check any mirror. | Target moved, recovered state differs, a write is uncertain or integration cannot be verified. |

On failure, stop the replacement, preserve its event log and compare the actual forge state against both ledgers. Reconcile every uncertain operation before resuming. Never retry a merge or publish solely because a request timed out. Restore the prior compatible build, configuration and reconciled state, then resume one writer from the verified cursor. If restoration would discard new actions or require reversing a landed change, hold for operator review. Prove a restart does not duplicate work.

## M4 - Retire old paths

After a normal run and a restart of each component, confirm independent releases, observer parity and rollback evidence. Update links, package consumers and operator instructions. Move open work with backlinks and publish redirects upstream. Archive only with explicit approval once old builds and tagged sources remain retrievable. Retire adapter code and compatibility readers under their [own exit criteria](languages.md). A repository move alone is insufficient.
