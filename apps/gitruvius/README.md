# Gitruvius

<img src="../../art/Gitruvius.png" width="96" alt="Gitruvius">

Gitruvius checks the rules of a repository. It runs in the root of a checkout and
covers the first commands of the [operator contract](../../contracts/operations/README.md).
Repositories keep using their own copies of the scripts until the cutover.

| Command | What it does |
| --- | --- |
| `gitruvius status [--base REF]` | Says in JSON what the checked out revision still has to prove before it is submitted. |
| `gitruvius decisions new SLUG [--adr]` | Creates a decision record to fill in and prints its path. |
| `gitruvius decisions index` | Lists the records by date. |
| `gitruvius decisions why TEXT` | Prints the records for a path, a term or an ID. |
| `gitruvius decisions audit` | Lists the files without a decision and the outdated guidance. Skips stored copies of replaced scripts. |
| `gitruvius decisions check [--base REF]` | Fails on the same gaps. With a base, every changed file also needs an updated record or a commit trailer. |
| `gitruvius review limits [--base REF]` | Checks the reviewers file, then the size of the branch. |
| `gitruvius baseline check` | Fails if a managed file differs from the baseline manifest. |
| `gitruvius baseline sync --from DIRECTORY [--apply] [--adopt] [--rollback] [--group-pr-checks \| --no-group-pr-checks]` | Lists the managed files that differ from the templates. `--apply` writes them, and `--adopt` also replaces local edits. |
| `gitruvius audit INVENTORY... --from DIRECTORY (--root DIRECTORY [--worktree BRANCH] \| --remote)` | Compares every repository of an inventory with the templates and its tool pins. |
| `gitruvius identity check \| apply [--as IDENTITY \| --repo REPOSITORY]` | Compares the commit author and the commit rule of this repository with your settings, or applies them. |
| `gitruvius identity message FILE` | Removes the credits of agents from a commit message. Git calls it once the rule is applied. |
| `gitruvius brain check [--base REF] [--audit]` | Fails on a broken link, an unreachable page or a feature page without sources. With a base, a change also needs its mapped pages updated or a commit trailer. `--audit` lists the pages to read again. |
| `gitruvius docs scope [--since REF \| --full]` | Lists the files of the last merged branch, the last commit or the given range. |
| `gitruvius docs impacted [--since REF \| --full]` | Lists the documents that name a changed file. |
| `gitruvius docs markers` | Lists the documents that state when they were last updated. |
| `gitruvius docs links [--docs FILE]` | Lists the links and source paths that no longer exist. |
| `gitruvius version discover` | Lists the release skill, tasks, scripts and tools the repository already has. |
| `gitruvius version locations VERSION` | Lists the files that hold a version and how each one changes. |
| `gitruvius version verify VERSION` | Fails while a file to edit still holds the old version. |
| `gitruvius release preflight TAG` | Tells whether pushing the tag starts a workflow that creates a release. |
| `gitruvius release watch TAG [--repo OWNER/NAME] [--timeout S] [--interval S] [--grace S]` | Waits until the release exists, a workflow fails or nothing started. |
| `gitruvius forge show [--repo REPOSITORY]` | Prints the forge, the address and whether its tool is logged in. |
| `gitruvius forge credentials [--repo REPOSITORY]` | Lists the other accounts for that host, without their tokens. |
| `gitruvius forge squash show --repo REPOSITORY` | Prints how a GitLab project squashes and merges. |
| `gitruvius forge squash set --repo REPOSITORY --value VALUE` | Sets it to `never`, `always`, `default_on` or `default_off` and remembers the first value. |
| `gitruvius forge squash restore [--repo REPOSITORY]` | Puts every changed project back, or the named one. |
| `gitruvius forge squash pending` | Lists the projects to put back and fails if there are any. |
| `gitruvius pr find BRANCH [--repo REPOSITORY]` | Prints the number of the open PR for a branch. |
| `gitruvius pr status NUMBER --repo REPOSITORY [--publisher ACCOUNT]` | Says in JSON what a PR still needs before it can be merged. Exits with 0 once nothing is missing. |
| `gitruvius pr show NUMBER --repo REPOSITORY` | Prints the state, head, checks and thread counts as `key=value` lines. |
| `gitruvius pr threads NUMBER --repo REPOSITORY [--unresolved]` | Prints each review thread as one JSON line. |
| `gitruvius pr reviews NUMBER --repo REPOSITORY` | Prints the reviews and comments as JSON lines, oldest first. |
| `gitruvius pr outside NUMBER --repo REPOSITORY [--after TIME]` | Prints the CodeRabbit findings that open no thread. |
| `gitruvius pr approvals NUMBER --repo REPOSITORY` | Prints the approvals and requested changes as JSON lines. |
| `gitruvius pr body NUMBER --repo REPOSITORY` | Prints the description. |
| `gitruvius pr review-status NUMBER --repo REPOSITORY` | Tells whether CodeRabbit is reviewing the head now. |
| `gitruvius review evidence NUMBER --repo REPOSITORY --publisher ACCOUNT` | Tells whether the hosted review of the head is complete and has findings. |
| `gitruvius security scan [--base REF]` | Lists the secrets, unsafe workflows and vulnerable dependencies that a branch adds. |
| `gitruvius evidence scope [--base REF --head REF]` | Prints `run=yes` if the change affects the measured workload, and the Node version it needs. |
| `gitruvius evidence compare [--base REF --head REF]` | Measures the workload before and after the change and writes `comparison.json`. |
| `gitruvius pr claim NUMBER --repo REPOSITORY --head COMMIT --goal TEXT` | Reserves one head of a PR for the session that fixes it. Fails if another session has it. |
| `gitruvius pr watch NUMBER --repo REPOSITORY [--expect-branch BRANCH] [--reviewers NAMES] [--after TIME] [--ignore NAMES] [--timeout S] [--interval S]` | Waits until a PR needs somebody and prints one verdict. |
| `gitruvius pr create --repo REPOSITORY --head BRANCH --base BRANCH --title TITLE [--body-file FILE] [--draft]` | Opens a PR and prints its number. |
| `gitruvius pr set-body NUMBER TEXT --repo REPOSITORY [--drop-bot-sections]` | Replaces the description and keeps what CodeRabbit wrote in it. |
| `gitruvius pr comment NUMBER TEXT --repo REPOSITORY` | Posts a comment. |
| `gitruvius pr reply NUMBER THREAD TEXT --repo REPOSITORY` | Answers a review thread of that PR. |
| `gitruvius pr resolve NUMBER THREAD --repo REPOSITORY` | Resolves a review thread of that PR. |
| `gitruvius pr review-comment NUMBER TEXT --file FILE --line LINE --repo REPOSITORY` | Comments on a line of the diff. |
| `gitruvius pr trigger NUMBER [coderabbit \| coderabbit-full] --repo REPOSITORY [--force]` | Asks CodeRabbit for a review, unless it is already reviewing the head. |
| `gitruvius pr merge NUMBER --head COMMIT --repo REPOSITORY [--squash] [--keep-branch]` | Merges exactly that commit and deletes its branch. |
| `gitruvius pr rebase NUMBER --repo REPOSITORY` | Asks the forge to update the branch. |
| `gitruvius pr refresh-diff NUMBER --repo REPOSITORY` | Closes and opens a GitLab merge request again so that it computes the diff. |

Both `status` commands list one entry in `steps` for everything a revision needs. `state` is `met`, `waiting`, `defect`,
`decision` for something a person has to decide, `required` for a check that keeps no record, or `unknown`. `who` can change
it, `reason` says why it is open and `command` is the next command to run, if Gitruvius has one. `next` names the step
to take first. Neither command changes anything. `ready` is no consent to merge. The hosted review only counts
if `--publisher` names the account that posts it.

`review evidence` reads the newest review that `ACCOUNT` published on GitHub and starts none. `result` is `clear`,
`findings`, `incomplete` with a reason, or `skipped` if the review had no file to read. The exit statuses are 0, 1, 2
and 3 in that order. It applies the same [rules](../../contracts/review/README.md#the-shared-reader) as Mergeval. A
follow-up needs a full review before it, and a review stops counting after the PR moves to an older base.
`moved` means that the head or the base changed during the command, so ask again. GitHub lists at most 250 commits of a PR.
In a longer one, a follow-up after the last listed commit is `incomplete`.
[`src/reader.blood`](src/reader.blood) is a copy of the [shared reader](../../libs/review/reader.blood).

The `security` and `evidence` commands hand the work to [TarsCI](../tarsci/README.md). `.repo/baseline.json` has to pin
its version and SHA-256 digest under `tools`, which needs version 3 of the manifest. Gitruvius runs the first `tarsci` on `PATH` with
that digest, and nothing if there is none. It also refuses an answer in a format it does not know. These commands run
code of the project, `security scan` only its scanners. They end with 1 for a finding and for a failure, and the messages tell which.
`evidence` takes its commits from the variables `BASE` and `HEAD` if an option is missing. In GitHub Actions, `compare`
also adds the numbers to the summary of the job.

Only `decisions new`, `baseline sync --apply` and `evidence compare` write to the checkout. `identity apply`
writes to its Git configuration. The `forge` and `pr`
commands, `review evidence`, `release watch` and `audit --remote` contact a forge through `gh` or `glab` and its login.
The ten commands from `pr create` to `pr refresh-diff` change a PR, and `forge squash set` and `restore` change a
project. The others only read the forge. The exit status is 0 for success, 1 for a refusal or an empty result and 2
for a command Gitruvius does not know. An incomplete repository address ends with 64. The release commands also use
2 when the tag starts nothing and 3 when time runs out.

Output and exit codes match the frozen helpers. Only the wording differs when a date, a
JSON file or a Git call is invalid, or when a file cannot be read.
Two cases are stricter: a date must be written as `YYYY-MM-DD`, and OCR must report its file
count as a number. Windows is not supported yet.

Gitruvius reads Markdown with a CommonMark parser, where the helpers approximate it.
The handbook check therefore ignores links inside comments and HTML blocks, and the
outer link of two nested ones. `docs links` also ignores links inside code blocks. It
looks up a link that starts with `/` from the root of the repository. `docs` commands run in the
current directory and have no `--dir` option. They read only documents inside the
checkout and count every file of a repository with a single commit as changed.

`release preflight` follows GitHub's rules for tag patterns, where `+` repeats the character
before it and `!` excludes a tag. It also lists workflows that every push starts. Only
an action or a command of a job counts as a release step, not a comment.
`release watch` looks at the latest run of each workflow. It reports a failure once no
other run is in progress, and a skipped workflow is no failure. It gives up after three
failed requests in a row. `version` commands skip binary files, and `stage` is no longer
taken for `tag`.

`baseline sync` and `audit` compare with the templates in the directory `--from` names, here
[`assets/baseline`](../../assets/baseline). `baseline sync` checks every path before it writes
the first file. It refuses local edits, unmanaged files, symbolic links and a manifest from a
newer version. If a `tools.json` lies next to that directory, the sync moves the repository to version 3 of the
manifest. It then pins the tools named there and deletes the scripts they replace. It keeps every file in place if one of those
scripts has local edits or if a project file still uses one. An interrupted sync can run again. `--rollback` goes back to
version 2 and needs templates with the same scripts. In version 3, `baseline check` also fails for a deleted script that
is back and for a tool that is missing or is another build. `mise run kit DIRECTORY` puts templates, programs, digests and the previous
templates into one folder, where `baseline` and `previous/baseline` are the two directories to name. `audit` changes nothing. An inventory of private repositories must be a separate
file with a `private` key, and works only with `--root`.

`identity` reads your authors from `~/.config/gitruvius/identities.json`, or from the file `GITRUVIUS_IDENTITIES` names:

```json
{
  "work": {
    "name": "Ann Example",
    "email": "ann@example.com",
    "attribution": false,
    "repositories": ["github.com/example/*"]
  }
}
```

`identity apply` picks the one whose `repositories` cover `origin`, or the address after `--repo` if there is no remote yet.
A full address goes before `OWNER/*`. If none or several match, it changes nothing and asks for `--as`. It remembers the
choice. With `attribution` set to `false`, a Git hook removes the lines that credit Claude or Codex from the end
of each commit message. The hooks of the project still run. This needs Git 2.54 and `gitruvius` on `PATH`. No
message of `identity` shows a name or an address.

A repository is `HOST/OWNER/NAME`, a remote URL, or `OWNER/NAME` on the host of `origin`. A
command that takes a number needs `--repo`. For a host other than `github.com` and
`gitlab.com`, Gitruvius asks `gh` and then `glab` whether it has a login there. `--forge github`
or `--forge gitlab` answers that instead.

`--as ACCOUNT` uses a token from `~/.config/gitruvius/credentials`, or from the file
`GITRUVIUS_CREDENTIALS` names. Each line holds an account, a host and a token. Gitruvius never
changes the account on its own, and refuses a file that other users can open.

`pr threads` knows a bot by its account type, where the helper goes by the name. On GitLab, a
thread that starts with a command to CodeRabbit counts as soon as somebody answers it. Text
such as `x < limit` stays in the findings of `pr outside`.

A command that changes a PR needs the whole address, with the host. It sends its request once.
Exit status 1 means the forge refused. Status 4 means the reply was lost and reading the PR did
not show whether the change happened, so look before you repeat it. `TEXT` can be `-` for the
standard input, or `--body-file FILE` in its place. Gitruvius refuses a lone path as the text,
and ends with 3 for text that asks a reviewer to spend credits.

`pr merge` keeps the branch when it has newer commits or belongs to a fork.

`pr claim`, `pr watch` and `forge squash` remember things in `~/.local/state/gitruvius`, or in the
folder `GITRUVIUS_STATE` names. `forge squash set` writes the first value down before it changes the
project, so `restore` still works after a crash. A change the forge refused leaves nothing to restore.

`pr watch` never posts and never changes the account. It ends with one line such as `verdict=review_done`:

| Verdict | Exit status |
| --- | --- |
| `merged`, `closed`, `conflict`, `ci_failed`, `base_moved`, `human_activity`, `new_threads`, `approved`, `review_done`, `review_skipped`, `review_unread` | 0 |
| `giveup`, after five failed reads or on a PR from another branch than `--expect-branch` | 2 |
| `still_waiting`, when the time runs out | 3 |
| `rate_limited`, with the time CodeRabbit gave | 4 |
| `review_failed` | 5 |

`--reviewers` takes `coderabbit`, `human` for an approval, or `none`. `--after` is the time of the last push. Without
it, a verdict carries `stale_risk=1` unless it names the head. `--timeout 0` looks once. A failed check counts once
for each head, and a moved base only if it touches files of the PR. `review_skipped` gives the reason:
`too_many_files`, `auto_reviews_disabled` or `not_automatic`, such as for a draft. Ask with `pr trigger` then.

`pr watch` and `pr outside` read both layouts of CodeRabbit's reviews, the one until the end of 2026 and the one since. Only the account `coderabbitai` counts as CodeRabbit.

## Check

```console
mise x -- apps/gitruvius/check
```

[The tests](tests/test_gitruvius.py) run the frozen helper and the built program on the
same repositories and compare their answers. [The handbook cases](tests/test_handbook.py) add 256
recorded Markdown documents. The `docs`, `version` and
`release` helpers are not part of this repository, so [their](tests/test_docs.py)
[cases](tests/test_releases.py) state the expected answers. The check downloads three pinned
Blood packages the first time and requires 98% line coverage.
