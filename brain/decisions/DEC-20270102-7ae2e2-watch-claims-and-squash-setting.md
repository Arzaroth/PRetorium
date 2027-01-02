# DEC-20270102-7ae2e2 Watch claims and squash setting

**Kind** Rule

**Status** active

**Who** The owner approved the M2 order and the operator contract. The maintainers chose the state files and the differences from the helpers.

**When** 2027-01-02

**What** Add `pr watch`, `pr claim` and `forge squash`. The watch only reads the forge. A claim is one file for each PR head, created only if it does not exist. The original squash setting is written down before the change and deleted once it is back. If the setting changes twice, the first value counts.

**Why** The frozen watch keeps old code for requesting reviews and changing accounts, which its command line already refuses. It takes any decisive review for an approval, also a request for changes. The frozen squash helper replaces the remembered value when the setting changes twice, so a restoration returns the wrong one. It also shares one state file between all projects, where two sessions can overwrite each other.

**Where** `apps/gitruvius/src/watch.blood`, `apps/gitruvius/src/verdict.blood`, `apps/gitruvius/src/squash.blood`, `apps/gitruvius/src/state.blood`, `apps/gitruvius/src/forge.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_watch.py` checks each verdict, claim and setting against fake forge tools. It replays the recorded cases for a second claim and an interrupted setting change.

**Evidence** On 40 open public PRs with CodeRabbit comments, 74 of 80 single looks gave the same verdict and fields as the frozen helper. Four differed because the PR was merged or closed in between. Two cut a sample text one character earlier. The squash commands ran only against the fake tools.

**Revisit** At the cutover. Claims made with the frozen helper are not read, so no fix batch may be open at that moment.

**Alternatives** Stop an older watch on the same PR, as the helper does. Two watches that only read do no harm, and stopping another process by its number can hit the wrong one.

**Consequences** A caller that wants a review asks for it with `pr trigger`. State moves from `~/.claude` to `~/.local/state/gitruvius`.
