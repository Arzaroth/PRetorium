# DEC-20270102-b46dfd Tarsci compare

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the split between Blood and Python.

**When** 2027-01-02

**What** Add `tarsci scope` and `tarsci compare`. TarsCI selects, unpacks, measures and reports. The project's Python scenario stays and runs in a small Python host inside the program, which offers the same helpers under the same module name. Each sample is a process of its own.

**Why** Every consumer with a comparison has a Python scenario, and many import helpers from the root script. Keeping that contract lets the cutover replace one copied script without touching a scenario. Linux reports memory use only as the highest of all finished children, so a shared process could not tell the two commits apart.

**Where** `apps/tarsci/src/compare.blood`, `apps/tarsci/src/host.blood`, `apps/tarsci/src/main.blood`, `apps/tarsci/package.blood` and `apps/tarsci/check`.

**Tests** `apps/tarsci/tests/test_compare.py` measures real commands, checks that nothing survives a sample and fails if a line of the Python host was never run. `apps/tarsci/tests/test_tarsci.py` enforces the coverage of both parts.

**Evidence** `scope` gave the same answer as the frozen script on 537 pairs of commits from 18 local repositories. On one real change to Mergeval both reported the same workload and commits, medians within 2% and memory within 1%.

**Revisit** When no consumer has a Python scenario, or when a measurement becomes a required check.

**Alternatives** Declaring workloads in a data file would mean rewriting 18 scenarios, several of which patch sources or build fixtures. Calling GNU time keeps a tool that the runner has to install first.

**Consequences** A comparison still needs Python, and Pillow for pictures. Peak memory includes about 4 MiB of TarsCI itself as a lower limit. The code under test supplies its own scenario, so the numbers stay advice.
