# DEC-20261231-2e9da2 One workspace and independent verification of its own tools

**Kind** ADR

**Status** active

**Who** The owner prefers a conventional monorepo to prevent drift. The proposed trust and bootstrap rules come from the design discussion.

**When** 2026-12-31

**What** Maintain one root baseline, build entry point, toolchain policy, CI and handbook. Keep program-specific tests and packaging next to the code. Use approved versions to verify changes to PRetorium itself. Evaluate proposed replacements separately until explicit promotion.

**Why** Copying repository infrastructure into each program lets identical rules drift. A checker that can redefine its own acceptance criteria can hide its own regressions.

**Where** `brain/architecture/platform.md` and `brain/architecture/verification.md`.

**Tests** Retain the root checks in `mise-tasks/check` during bootstrap. The missing-test case in `brain/architecture/platform.md` must block even when the candidate reports success. Also require affected-consumer coverage and a rehearsal of restoring the trusted version.

**Evidence** DEC-20261230-9218f0 separates program authority. Existing root checks include `.repo/test` and `mise-tasks/gate`. The two-version qualification procedure is planned.

**Revisit** When promoting the first checker or changing the origin of trusted policy and fixtures.

**Alternatives** Replicate a repository skeleton per program, exempt PRetorium from its own checks or rely solely on binaries built by the proposed change.

**Consequences** CI must isolate candidate runs and retain an independently approved reference. Each program can still be released and rolled back separately.
