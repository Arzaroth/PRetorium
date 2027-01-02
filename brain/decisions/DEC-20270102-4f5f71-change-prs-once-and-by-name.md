# DEC-20270102-4f5f71 Change a PR once and by its full name

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order and the operator contract. The maintainers chose what each command checks first.

**When** 2027-01-02

**What** Add the `pr` commands that write. Each one needs the host and the repository. A merge needs the reviewed commit and passes it to the forge. A change is sent once. When the reply is lost, Gitruvius reads the PR and ends with code 4 if that does not settle it. After a merge on GitHub it deletes the branch only if the branch still ends at the merged commit. GitHub checks that in the same request.

**Why** The frozen helper merges whatever head is current. It reports a lost reply as a failure, which invites a second attempt. After merging a PR from a fork it deletes the branch of the same name in the target repository. On GitHub it answers any thread ID, whichever PR was named.

**Where** `apps/gitruvius/src/change.blood`, `apps/gitruvius/src/forge.blood`, `apps/gitruvius/src/pull.blood`, `apps/gitruvius/src/reviewer.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_change.py` checks every request against fake forge tools, with refusals, lost replies, forks and newer commits. It replays the recorded operator cases. `apps/gitruvius/tests/test_forge.py` holds the fake tools and `apps/gitruvius/tests/test_gitruvius.py` passes typed text to the program.

**Evidence** The recorded operator cases for merges, refused writes, paid requests and paths as comments give the required results. The writes ran only against the fake tools.

**Revisit** When an operator needs a write that was lost to be settled for comments too.

**Alternatives** Repeat a request with an idempotency key, which neither forge offers. Allow paid requests behind an option, which an agent could set.

**Consequences** Gitruvius cannot post a request that spends credits. The owner does that on the forge.
