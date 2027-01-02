# DEC-20270102-5690cb Coderabbit layout

**Kind** Rule

**Status** active

**Who** The maintainers, after they found the new layout on public PRs.

**When** 2027-01-02

**What** Mergeval accepts a CodeRabbit review in the layout used since the end of 2026. The number of findings may be a link. A review whose findings are all in its text has no number, and then counts by its two layout markers. The account, the head and the resolved threads are checked as before.

**Why** Mergeval expected a digit right after `posted:`. In the new layout it found none, so a PR of a lane that requires CodeRabbit waited for a verdict that was already there.

**Where** `apps/mergeval/engine/review.blood`

**Tests** `apps/mergeval/engine/review.blood` tests both layouts, a count that is not there yet and a marker alone.

**Evidence** Eleven reviews on public PRs from 2027-01-02 use the new layout. Eight carry a linked number and three only the markers. The new rule accepts all eleven, the old one none.

**Revisit** When CodeRabbit changes its layout again. The live service keeps the old rule until the cutover. It blocks such a merge and never lets one through.
