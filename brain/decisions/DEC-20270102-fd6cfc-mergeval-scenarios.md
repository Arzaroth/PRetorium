# DEC-20270102-fd6cfc Test Mergeval as a running service

**Kind** ADR

**Status** active

**Who** The owner approved the M3 order. The maintainers chose the sandbox and the scenarios.

**When** 2027-01-02

**What** Run the whole service in a sandbox whose only peer is a fake GitHub, and describe its behaviour from the outside. The same scenarios accept any command that claims to be Mergeval. Two commands can take turns, so that each continues the queue of the other.

**Why** The adapter moves from Python to Blood. Tests that import Python functions cannot judge the replacement. The [migration plan](../migration.md#m3---complete-the-blood-implementation) asks for identical histories and crash schedules for both.

**Where** `apps/mergeval/tests/system/**`, `apps/mergeval/check` and `apps/mergeval/pyproject.toml`.

**Tests** `apps/mergeval/tests/system/run` starts the groups side by side. The fake GitHub verifies the signature of every App token, and a token works only for its repository and its permissions. The [tools page](../mergeval/stack.md#mergeval-tools) shows how to let two commands take turns.

**Evidence** The Python service passes. A draft of the Blood service passes as well, alone and when both take turns on the same queue, whichever starts first. Hosted reviews follow all 96 cases of the [review contract](../../contracts/review/README.md). Both were killed before and after each request of a live merge, and no dispatch or merge was ever repeated. `apps/mergeval/tests/system/failures.json` holds its outcome for 13 kinds of failure at 11 places.

**Revisit** When the Blood service replaces the Python one, because the recorded outcomes then describe the only implementation.

**Alternatives** Recorded decisions of the live service, which hold few failures and private data. A switch for another API address, which would put a test hook next to the signing key.

**Consequences** The scenarios need Bubblewrap with user namespaces, and about two minutes on four cores. They measure no line coverage.
