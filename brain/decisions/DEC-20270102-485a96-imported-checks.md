# DEC-20270102-485a96 Check imported programs from the root

**Kind** Rule

**Status** active

**Supersedes** DEC-20261228-09d18e DEC-20261229-43b77d DEC-20261229-4d7b01 DEC-20261229-406dad

**Who** The owner asked for one workspace with the services unchanged. The maintainers chose the wiring.

**When** 2027-01-02

**What** Give each program under `apps/` one `check` script. Let the root test run them all on a disposable hosted runner, two at a time. Run `master` on the same image as PRs, because the newer Ubuntu image denies the test sandbox a privileged port. Install only the packages that the image lacks and the checks use. Give `master` 40 minutes, so that a slow runner can finish. Keep one tool pin file, one set of managed checks and one comparison workload at the root that measures the programs a PR touches. Carry over no deployment, merge or preview workflow. Never register a deployment runner here.

**Why** Each upstream repository had its own copy of the managed checks and its own test workflow. Two copies in one repository would drift, and GitHub ignores nested workflows.

**Where** `.github/actions/pr-test/action.yml`, `.github/workflows/test.yml`, `.repo/test`, `.repo/scenario.py`, `.mise.toml`, `apps/socrates/check`, `apps/mergeval/check`, `apps/socrates/.gitattributes`, `apps/socrates/.gitignore` and `tests/migration/commits/*.txt`.

**Tests** `.repo/test` runs the check of every program. `tests/contracts/test_comparison.py` checks which programs are measured. `apps/socrates/tests/run` and `apps/mergeval/tests/measure` keep the 98% line floor of each service.

**Evidence** One slow runner spent three minutes downloading packages and was cancelled at 25 minutes, after every test had passed. kcov counts lines without the disassembler from binutils, and the image brings its own cmake. The superseded rules come from sOCRates and Mergeval. Both pass their complete upstream checks in the new location.

**Revisit** When TarsCI selects the checks, a program outgrows the shared job or a program needs more than one workload.
