# Tools

Build on Linux x86-64-v3 with Clang 16+, mise, uv, Blood 0.0.28 and Python
3.11 or later. The engine and [dashboard exporter](dashboard.md#dashboard-checks)
share the mise pin. If Blood warns that Clang can miscompile optimized loops,
set `BLOOD_CC` to an unaffected Clang driver before building either binary.

Run `mise install`, `mise run check` and `.repo/test`. The latter
runs Blood tests, type checking and lint, builds the native engine, then runs
the integration suite. Coverage measures the Python host only.

For the minimal trusted workflow container, the build script verifies the
compiler archive against a pinned [SHA-256 digest](https://github.com/anomalyco/blood/releases/download/v0.0.28/SHA256SUMS.txt)
before extraction with GNU tar. It uses Zig's Clang driver when Clang is
absent. Bundle builds use private output paths so that a
concurrent test build cannot replace the executable being archived.
The runtime archive includes the compiled engine. As recorded in
[DEC-20261228-b9ebd7](decisions/DEC-20261228-b9ebd7-portable-engine.md), the
build targets a generic CPU so the pilot can run on x86-64-v2. When
`qemu-x86_64` is available, the [bundle test](../tests/test_bundle.py) runs a
request under the qemu64 CPU model. Otherwise it runs on the build host.

SQLite, Python, the system
TLS stack and OpenSSL remain runtime dependencies.

## PR checks

The [grouped baseline](decisions/DEC-20261229-406dad-grouped-pr-checks.md)
runs `compare`, `baseline` and `test` in parallel on PR open, update, reopen
and transition to ready. Each run has one completion notification for
subscribed users. The test job runs both Python suites and the
[affected dashboard checks](dashboard.md#dashboard-checks) on Ubuntu 24.04
within 25 minutes. The evidence workflow succeeds only when all jobs pass.

Keep `group_pr_checks` enabled when syncing the shared baseline. Manual
and weekly audits, master push checks and the pinned integration and preview
workflows have separate triggers.

## Sources

- [PR workflow](../.github/workflows/evidence.yml), [test action](../.github/actions/pr-test/action.yml) and [workflow tests](../tests/test_pr_checks.py)
- [Compiler pin](../.mise.toml), [build](../.repo/build-engine), [compiler download](../.repo/toolchain.py) and [linker adapter](../.repo/cc)
- [Bundle](../mise-tasks/bundle), [tests](../.repo/test) and [native archive coverage](../tests/test_engine.py)
