# Tools

Build on Linux x86-64-v3 with Clang 16+, mise, uv, Blood 0.0.25 and Python
3.11 or later. Run `mise install`, `mise run check` and `.repo/test`. The latter
runs Blood tests, type checking and lint, builds the native engine, then runs
the integration suite. Coverage measures the Python host only.

For the minimal trusted workflow container, the build script verifies the
compiler archive by SHA-256 before extraction with GNU tar. It uses Zig's Clang
driver when Clang is absent. Bundle builds use private output paths so that a
concurrent test build cannot replace the executable being archived.
The runtime archive includes the compiled engine. As recorded in
[DEC-20261228-b9ebd7](decisions/DEC-20261228-b9ebd7-portable-engine.md), the
build targets a generic CPU so the pilot can run on x86-64-v2. When
`qemu-x86_64` is available, the [bundle test](../tests/test_bundle.py) runs a
request under the qemu64 CPU model. Otherwise it runs on the build host.

SQLite, Python, the system
TLS stack and OpenSSL remain runtime dependencies.

## Sources

- [Compiler pin](../.mise.toml), [build](../.repo/build-engine), [compiler download](../.repo/toolchain.py) and [linker adapter](../.repo/cc)
- [Bundle](../mise-tasks/bundle), [tests](../.repo/test) and [native archive coverage](../tests/test_engine.py)
