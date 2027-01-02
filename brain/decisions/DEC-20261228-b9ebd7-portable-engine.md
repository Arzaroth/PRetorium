# DEC-20261228-b9ebd7 Portable engine

**Kind** Rule

**Status** active

**Who** The user authorized a Blood dry run. The agent selected the generic CPU target.

**When** 2026-12-28

**What** Compile the engine with BLOOD_CPU=generic for both the test suite and the deployable archive.

**Why** The x86-64-v3 compiler runs on the build machine. The pilot host supports only v2. A v3 binary can fail with an illegal instruction before processing a request.

**Where** `apps/mergeval/.repo/build-engine`

**Tests** `apps/mergeval/tests/test_bundle.py`

**Evidence** The default executable faulted on the qemu64 CPU. The generic build answered the same request and passed config validation on the pilot host.

**Revisit** When changing the compiler, target architecture or host ABI.
