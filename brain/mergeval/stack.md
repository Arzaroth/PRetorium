# Mergeval tools

Build on Linux x86-64-v3 with Clang 16+, mise, uv, Blood 0.0.28 and Python
3.11 or later. The engine and [dashboard exporter](dashboard.md#dashboard-checks)
share the mise pin. If Blood warns that Clang can miscompile optimized loops,
set `BLOOD_CC` to an unaffected Clang driver before building either binary.

Run `mise install` and [`apps/mergeval/check`](../../apps/mergeval/check). It
runs Blood tests, type checking and lint, builds the native engine, then runs
the integration suite. Coverage measures the Python host only.

It then runs the [scenarios](../decisions/DEC-20270102-fd6cfc-mergeval-scenarios.md). Each group starts the service
in a sandbox without a network, next to a fake GitHub. To judge another build, or only some tests, run this in `apps/mergeval`:

```sh
TESTS=test_queue.Previews PYTHONPATH=$PWD tests/system/run python3 -m mergeval
```

Set `FORMER` to a second command to let both builds take turns on the same queue.

For the minimal trusted workflow container, the build script verifies the
compiler archive against a pinned [SHA-256 digest](https://github.com/anomalyco/blood/releases/download/v0.0.28/SHA256SUMS.txt)
before extraction with GNU tar. It uses Zig's Clang driver when Clang is
absent. Bundle builds use private output paths so that a
concurrent test build cannot replace the executable being archived.
The runtime archive includes the compiled engine. As recorded in
[DEC-20261228-b9ebd7](../decisions/DEC-20261228-b9ebd7-portable-engine.md), the
build targets a generic CPU so the pilot can run on x86-64-v2. When
`qemu-x86_64` is available, the [bundle test](../../apps/mergeval/tests/test_bundle.py) runs a
request under the qemu64 CPU model. Otherwise it runs on the build host.

SQLite, Python, the system
TLS stack and OpenSSL remain runtime dependencies.

## PR checks

The [root checks](../decisions/DEC-20270102-485a96-imported-checks.md) run this script on every PR and push
to master. It covers Python 3.13 and 3.11 and the
[dashboard](dashboard.md#dashboard-checks). The pinned integration and preview
workflows stay with the live service in its own repository.

## Sources

- [PR workflow](../../.github/workflows/evidence.yml) and [test action](../../.github/actions/pr-test/action.yml)
- [Compiler pin](../../.mise.toml), [build](../../apps/mergeval/.repo/build-engine), [compiler download](../../apps/mergeval/.repo/toolchain.py) and [linker adapter](../../apps/mergeval/.repo/cc)
- [Bundle](../../apps/mergeval/mise-tasks/bundle), [tests](../../apps/mergeval/.repo/test) and [native archive coverage](../../apps/mergeval/tests/test_engine.py)
