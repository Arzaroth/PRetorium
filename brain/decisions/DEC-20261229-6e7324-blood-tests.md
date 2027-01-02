# DEC-20261229-6e7324 Run application tests in Blood

**Kind** Rule

**Status** active

**Who** The maintainer requested Blood for the tests as well as the runtime.

**When** 2026-12-29

**What** Compile the integration driver, CLI fixtures and measured workload as separate Blood entry points. Run the application and fixtures in a private network namespace. The driver reads kcov's raw line counts and enforces 98% across the application. The measured program is linked at a fixed address, and each run has its own trace until the end. Keep Python in the shared repository automation and its PR evidence adapter.

**Why** The integration suite should exercise the shipped service boundaries without a second test language. Running a real Git executable against a temporary repository preserves binary output and commit ancestry. The separate harness stays outside the application coverage denominator. kcov can write its breakpoints into a child process that is loaded at the same address as the measured program. It can also lose the total it keeps across runs.

**Where** `apps/socrates/testkit/*.blood`, `apps/socrates/tests/run`, `apps/socrates/check`, `.github/workflows/test.yml`, `.repo/scenario.py`

**Tests** `apps/socrates/src/policy_tests.blood` checks the decision rules. `apps/socrates/testkit/integration.blood` checks coverage boundaries and replays the service with `apps/socrates/testkit/fixture.blood`. The PR evidence adapter runs `apps/socrates/testkit/measure.blood` on Blood revisions.

**Evidence** The original integration assertions passed against the compiled fixtures before their replacement. On 2027-01-02 the stand-in for `git` crashed once, and its memory held 1,927 breakpoints of kcov. On the same day a run on GitHub lost a quarter of the covered lines although every test had passed. The parent revision of PR 11 predates Blood and still requires its historical Python implementation for the paired measurement.

**Revisit** When every supported comparison base has the Blood implementation, retire the Python baseline invocation from the adapter.
