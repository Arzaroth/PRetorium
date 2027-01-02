# DEC-20270102-2127bf Import each layer with its own history

**Kind** ADR

**Status** active

**Who** The owner asked for preserved history. The maintainers chose the method.

**When** 2027-01-02

**What** Filter the frozen source to the paths of one reviewable layer, place them under the component directory and merge that history. Keep authors and dates. Qualify issue and PR references with the upstream repository. Account for every upstream file. Move decision records and handbook pages to the root in the next commit.

**Why** Blame and bisection keep working after the source repositories are gone. Separate layers stay within the review limits and build on their own. An unqualified reference would link to an unrelated PRetorium PR.

**Where** `tests/migration/imports.json`, `tests/migration/rehearse.py`, `mise-tasks/rehearse-import` and `brain/migration.md`.

**Tests** `tests/migration/test_imports.py` requires a destination or reason for every file. `mise-tasks/rehearse-import` compares each imported blob and mode, repeats the filter, checks the limits and runs the upstream suites.

**Evidence** The rehearsal results in `brain/migration.md`.

**Revisit** If a source pin moves or a filtered history contains data that cannot travel.

**Alternatives** Merge the unfiltered histories, which exceeds the review limits and brings the baseline copies along. Copy the files at the pin, which loses blame.

**Consequences** Imported commits get new IDs and keep their original subjects. Record the old and new IDs at import. A commit that touched both layers appears in each.
