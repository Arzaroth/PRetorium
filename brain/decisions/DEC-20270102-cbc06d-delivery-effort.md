# DEC-20270102-cbc06d Measure delivery before the cutover from public records

**Kind** Rule

**Status** active

**Who** The roadmap asks for a baseline before the cutover. The maintainers chose the measures.

**When** 2027-01-02

**What** `tests/cutover/effort.py` counts merged PRs, hours open, commits, review threads, check minutes, failed runs, runs that passed on a rerun and reverts for each public repository. `contracts/evaluation/delivery.json` holds December 2026. What GitHub does not record is listed as unknown.

**Why** Without numbers from before, nobody can tell whether the new programs save work. An estimate of human time or model cost would look like a measurement.

**Where** `tests/cutover/effort.py` and `contracts/evaluation/delivery.json`.

**Tests** `tests/cutover/test_effort.py` checks the sums against a fake GitHub, reads a long list in parts, counts every attempt and refuses an incomplete list or a private repository.

**Evidence** 15 repositories merged 488 PRs in December 2026. The [evaluation page](../../contracts/evaluation/README.md#delivery-before-the-cutover) explains what the numbers can show.

**Revisit** One full month after the cutover, with the same command.
