# DEC-20270102-18720e Pinned tarsci

**Kind** Rule

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the lookup.

**When** 2027-01-02

**What** Gitruvius runs TarsCI only if its SHA-256 digest equals the pin in the baseline manifest. It looks through `PATH` for that build and skips others. It reads one version of TarsCI's answers and refuses the rest, naming both versions.

**Why** A required check is only as good as the program that runs it. A missing, different or newer TarsCI must fail the check, never skip it. Installing tools stays with mise, so the check itself needs no network.

**Where** `apps/gitruvius/src/tools.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_tools.py` covers missing, changed and incompatible builds and damaged answers. `tests/packages/test_consumer.py` installs both packages in a new project and runs the commands in a sandbox without a network.

**Evidence** The offline-without-tools, wrong-digest and incompatible-tarsci cases of the [operator contract](../../contracts/operations/README.md) give the required result.

**Revisit** When a tool is published for more than one platform, because the manifest holds a single digest for each tool.
