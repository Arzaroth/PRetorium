# DEC-20270102-33e08e Approve more baselines in the settings

**Kind** ADR

**Status** active

**Who** The owner asked to rehearse the cutover. The maintainers found the gap and chose the format.

**When** 2027-01-02

**What** sOCRates reads approved baselines from `SOCRATES_PINS`, next to the two built-in profiles. Each one names every managed file with its mode and Git object, and the files that must be absent. `SOCRATES_BASELINES` still assigns a profile to each repository. Publisher and worker get the same value, and the worker uses only the paths. A file that must be absent passes only if the worker reports that it looked for it.

**Why** The approved objects were compiled into the program. A project on the pinned tools would have failed `OCR / baseline` until someone rebuilt and deployed sOCRates, and the objects contain the digests of the released tools, so they cannot be known in advance.

**Where** `apps/socrates/src/pins.blood`, `apps/socrates/src/config.blood`, `apps/socrates/src/github.blood`, `apps/socrates/src/worker.blood`, `apps/socrates/src/journal.blood`, `apps/socrates/compose.yaml` and `apps/socrates/deployment.env.example`.

**Tests** `apps/socrates/src/policy_tests.blood` refuses malformed, repeated and built-in names. `apps/socrates/testkit/integration.blood` reviews a PR on a matching and on a changed baseline.

**Evidence** On 2027-01-02 a move of the 14 managed projects changed files that neither built-in profile allows.

**Revisit** After the cutover. Remove the built-in profiles when no repository uses them.

**Alternatives** Compile the new objects in, which ties every baseline update to a release of sOCRates. Read a mounted file, which scan recordings would not contain. Trust the manifest of the PR, which a PR can edit.

**Consequences** The operator has to install the value that `mise run kit` writes. A project that moves fails the check until its profile changes, and its other open PRs fail until they contain the move.
