# Changelog

## Unreleased

- Gitruvius says in one JSON answer what a checkout or a PR still needs, who can act and which command comes next.
- Gitruvius commits as the author your private settings name for a repository, even before it has a remote. A Git hook can remove the credits of agents from commit messages.
- Gitruvius can replace the copied baseline scripts of a repository with pinned tools, and bring the scripts back. It deletes no script that has local edits or is still used.
- Gitruvius scans a branch and compares a workload with the TarsCI build that the repository pins. It refuses any other build.
- TarsCI measures a workload before and after a change with the project's existing scenario. It no longer needs GNU time.
- TarsCI scans a branch for secrets, unsafe workflows and vulnerable dependencies. It tells new findings from existing ones like the root script, and answers in JSON.
- Gitruvius tells whether the hosted review of a PR is complete and has findings, by the same rules as Mergeval.
- Gitruvius waits for reviews, checks and people on a PR, reserves a PR head for one session and sets how a GitLab project squashes. It can always put the setting back.
- Gitruvius reads the new layout of CodeRabbit reviews, where the old script sees none and waits until its time runs out.
- Gitruvius opens, answers and merges PRs. A merge names the reviewed commit, and a lost reply is checked instead of sent again.
- Mergeval accepts CodeRabbit reviews in their new layout, where the live service sees no verdict and keeps the merge blocked.
- Gitruvius reads PRs on GitHub and GitLab: state, checks, review threads, comments and approvals. It reads every page, where the old script stopped after 100 threads.
- Gitruvius installs and updates the shared baseline from its templates, and audits every repository of an inventory locally or through GitHub.
- Gitruvius finds where a version is written, tells whether a tag starts a release and waits for the result. It follows GitHub's rules for tag patterns, which the old script got wrong.
- Gitruvius checks the handbook and finds the documents a change touches. It reads Markdown like GitHub does, so a link in a comment or a code block no longer counts.
- Added Gitruvius with the commands for decision records, reviewer limits and baseline integrity. They answer like the scripts they will replace.
- sOCRates posts a lost review status again on its next scan. Mergeval's dashboard shows a merge that GitHub has not confirmed.
- Mergeval and sOCRates can record their decisions. A replay compares another version on the same input without network access. Recording is off by default.
- `mise run package` builds one program from its own sources and prints its version and digest.
- Reviews end with a versioned record of the repository and the reviewed ranges. A review no longer counts after its PR moves to a base with unreviewed commits.
- Added TarsCI with three read-only commands that plan a check, judge a recorded result and compare a proposed checker with a reference.
- sOCRates no longer spends a review attempt when a range has no reviewable file. A documentation commit after a full review keeps the PR mergeable.
- Mergeval reads the complete hosted review under both published names. Truncated, contradictory, quoted and outdated reports no longer count. The live service is unchanged.
- Imported the Mergeval service and dashboard with their history. The PR comparison measures the programs a change touches. The merge workflows stay with the live service.
- Imported the sOCRates service and dashboard with their history. Root CI runs their complete check. The live service still deploys from its own repository.
- Added nine defects with correct twins and six traces of agent friction. One reproducer per pair proves both labels.
- Mapped every command of the frozen helpers to Gitruvius with its authority. Recorded refusal cases, two unsafe merge behaviours and a draft of the next baseline manifest.
- Defined the answers TarsCI has to give for selection, results and proposed checkers. Recorded three changes the current selector misses.
- Cleared sOCRates for import under MIT. Added a rehearsal that imports both services with their history and runs their tests.
- Added review evidence fixtures and a replay against the frozen publisher and readers. They reproduce the heading mismatch and show which invalid reports the merge check accepts.
- Adopted the black and ivory Paradox mark for TarsCI.
- Added TarsCI as the fourth planned program. Defined how it will run checks, report evidence and qualify results for reuse while Gitruvius keeps the operator commands.
- Added plans for paired demonstrations, checks against the original task, quota reserves for urgent work and measurement of human interruptions.
- Planned task recaps with video evidence, ready-to-use test scenarios and a human acceptance check before GitHub Release publication.
- Defined the engineering vision, shared workspace checks, planned self-verification and coordinated migration. Added experiments for independent review, skill evaluation and integration throughput.
- Established the MIT project, its artwork and the migration plan for sOCRates, Mergeval and Gitruvius. Existing deployments are unchanged.
