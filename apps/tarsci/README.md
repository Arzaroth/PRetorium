# TarsCI

<img src="../../art/TarsCI.png" width="96" alt="TarsCI">

TarsCI decides which checks a change needs and whether a recorded result can
be trusted. It also scans a branch for secrets and new defects. It does not store results or
replace any required check yet.

| Command | Question |
| --- | --- |
| `tarsci plan POLICY_FILE BASE_SHA HEAD_SHA` | Does this change need the check described by the policy? |
| `tarsci accept` | Does this result satisfy the requirement? |
| `tarsci qualify` | Does a proposed checker behave like the reference? |
| `tarsci scan [BASE]` | Does this branch add a secret, an unsafe workflow or a vulnerable dependency? |

`accept` and `qualify` read one JSON document from standard input. Every answer
is one line of JSON. The exit status is 0 if work can continue, 1 for a refusal
and 2 if no answer was possible. [The fixtures](../../contracts/verification/README.md)
show the documents and the expected answers.

Load the policy, the requirement and the reference from the approved
revision, never from the candidate. `plan` needs the complete Git history and refuses a
shallow clone. A path that no rule covers selects the check. A rule ending in
`/` covers a directory. Write rules the way Git lists paths, without `./` or `..`.

`accept` cannot authenticate anyone. Before asking, establish who attested to the run, how
old it is and the digest of the stored artifact, and pass them as `observed`. Never
copy them from the result.

## Scan

`scan` runs Betterleaks, Semgrep, actionlint, zizmor and Trivy from `PATH`, with the rules in `.repo/`. It needs a
clean checkout with the complete history. Without `BASE` it searches every commit and reports everything it finds.

With `BASE`, secrets and code rules cover the commits since then. Workflows and dependencies are scanned in both
commits, and a finding the base already has only counts as `existing`. It stays the same finding when lines move, a step
gets a name, an ID or a time limit, or a file is renamed. Where several steps could match, it counts as new.

The answer lists each finding with its tool, place and rule, never the text of a secret. An actionlint
message is withheld if the branch adds a secret or the search for secrets failed. `scan` is `clean`, `findings`
or `incomplete`. A scanner that is missing, fails or answers badly is a problem and leaves the scan incomplete, with exit
status 2 even if there are findings. A file that Semgrep could not finish is only a warning.

actionlint, zizmor and Trivy read copies of the committed files and ignore their own configuration in the repository. File
names and workflows must be UTF-8.

## Check

```console
mise x -- apps/tarsci/check
```

[The tests](tests/test_tarsci.py) run every fixture through the built program and require
98% line coverage. [The scan tests](tests/test_scan.py) use fake scanners. [Their fixture](tests/workflows.json) holds 109 workflow
edits with the lines the frozen script matched. [The verification contract](../../brain/architecture/verification.md)
describes the rest of the design.
