# TarsCI

<img src="../../art/TarsCI.png" width="96" alt="TarsCI">

TarsCI decides which checks a change needs and whether a recorded result can
be trusted. It answers questions today. It does not run workloads, store results or
replace any required check yet.

| Command | Question |
| --- | --- |
| `tarsci plan POLICY_FILE BASE_SHA HEAD_SHA` | Does this change need the check described by the policy? |
| `tarsci accept` | Does this result satisfy the requirement? |
| `tarsci qualify` | Does a proposed checker behave like the reference? |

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

## Check

```console
mise x -- apps/tarsci/check
```

[The tests](tests/test_tarsci.py) run every fixture through the built program and require
98% line coverage. [The verification contract](../../brain/architecture/verification.md)
describes the rest of the design.
