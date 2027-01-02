# Human acceptance before a GitHub Release (planned)

Suppose two PRs add a filter and an export button. Each passes review. Does
the export contain only the filtered rows? A screenshot shows the filter.
A short recording can show the user applying it, exporting, then opening
the file. Include the expected rows and the actual file so the reviewer
can check the result.

## One recap issue per task

Start with agent work in repositories that opt in. Trusted repository policy
defines which changes need acceptance. Record task membership at submission
and preserve it through integration. A missing label or an edited issue body
cannot remove a PR from scope.

At task completion, have someone independent of the builders check the
combined result against the original requirements. The coordinating agent
opens or updates one GitHub issue with links back from every contributing PR.
Keep the decision and the ways to verify it at the top.

- The requested outcome, observed behavior, decisions made and how to undo the change.
- All contributing PRs, the tested revision or build, environment and reproduction steps.
- [Before and after evidence](#show-the-same-case-before-and-after) with synthetic data. Keep sensitive evidence private.
- Who ran each check, what passed or failed, what nobody tried and how the human can repeat it.

## Show the same case before and after

Choose the reference when agreeing on the [task outcome](agents.md#preserve-intent-across-prs).
For a multi-PR task, keep the build before the first change. Comparing only
the last two PRs can hide a regression introduced earlier. Preserve the
recording, build identity and scenario so the reviewer can compare both
results without reconstructing the old state on a live system.

Run the same actions on both builds with matching data, configuration and
environment. Label the expected outcome and both observations. Pair short
videos for interactions, screenshots for visual changes, traces for services
or measurements for performance work.

- For a fix, reproduce the failure on the reference and show the corrected
  result on the candidate. Keep the reproducer as a regression test.
- For a new feature, show what the user could do at the same starting point
  before the feature existed. For a refactor, show which outcomes stayed equal.
- If an intermittent fault never reproduces, say so. If the builds require
  different inputs, explain the difference. Flag missing or incomparable
  evidence for a decision under the [acceptance rules](#what-the-human-decides).
  A successful run alone cannot establish that the change fixed the fault.

## Try it yourself

Put **Watch** and **Try it yourself** together. The recording can be enough
when policy allows evidence review. If the video makes you wonder what
happens with zero matches, open the export screen with the sample records
already loaded and the filter applied. Change the filter, export, then
reset to the starting state. Skip checkout, installation, test account
setup and navigation through unrelated screens.

Start on the candidate and let the reviewer switch to the reference.
Restore each recording's pinned build, configuration, seed data and starting
step from its saved recipe. For a service or CLI, offer one action to start
a disposable fixture paused before the operation. Let the reviewer change the inputs
and inspect the result.

The project supplies the scenario. TarsCI checks the build and scenario
identity and runs it in isolation. Gitruvius reports whether the trial is
available. Give each reviewer a fresh session with synthetic data, limited
access and automatic cleanup. Keep production credentials and live writes
out. Recreate expired sessions on demand from the pinned recipe. If the
build or data cannot be reproduced, show why and let the reviewer request
a fresh demonstration. Never substitute the latest build silently.

Measure time from choosing **Try it yourself** to the first meaningful
interaction, including startup. Count failed launches and abandoned trials.
Opening a preview or playing a video never records a test or an acceptance.

## What the human decides

Record an explicit decision by an authorized human against the task scope,
tested changes and evidence version. Keep the actor, time and history.
An issue closure, a bot comment, a PR approval or green CI alone cannot
establish acceptance.

| Human decision | What the release record says |
| --- | --- |
| I tested it | Name the scenarios the human ran and their results. |
| I reviewed the evidence | Identify the recording, screenshots or trace reviewed. Credit execution to whoever ran the test. |
| I accept a testing gap | Name the missing test and the reason. Allow this only where policy permits. Keep the gap visible in the release summary. |
| I need changes | Block the task until the result is corrected and the human accepts it again. |

Record mixed results per scenario. Require explicit acceptance of the task
as a whole. A human cannot waive a mandatory test, failed check or required
hands-on validation through the recap.

For example, "I watched the agent export two matching rows. I tried zero
matches myself. Nobody tried a large file." If the large file is a required
case, the release stays blocked.

## Check the release before publication

1. Gitruvius previews the exact component, previous release, proposed commit
   and artifact digests without writing. For an initial release, account for
   the full component history. Derive included changes from trusted history
   and build inputs, including shared code. Resolve every covered change to
   its PRs and tasks. Block on unknown scope or missing links. Require
   acceptance of the complete task, including work in other components.
   For this component check that the build contains all its required changes
   and works with the versions of its peers that will be in use.
2. Show each blocking task with its issue, reason, next action and who can
   take it. Recheck acceptance after changes to the task, evidence or policy.
   If a later change could alter the tested outcome, repeat the affected
   checks and renew acceptance. Treat unknown impact as affected.
3. Require separate permission to publish. The trusted workflow must order
   changes to acceptance and the final decision to publish through the same
   authority. In one atomic operation, verify the exact inputs and current
   decisions and commit to one publication. Missing, stale, withdrawn or
   unverifiable acceptance blocks that operation. Show this cutoff to the
   human. A later withdrawal raises an alert for the release owner and
   blocks future attempts. It cannot recall a write already committed.
   Keep the decision summary with the release. Acceptance grants no merge
   or deployment rights.

An advisory CLI check alone cannot enforce this rule. Before claiming
enforcement, restrict publication to the checked path and demonstrate that
direct publication and publishing an existing draft cannot bypass it.
Keep deployment and agent scheduling outside PRetorium.

## Acceptance tests for the plan

- Record an export that ignores the filter, then one that honors it. Reject
  a comparison where the second fixture contains only matching rows. Both
  implementations would pass that demonstration.
- Start with a reviewer who has no checkout. Open the recorded scenario,
  change the filter, reset and recover an expired session. Verify the same
  starting rows and build each time. Refuse a mismatched build.
- Include two tasks in one release. Accepting one leaves the second blocking.
  An unrelated task outside the release has no effect.
- Accept a task spanning a CLI and a service. Allow the CLI to ship alone
  when it works with the deployed service. Block a missing CLI change or
  a dependency on an unavailable service version.
- Pause after preview. A withdrawal recorded before the publication cutoff
  must prevent the write. A withdrawal just after it must alert the owner.
- Merge a follow-up that changes the export after the human watched the video.
  Reject the old decision, even if the recap issue is closed.
- Omit the export PR, remove its issue link or substitute a bot's acceptance.
  Each case blocks publication. A complete, accepted release still waits for
  an authorized publish action.

## Sources

- [Task acceptance decision](../decisions/DEC-20261231-3d45d5-task-acceptance.md)
- [Candidate evidence](verification.md) and [program authorities](platform.md)
- [Delivery milestones](../../ROADMAP.md#m6---enforce-delivery-rules)
