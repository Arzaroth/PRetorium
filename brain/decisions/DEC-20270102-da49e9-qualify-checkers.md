# DEC-20270102-da49e9 Qualify checkers

**Kind** Rule

**Status** active

**Who** The owner asked for checkers that are judged by a trusted reference. The maintainers chose the method.

**When** 2027-01-02

**What** `mise run qualify REFERENCE CANDIDATE` decides whether the TarsCI and Gitruvius of one commit can take over from those of an approved commit. The reference supplies the collector, the examples, the tests and the TarsCI build that gives the verdict. The candidate supplies its programs and the list of tests it still has. Each checker has to pass a valid change and fail a known defect and an empty run. Every test of the reference has to exist in the candidate and pass on its programs. The candidate is built and run without network, credentials or write access to the reference.

**Why** A change that deletes a test or edits a selector also edits the count it reports. Only tests and examples from before the change can show what it lost.

**Where** `mise-tasks/qualify`, `tests/qualification/collector.py`, `tests/qualification/runner.py`, `tests/qualification/reference.py` and `.repo/test`.

**Tests** `tests/qualification/test_qualification.py` judges a small project. It refuses a removed test, an emptied test, checkers that always pass, always fail, ignore an empty run or crash, a replaced judge and a result of another candidate.

**Evidence** An unchanged commit qualified with 35 examples and 208 tests. In a second commit, TarsCI no longer named an accepted defect and a file with nine Gitruvius tests was gone. Both were reported.

**Limits** A test and the program it starts share a sandbox, so a program that attacks the test process could forge its outcome. The examples are observed from outside and do not have this gap.

**Revisit** When an approved TarsCI build exists outside the repository, because the reference then no longer needs to build its own judge.
