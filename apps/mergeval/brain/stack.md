# Tools

Build on Linux x86-64-v3 with Clang 16+, mise, uv, Blood 0.0.25 and Python
3.11 or later. Run `mise install`, `mise run check` and `.repo/test`. The latter
runs Blood tests, type checking and lint, builds the native engine, then runs
the integration suite. Coverage measures the Python host only.

For the minimal trusted workflow container, the build script verifies the
compiler archive by SHA-256 before extraction with GNU tar. It uses Zig's Clang
driver when Clang is absent. Bundle builds use private output paths so that a
concurrent test build cannot replace the executable being archived.
The runtime archive includes the compiled engine. SQLite, Python, the system
TLS stack and OpenSSL remain runtime dependencies.

## Sources

- [Compiler pin](../.mise.toml), [build](../.repo/build-engine), [compiler download](../.repo/toolchain.py) and [linker adapter](../.repo/cc)
- [Bundle](../mise-tasks/bundle), [tests](../.repo/test) and [native archive coverage](../tests/test_engine.py)
