# DEC-20270102-683f92 One program

**Kind** ADR

**Status** active

**Supersedes** DEC-20261228-330cc1

**Who** The owner approved a service without production Python. The maintainers chose the tools it calls.

**When** 2027-01-02

**What** Run Mergeval as one Blood program. It owns the operator socket, the queue, the GitHub API, the workers and the webhook listener. Each decision still runs in a separate process of the same program, which starts without an environment and only sees the answers it asks for. SQLite access uses the `bsqlite` package. `curl` handles TLS, `openssl` signs the App tokens and `getent` names the operator.

**Why** Python and Blood described the same jobs twice, and a host had to match an engine to a Python version. One program has one version and one digest. Blood's own TLS and cryptography are unaudited, so the system tools keep both. They receive tokens and requests on standard input, where other processes cannot read them.

**Where** `apps/mergeval/src/**`, `apps/mergeval/engine/**`, `apps/mergeval/package.blood`, `apps/mergeval/.gitignore`, `apps/mergeval/check`, `package.lock`, `workspace.blood` and `mise-tasks/package`.

**Tests** `apps/mergeval/tests/system/**` runs the [scenarios](DEC-20270102-fd6cfc-mergeval-scenarios.md). `apps/mergeval/tests/measure` requires 98% line coverage of the service and its engine from them. `tests/packages/test_packages.py` starts the package on the oldest supported CPU when QEMU is installed.

**Evidence** Before the Python service was removed, both passed the same scenarios. They also took turns on one queue, whichever started first, so an upgrade and the way back keep every job. Killing either one before or after any request never repeated a dispatch or a merge.

**Revisit** When Blood's TLS and cryptography are audited, or when a host lacks one of the system tools.

**Alternatives** Keep the Python host, which needs a second toolchain and cannot share the types of the engine. Use Blood's HTTP client, which puts the tokens into an unaudited TLS library.

**Consequences** The host needs curl, OpenSSL and getent instead of Python. The queue now uses a write-ahead log, so a copy of the state needs the whole directory. The policy digest is unchanged. Nothing is deployed until the cutover.
