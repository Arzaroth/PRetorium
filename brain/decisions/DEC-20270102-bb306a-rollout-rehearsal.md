# DEC-20270102-bb306a Prepare every project's change on a copy

**Kind** Rule

**Status** active

**Who** The owner asked to rehearse every consumer change before the cutover. The maintainers chose the comparison.

**When** 2027-01-02

**What** `tests/cutover/rollout.py` applies a kit to a copy of each project in an inventory, updates the pages and records that name a removed script, compares the old and new answers, compares the files with the ones sOCRates will approve, rolls back and writes a patch for review. It first brings a project up to the last copied scripts, so that all manifests are alike. A list beside a project's own patch names the files that only mention a script, and the script leaves those alone. It refuses a checkout of another project and writes a patch only after the way back worked. It changes no checkout and contacts no forge.

**Why** The sync alone leaves decision records that cite missing files, so each project would fail its own check. PRetorium keeps the old scripts as templates and tests against them, which a search for uses cannot tell from a real use. Patches made by one script can be made again with the approved kit on the day of the cutover.

**Where** `tests/cutover/rollout.py`, `tests/cutover/skills.py`, `.repo/test` and `apps/gitruvius/src/baseline.blood#braced`.

**Tests** `tests/cutover/test_rollout.py` covers the rewriting, the files set aside and a project that cannot move. `tests/cutover/test_skills.py` covers the check of the skills. `apps/gitruvius/tests/test_manifest.py` covers a script named in a shell list.

**Evidence** On 2027-01-02 all 14 projects moved and came back. Five old and new commands gave the same answers on each. The first run found shell lists such as `.repo/{lint,scan}` that the sync had missed, two projects without reviewer limits, and one project that calls the scripts itself. At least nine projects have older workflows than the current templates, so the command brings back the current old version. Nine of the projects' own lints pass after the move. The other five also fail in a fresh copy without it. PRetorium itself moved and came back too, and its test suite passes after the move. Its patch drops one test, which compares the copied scripts with the templates. Only a revert restores their exact files.

**Revisit** After the cutover, when this script has no more use.
