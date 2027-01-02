# DEC-20261228-b9ebd7 Portable engine

**Kind** Rule

**Status** active

**Who** The user authorized a Blood dry run. The agent selected the generic CPU target.

**When** 2026-12-28

**What** Compile every program with BLOOD_CPU=generic, for the tests and for the package.

**Why** The x86-64-v3 compiler runs on the build machine. The pilot host supports only v2. A v3 binary can fail with an illegal instruction before processing a request.

**Where** `mise-tasks/package` and `apps/mergeval/check`

**Tests** `tests/packages/test_packages.py` starts each package under the qemu64 CPU model when QEMU is installed.

**Evidence** The default executable faulted on the qemu64 CPU. The generic build answered the same request and passed config validation on the pilot host.

**Revisit** When changing the compiler, target architecture or host ABI.
