# DEC-20270102-5c5df0 Keep author identities with the operator

**Kind** ADR

**Status** active

**Who** The owner asked for private identities and for commits without credits of agents. The maintainers chose the file and the hook.

**When** 2027-01-02

**What** Add `gitruvius identity check` and `gitruvius identity apply`. They read the authors from a private file, choose one by repository address and write it to the local Git configuration. The rule against credits is a `commit-msg` hook in that configuration.

**Why** A new project commits before it has a remote, so a rule that matches the remote misses the first commit. The forge alone does not say which author applies, so an unclear match is refused. A hook in the configuration runs next to the hooks of the project and applies in every linked worktree, and nothing about it is tracked.

**Where** `apps/gitruvius/src/identity.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_identity.py` takes the expected results from `contracts/operations/baseline.json`. It commits without a remote, repairs a linked worktree that has other hooks, and searches the output and the tracked files for private values. It compares the cleaned messages with a second implementation.

**Evidence** About 190 generated messages come out the same in both implementations.

**Revisit** When an agent changes how it credits itself, because the rule knows the lines of Claude and Codex only.

**Alternatives** A file in `.git/hooks`, which replaces the hook of a project or is replaced by it. Conditional includes in the global configuration, which need the remote first. A check in CI, which would have to publish the identity.

**Consequences** Commits fail while `gitruvius` is missing from `PATH`. Git before 2.54 is refused, because it would ignore the hook.
