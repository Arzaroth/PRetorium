# Mergeval tools

Build on Linux x86-64-v3 with Clang 16+, mise, uv and Blood 0.0.28. The program
and the [dashboard exporter](dashboard.md#dashboard-checks) share the mise pin.
If Blood warns that Clang can miscompile optimized loops, set `BLOOD_CC` to an
unaffected Clang driver before building either one.

Run `mise install` and [`apps/mergeval/check`](../../apps/mergeval/check). It tests
the engine, checks types and lint, then runs the
[scenarios](../decisions/DEC-20270102-fd6cfc-mergeval-scenarios.md). Each group starts the service
in a sandbox without a network, next to a fake GitHub. Python runs these tests, the
program itself does not use it. To judge another build, or only some tests, run this
in `apps/mergeval`:

```sh
TESTS=test_queue.Previews tests/system/run /path/to/mergeval
```

Set `FORMER` to a second command to let both builds take turns on the same queue.

[`tests/measure`](../../apps/mergeval/tests/measure) runs most scenarios under kcov and
requires 98% of the service and engine lines. kcov cannot follow child processes, so
it repeats the recorded engine conversations one by one. Lines that only run if the
service would end, such as releasing its workers, stay unmeasured. `KEEP=DIRECTORY` keeps the
report.

[`mise run package mergeval`](../../mise-tasks/package) builds the program from a commit.
As recorded in [DEC-20261228-b9ebd7](../decisions/DEC-20261228-b9ebd7-portable-engine.md), it
targets a generic CPU so the pilot can run on x86-64-v2. When `qemu-x86_64` is
available, the [package test](../../tests/packages/test_packages.py) starts it under the
qemu64 CPU model. Otherwise it runs on the build host.

At run time the service calls `/usr/bin/curl`, `/usr/bin/openssl` and `/usr/bin/getent`.
SQLite is part of the program.

## PR checks

The [root checks](../decisions/DEC-20270102-485a96-imported-checks.md) run this script on every PR and push
to master, including the [dashboard](dashboard.md#dashboard-checks). The pinned integration and preview
workflows stay with the live service in its own repository.

## Sources

- [PR workflow](../../.github/workflows/evidence.yml) and [test action](../../.github/actions/pr-test/action.yml)
- [Compiler pin](../../.mise.toml), [package](../../mise-tasks/package) and [manifest](../../apps/mergeval/package.blood)
- [Scenarios](../../apps/mergeval/tests/system/bench.py), [fake GitHub](../../apps/mergeval/tests/system/world.py) and [coverage](../../apps/mergeval/tests/measure)
