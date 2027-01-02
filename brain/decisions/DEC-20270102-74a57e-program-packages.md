# DEC-20270102-74a57e Package each program from its own sources

**Kind** Rule

**Status** active

**Who** The owner asked for independently shipped programs. The maintainers chose how to prove it.

**When** 2027-01-02

**What** Build a program from a commit with only its declared sources and the shared libraries it uses. Name the artifact after the program, its own version and the platform. Keep a separate tag namespace for each program, such as `tarsci-v0.1.0`. Packaging publishes nothing.

**Why** In the full checkout a program can come to depend on a neighbour without anyone noticing. An export without the neighbours fails at once.

**Where** `mise-tasks/package`, which first downloads the locked packages of a program, `.repo/test`, `.repo/lint` and `.repo/scenario.py`.

**Tests** `tests/packages/test_packages.py` packages every program twice, compares the digests and starts the artifact. `tests/contracts/test_comparison.py` covers the comparison, which no longer allows for a missing program.

**Evidence** The first isolated Mergeval build failed because the shared library needs a workspace file. The export now gets one with the members of that program. All three programs build twice to the same digest on one machine.

**Revisit** Before the first release, which needs a second machine to confirm the digests. Also when a program ships for another platform or includes its dashboard.
