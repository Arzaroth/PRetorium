# DEC-20270102-e81b05 Start Gitruvius with the repository rules

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the first commands and the location.

**When** 2027-01-02

**What** Build Gitruvius as a program in its own package, next to the other three. Start with decision records, reviewer limits and baseline integrity. Keep the output and exit codes of the frozen helpers. Give it no network access.

**Why** Every managed repository runs these three helpers, they need no forge and the frozen versions can judge each answer directly.

**Where** `apps/gitruvius/package.blood`, `apps/gitruvius/src/*.blood`, `apps/gitruvius/check` and `workspace.blood`.

**Tests** `apps/gitruvius/tests/test_gitruvius.py` gives the same repository to the frozen helper and to the program, then compares output, errors and exit codes. `apps/gitruvius/tests/run` runs the cases in parallel and requires 98% line coverage.

**Evidence** Over the 20 local repositories tried, 118 of 120 answers were identical. The other two differ only in the wording of an error.

**Revisit** When Gitruvius talks to a forge or the frozen helpers leave this repository. The tests then need recorded answers.

**Alternatives** Start with the PR commands, which matter more but need a forge library first. Use a separate `cmd` directory for one program.

**Consequences** The Python helpers still run every required check. Two implementations of the same rules exist until the cutover.
