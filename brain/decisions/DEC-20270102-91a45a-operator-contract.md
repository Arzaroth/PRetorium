# DEC-20270102-91a45a Define the operator commands before porting them

**Kind** ADR

**Status** active

**Who** The owner approved the plan through M0. The maintainers chose the command names, authorities and cases.

**When** 2027-01-02

**What** Give every frozen helper command one destination in Gitruvius with a stated authority. Require the expected head for a merge. Read the PR back after a lost reply and report an unknown outcome separately. Draft a baseline manifest that pins tools and records retired copies.

**Why** A hand-written list could drop a command unnoticed. The frozen merge accepts any current head and reports a lost reply as a failure, which invites a second write.

**Where** `contracts/operations/commands.json`, `contracts/operations/cases.json`, `contracts/operations/baseline.json`, `contracts/operations/observed.json`, `tests/contracts/operations.py`, `tests/contracts/surface.py` and `tests/contracts/replay.py`.

**Tests** `tests/contracts/test_operations.py` compares the command map with the frozen parsers and every case with its recorded run. The replay task repeats both against the pinned helpers.

**Evidence** The `difference` fields in `contracts/operations/cases.json`. DEC-20261231-f0a0a4 keeps the helpers frozen until the cutover.

**Revisit** When M2 implements a command, a helper pin moves or the baseline manifest gains a field.

**Alternatives** Keep one command per script. Unify the exit codes now. Merge the current head and rely on branch protection.

**Consequences** Callers of the merge command must pass the reviewed head. The baseline cases have no implementation to run against until M2.
