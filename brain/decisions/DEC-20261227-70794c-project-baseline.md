# DEC-20261227-70794c Project baseline

**Kind** Rule

**Status** active

**Who** The user requires the shared baseline.

**When** 2026-12-27

**What** Publish under MIT as requested. Test on hosted Linux with at least 98% coverage. Keep TLS and signing in the system tools.

**Why** A single program and the tools of the host make the installation reproducible without installing packages as root.

**Where** `apps/mergeval/LICENSE`, `apps/mergeval/icon.png`, `apps/mergeval/.gitignore`

**Tests** `apps/mergeval/check` and `apps/mergeval/tests/measure`

**Evidence** Project setup request and shared repository baseline.

**Revisit** When changing runtime or CI host.
