# DEC-20270102-fc642e Answer what a revision still needs

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the states and the two commands.

**When** 2027-01-02

**What** Add `gitruvius status` for a checkout and `gitruvius pr status` for a PR. Both answer in JSON with one entry for each requirement: its state, the reason, who can change it and the next command.

**Why** An agent had to combine the answers of several commands and guess who can act. Waiting for a check, a defect, a decision of a person and a missing fact need different reactions. The answer never includes consent. Once nothing is missing, it names the merge command as a decision of the operator.

**Where** `apps/gitruvius/src/status.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_status.py` covers each state on GitHub, GitLab and a checkout. `apps/gitruvius/tests/test_reading.py` runs every reading command on a repository that is mounted read-only and expects the same answer as without the mount. It also expects an error from every writing command when the repository or the forge refuses the write. A new command fails the test until it is listed as one or the other.

**Evidence** The 35 reading commands changed no file, not even in the Git directory, and sent no write to the forge.

**Revisit** When TarsCI keeps records of its runs, because a required check could then be met.

**Alternatives** One flag for JSON on every command, which leaves the combination to the caller. A single yes or no, which hides who has to act.

**Consequences** `gitruvius status` is never ready, because nothing records that a scan or a comparison ran.
