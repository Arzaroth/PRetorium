# Migration runbook

Follow the [coordinated cutover decision](decisions/DEC-20261231-f0a0a4-coordinated-cutover.md).
Build and rehearse in PRetorium. Keep skills, sOCRates and Mergeval frozen
through M4. Do not update managed baselines in any repository, including this
one. Keep using the checked-in root baseline while testing its successor in
disposable copies. Existing production services continue unchanged.

This plan grants no authority to import sources, publish, enroll a service,
deploy, change a baseline or delete a repository. Keep operational evidence,
credentials, backups and target lists outside Git.

## Source ledger

| Frozen on 2027-01-02 | Bring across | Leave in place |
| --- | --- | --- |
| [sOCRates, main](https://github.com/Arzaroth/sOCRates/tree/83f67f09a50b48e7fba60297e3d52a5bbc2fa560) · 111 files | Blood sources, tests, testkit, web UI and portable service definitions after clearance | Live configuration, keys, installation state, queues and caches |
| [Mergeval, master](https://github.com/Arzaroth/Mergeval/tree/23a23b592b3a3df0de883b65e732c4ca75a153fe) · 131 files | Blood engine, current Python adapter, tests, dashboard and [upgrade verification](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/.repo/verify_upgrade.py) | Active queues, approvals, policies, merge ledger and deployment state |
| [skills, master](https://github.com/Arzaroth/skills/tree/581f2b0a39523310922a89d705e79e8e61bff9ec) | 18 helper responsibilities, tests, baseline templates, workflows and scanner configurations | Agent guidance, install paths, permissions, Pandoc filters. Move inventory to private configuration at cutover |

TarsCI starts inside PRetorium. Its first workloads come from the skills
reference. There is no fourth upstream repository or service to transfer.

These are the reference revisions for the replay and every parity check.
Verify them again at import and cutover. Stop on drift and account for the
difference before accepting a new reference. The skills pin moved once before
the freeze, from e1654a3 to add two entries to its public inventory. No helper
changed. Compared with the original [sOCRates](https://github.com/Arzaroth/sOCRates/tree/03af8cd354fb3dfbcefa3da92a6e39ad8e20271f)
and [skills](https://github.com/Arzaroth/skills/tree/e81d8744efffed95d2347619ccab25a4abc94963)
snapshots, capture the review size limits and the full review that consumes
the last attempt. Updating this ledger does not update the installed baseline.

Preserve authors, original tags, issue and PR references and licence notices. Mergeval has an [MIT notice](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/LICENSE). The sOCRates snapshot has no licence. Its owner [granted MIT](decisions/DEC-20270102-fe909d-source-grant.md) for the code and artwork.

Neither repository has a tag or a release. Betterleaks found nothing in either full history on 2027-01-02.

## M0 - Freeze and capture

The [publisher](https://github.com/Arzaroth/sOCRates/blob/83f67f09a50b48e7fba60297e3d52a5bbc2fa560/src/report.blood#L91) emits `### sOCRates`. See [a public example](https://github.com/Arzaroth/sOCRates/pull/5). The [hosted merge check](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/engine/review.blood#L76) looks for `### Open Code Review` after checking the author and marker. Its [test fixture](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/tests/test_github.py#L108) uses the old name. The [skills reader](https://github.com/Arzaroth/skills/blob/581f2b0a39523310922a89d705e79e8e61bff9ec/skills/babysit-pr/scripts/ocr.py#L50) recognizes both. The hosted check can miss a legitimate report. This comparison alone cannot establish that a live merge failed.

[The fixtures](../contracts/review/README.md) reproduce the mismatch against the frozen programs. The hosted check also accepts truncated, contradictory and quoted reports under the old name. The missing heading currently hides that for new reports, so M1 has to read the whole report. See the [recorded differences](../contracts/review/differences.json). The imported Mergeval now uses [one shared reader](decisions/DEC-20270102-dc22b6-review-reader.md) that passes every case. The live service keeps the old one until the cutover.

| Synthetic input | Required result |
| --- | --- |
| Successful current report with either heading, correct issuer, marker and trusted status | Recognize the review. Evaluate all other gates independently. |
| Heading inside quoted or untrusted text, wrong author, repo, PR or head, malformed marker | Reject as evidence. |
| Skipped, missing, failed, incomplete, conflicting or baseline-only result | Block a required review. A failed execution consumes an attempt. |
| No reviewable file in the range | Spend no attempt and record no reviewed commit. Block a first review. Accept a follow-up that starts from a full review. |
| Replayed event, delayed result for a previous head, new push during evaluation | Deduplicate by execution ID. Re-read the current head. Never apply stale approval. |
| First execution failed without publishing a review, then a legitimate full review on the last attempt | Count both attempts. Recognize the full scope and no remaining follow-up. |
| Corrective push after a published first review | Require evidence of the exact delta from the reviewed ancestor. Never count that as a fresh review of earlier findings. |
| Size refusal before execution, or a request for a third execution | Record zero new executions. Keep the missing review visible. Never exceed two attempts per PR across sessions and pushes. |

Record the frozen results and label intended differences independently. In M1 implement reader compatibility inside PRetorium. Exercise both readers with the same corpus and the producer with golden outputs. Keep the existing marker while introducing a [versioned record](../contracts/review/README.md#the-record) with forge and repository ID, PR, base and head, issuer, run identity, outcome and reviewed range. Authenticate it against forge metadata and trusted configuration. A field in a comment cannot authenticate itself. Ignore unknown versions for authorization. Require all readers that will consume live reports to agree before resuming integration. Preserve support for earlier evidence until it has aged out.

## M1 - Import in reviewable parts

1. Import each layer in [the manifest](../tests/migration/imports.json) with its [filtered history](decisions/DEC-20270102-2127bf-import-history.md). Run `mise run rehearse-import` first. Scan the imported commits again and record the old-to-new commit mapping. Keep a verified private copy of each complete source repository. Block retirement if preservation obligations remain unresolved.
2. Keep a single root baseline. Compare nested workflows, skills, tests and tool pins explicitly. Port required checks into root jobs and keep publishing disabled. Carry no source deployment triggers or inherited credentials into PR jobs. Keep the first source layer mechanical. Change behaviour in later layers.
3. The two full trees together exceed 149 paths. The rehearsal on 2027-01-02 produced four layers that build and pass their upstream tests in place.

   | Layer | Files | Commits | Checked with |
   | --- | --- | --- | --- |
   | sOCRates service | 58 | 128 | 8 Blood tests and the sandboxed integration run |
   | sOCRates dashboard | 17 | 10 | Full upstream test script |
   | Mergeval service | 65 | 77 | 2 Blood tests, 77 Python tests at 98.70% line coverage |
   | Mergeval dashboard | 26 | 12 | Exporter test, 14 UI tests and build |

   Both sOCRates layers landed in one PR because their pages link to each other. The Mergeval layers stay separate to respect the review limit. All four were imported on 2027-01-02. [The commit maps](../tests/migration/commits/socrates-service.txt) pair every upstream commit with its imported copy.

   The Mergeval engine and adapter stay together because the Python suite drives both. The tests of its CI files stay behind.
4. Build from a clean checkout at the pinned compiler version. Compare CLI output, status names, event ordering, retry behaviour, previous configuration compatibility and packaged entry points. Run upstream suites against the imported versions. Require at least 98% whole-project production line coverage from the first implementation. Report missing instrumentation as a gap. Add a real comparison workload with the first measurable change.
5. Give each component a version namespace and pinned artifact digest. Test that changing only one leaves the others installable at their previous versions. Keep PRs against Mergeval on its existing authorized merge path. Enrolling PRetorium or enabling live merges for a new target requires a separate decision and dry run.

## M2 - Complete Gitruvius and TarsCI parity

Port the [helper inventory](languages.md#helper-inventory) with its regression
tests. Keep Gitruvius as the operator entry point. Exercise the pinned
TarsCI executable with comparison and scanning fixtures, including an
offline installation. Compare selected work, observations, output and exit
status with the frozen commands. A missing executable or incompatible
result must report failure. Preserve local fix claims and crash-safe
restoration of explicitly authorized forge settings. Keep the CLI read-only
by default. Check writes
against disposable GitHub and GitLab fixtures, including an interrupted request
and a repeated invocation. No test may change a live setting.

Run Gitruvius on [fixed inventory inputs](inventory.md) in read-only mode. Compare repository by repository. Replay review events and merge requests into separate disposable stores with recorded responses and no production credentials. Cover concurrent pushes, changed bases, expired approvals, timeouts, retries and restart after an ambiguous response. Compare intended effects, never send them. Stop on any unexplained eligibility difference, missing event or duplicate write.

## M3 - Complete the Blood implementation

Replace the Mergeval adapter boundary by boundary under the [language
constraints](languages.md). Exercise the previous and proposed systems against
identical histories and crash schedules. Compare SQLite contents, reservations,
actor identity, credentials visible to each process, event replay and intended
network effects. Require independent dry-run proof for a new policy or engine.
Any unproven runtime dependency blocks completion. No production Python remains
in the four programs at cutover. Verify compatibility with existing CI.
Keep distributed execution and result reuse out of the cutover criteria.

## M4 - Rehearse on isolated copies

Prepare the approved artifact set, private inventory and scheduler, skill
changes and every downstream baseline diff without applying them. Verify
clean installation, digest pins, offline use and repository-specific checks.
Upgrade and roll back Gitruvius and TarsCI separately against supported
versions of their counterpart. Exercise the [trusted workspace](architecture/platform.md#how-pretorium-checks-itself)
against a candidate that weakens its own checks. Rehearse a restart, a
partial fleet change and complete rollback with recorded events. Verify
historical exports before any repository becomes unavailable.

[One script](../tests/cutover/rollout.py) prepares every consumer change. It works on copies and needs a kit, the folder with the
checkouts and the public and private inventories:

```sh
mise run kit KIT
python3 tests/cutover/rollout.py KIT RESULTS CHECKOUTS fleet.json fleet.private.json --adaptations PATCHES --lint
```

It writes a patch for each project and a report. Keep the results outside Git, because they name private projects. A
project that calls the old scripts itself needs its own patch in the adaptations folder first. On 2027-01-02 all 14
managed projects moved to the pinned programs and back. [The record](decisions/DEC-20270102-bb306a-rollout-rehearsal.md) lists what that found.
The kit also writes `pins.json` for [sOCRates](../apps/socrates/README.md#approve-a-pinned-baseline), and the script compares every move with it.
Install it before the first project moves. Undo a move by reverting its commit. `baseline sync --rollback` brings back the current old templates, and most projects
are on slightly older ones. Two projects also get a file with reviewer limits, which the owner has to confirm.

PRetorium moves the same way, as the last project. It keeps the old scripts under `assets/baseline`, because its tests compare the
new programs with them. So it also needs a list of files that only name a script, `Arzaroth-PRetorium.mentions` beside its patch.

The weekly audit becomes a systemd timer on the operator's machine. The prepared units stay with the private recovery copies until
the owner chooses [their home](inventory.md). They run `gitruvius audit` twice, once through GitHub for the public inventory and once on local
checkouts for the private one. On 2027-01-02 a temporary unit gave the same 14 lines and the same failure status as the old script.
It reported a missing project and refused to send the private list to GitHub. The audit fails today, because most projects are on
older templates. Expect that until every project has moved. With every second public project moved, it reported the moved
ones as `OK` and named the files of the others.

The skills cleanup is a branch in a separate clone. It removes the 18 scripts, the templates, the project list and the weekly
workflow, and its skills run `gitruvius`. [A check](../tests/cutover/skills.py) compares every command in those pages
with the help text of a build:

```sh
python3 tests/cutover/skills.py GITRUVIUS SKILLS_CHECKOUT
```

On 2027-01-02 all 70 commands passed. Installing the old, the new and again the old skills in an empty home left no script
behind and brought all of them back. Three things outside that repository change in the same step:

- The permission rules of each agent name the old scripts. Replace them with `gitruvius pr`, `gitruvius forge`, `gitruvius release`,
  `gitruvius version` and `gitruvius docs`. The first one also covers `pr claim`, which writes a reservation and had to ask before.
- The owner's private agent instructions name `claim_fix.py`.
- Reservations and squash settings to restore live in new folders. Finish both before the switch.

Both services keep their state directory. [Old and new builds took turns](decisions/DEC-20270102-44086d-services-take-turns.md) on the same state without repeating a
review or a merge, so a switch and a rollback need no conversion. Copy Mergeval's state with `mergeval
backup`, because its database has a write-ahead log beside it.

[The export](../tests/cutover/history.py) saves what the old repositories hold and restores it. Keep the result with the private
recovery copies:

```sh
python3 tests/cutover/history.py RECOVERY Arzaroth/sOCRates Arzaroth/Mergeval
```

[The record](decisions/DEC-20270102-d9f43a-retired-history.md) has the results. The imported code builds and runs without the old addresses. `mise run replay`
and `mise run rehearse-import` still read them unless you name a restored copy with `--socrates` and `--mergeval`. About 20 links in
this handbook point at old revisions. Replace each with the imported file before a deletion. One private deployment repository
also names the old addresses.

[The delivery numbers of December 2026](../contracts/evaluation/README.md#delivery-before-the-cutover) are the baseline for
judging the result.

## M5 - Coordinated cutover

Use a single planned window. Reviewed PRs across forges can complete at
different times. Record which consumers still use the old version and ensure
their pinned inputs remain available throughout.

1. Recheck frozen revisions, grants, backups and restore results. Publish the
   separately approved artifacts and install the compatible Gitruvius and
   TarsCI pins. Verify offline operation before switching any writer.
   Restore the previous installation on failure.
2. Transfer sOCRates, then Mergeval, then the private audit schedule. Apply
   the checks below to each before proceeding.
3. Land the prepared skills cleanup through review. Remove the 18 Python
   implementations, migrated tests, baseline distribution, public inventory
   and scheduled audit workflow. Keep judgment, references, permissions and
   skill-specific assets. Use normal reviewed PRs for every prepared baseline
   change, including the root transition. Refresh installed skills after those
   changes land. Keep frozen installations and pinned dependencies usable
   until each refreshed installation passes its invocation and permission
   checks. Restore the frozen installation on failure.
4. Verify the complete system, including mirrors, offline installation and
   rollback readiness. Apply the retirement checks below.

Before step 2, pause merge intake and drain existing jobs, reconciling any
uncertain writes. Keep integration paused while switching the publisher.
Check the canary against the staged Gitruvius and Mergeval readers without
write credentials. After transferring Mergeval, confirm that the installed
readers used for integration agree on all outstanding reports. Keep any
incompatible caller out of service. Resume only after this check and the
authorized dry run succeed. Apply the same hold during rollback, including
when a frozen reader cannot interpret a newer report.

Before step 3, test a disposable installation of the prepared skills in each
target environment with the pinned CLI. Require successful invocations and
correct refusals under the existing permissions. Keep the cleanup blocked
if any installation still requires an unavailable helper.

For each switch, designate an operator and a rollback build. Record the old and new revisions and digests, config version, backup, event cursor and expected effects. Rehearse a restore. Replay outstanding events and compare again. Stop intake, drain pending work, stop the old writer and checkpoint state before starting its successor. Preserve incoming events for replay. Only one writer may own a responsibility at a time.

| Switch | Acceptance test | Stop and restore if |
| --- | --- | --- |
| Weekly audit | Same revisions, exceptions, classifications, failure status and destination. Disable the old timer before enabling its replacement. | A repository disappears, private information is exposed or the old schedule still runs. |
| sOCRates | Retain App identity, installation scope, attempt ledger, pinned policy and publisher isolation. Reconcile one authorized canary through both readers. | A result is duplicated, attributed to the wrong head or missing after restart. |
| Mergeval | Run upgrade verification, confirm the approved artifact digest, restart and dry-run one authorized lane. Re-read target, head, approvals, discussions and CI immediately before a live action. Verify ordered parents and expected tree for a merge commit and check any mirror. | Target moved, recovered state differs, a write is uncertain or integration cannot be verified. |

On failure, stop the replacement, preserve its event log and compare the actual forge state against both ledgers. Reconcile every uncertain operation before resuming. Never retry a merge or publish solely because a request timed out. Restore the prior compatible build, configuration and reconciled state, then resume one writer from the verified cursor. If restoration would discard new actions or require reversing a landed change, hold for operator review. Prove a restart does not duplicate work.

## Retirement checks

After a normal run and restart of each program, verify that every old writer
is idle and no uncertain write or in-flight review depends on the old service.
Retain compatibility readers until the last relevant evidence expires.

Preserve Git history and authorship, namespaced tags, release assets, issues,
discussions, PRs, reviews, verification records, decisions, licence notices,
deployment artifacts and database backups. Test recovery from private bundles.
Map historical links and prove that installs, workflows, badges, release URLs,
webhooks and App configurations work without the old repositories.

The intended final action is deletion of the old sOCRates and Mergeval source
repositories. Keep both Apps. Require separate explicit authorization after
verification. If any dependency, recovery gap or permission remains unresolved,
leave the repositories intact.
