# DEC-20270102-6c7838 Start TarsCI as a program that only answers

**Kind** ADR

**Status** active

**Who** The owner approved TarsCI and the M1 order. The maintainers chose the first commands.

**When** 2027-01-02

**What** Ship TarsCI as its own package and binary with three read-only commands: plan a check, judge a recorded result and compare a proposed checker with a reference. Read policy from an explicit file. Exit with a failure for every refusal. Give it only standard streams, arguments, files and the Git process.

**Why** Judging evidence is the part every later feature depends on. Without execution or storage it can be checked completely against the fixtures before anything relies on it.

**Where** `apps/tarsci/package.blood`, `apps/tarsci/src/main.blood`, `apps/tarsci/src/plan.blood`, `apps/tarsci/src/evidence.blood`, `apps/tarsci/src/qualify.blood`, `apps/tarsci/check` and `workspace.blood`.

**Tests** `apps/tarsci/tests/test_tarsci.py` runs every case of `contracts/verification/selection.json`, `contracts/verification/results.json` and `contracts/verification/qualification.json` through the program, with damaged input, shallow and unrelated histories and a 98% line floor. It shares the Git histories of `tests/contracts/test_verification.py`.

**Evidence** The program returns the expected answer in every case, including the three changes the current selector misses.

**Revisit** When TarsCI runs a workload, stores a result or a second program needs the same judgement as a library.

**Alternatives** Extend the managed comparison script, which the candidate can replace. Put the judgement in a library first, without a second caller.

**Consequences** No required check uses TarsCI yet, so the PR comparison does not measure it. Gitruvius can call the binary once it exists. A plan needs a complete clone.
