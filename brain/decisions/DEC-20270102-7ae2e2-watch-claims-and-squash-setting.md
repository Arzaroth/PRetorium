# DEC-20270102-7ae2e2 Watch claims and squash setting

**Kind** Rule

**Status** active

**Who** The owner approved the M2 order and the operator contract. The maintainers chose the state files and the differences from the helpers.

**When** 2027-01-02

**What** Add `pr watch`, `pr claim` and `forge squash`. The watch only reads the forge. A claim is one file for each PR head, created only if it does not exist. The original squash setting is written down before the change and deleted once it is back. If the setting changes twice, the first value counts. Only one process at a time works on claims or on settings. The watch reads the verdict from CodeRabbit alone, in both layouts of its reviews, and ends when CodeRabbit says that it will not start by itself.

**Why** The frozen watch keeps old code for requesting reviews and changing accounts, which its command line already refuses. It takes any decisive review for an approval, also a request for changes. The frozen squash helper replaces the remembered value when the setting changes twice, so a restoration returns the wrong one. It also shares one state file between all projects, where two sessions can overwrite each other. CodeRabbit changed the layout of its reviews at the end of 2026. The helper no longer finds the number of findings and waits.

**Where** `apps/gitruvius/src/watch.blood`, `apps/gitruvius/src/verdict.blood`, `apps/gitruvius/src/squash.blood`, `apps/gitruvius/src/state.blood`, `apps/gitruvius/src/reviewer.blood`, `apps/gitruvius/src/pull.blood`, `apps/gitruvius/src/change.blood`, `apps/gitruvius/src/forge.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_watch.py` checks each verdict, claim and setting against fake forge tools. It replays the recorded cases for a second claim and an interrupted setting change. `apps/gitruvius/tests/test_forge.py` holds a review in the new layout.

**Evidence** A first version that read only the old layout gave the same verdict as the frozen helper in 76 of 80 single looks at 40 open public PRs. The four others changed state in between. On 60 newer PRs the final version finds 22 finished reviews and 34 skipped ones in 120 looks where the helper keeps waiting. The squash commands ran only against the fake tools.

**Revisit** When CodeRabbit changes its wording again. `still_waiting` then shows a sample of the text. Also at the cutover. Claims made with the frozen helper are not read, so no fix batch may be open at that moment.

**Alternatives** Stop an older watch on the same PR, as the helper does. Two watches that only read do no harm, and stopping another process by its number can hit the wrong one.

**Consequences** A finished review stays the verdict when a newer notice says that no review started. `stale_risk=1` marks it, as in the helper. A CodeRabbit account with another name does not count. A refusal that CodeRabbit edits into an older comment after a request does not end the watch, because it does the same when a push is refused. A caller that wants a review asks for it with `pr trigger`. State moves from `~/.claude` to `~/.local/state/gitruvius`.
