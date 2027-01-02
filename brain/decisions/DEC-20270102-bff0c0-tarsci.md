# DEC-20270102-bff0c0 Give TarsCI responsibility for verification

**Kind** ADR

**Status** active

**Supersedes** DEC-20261230-9218f0

**Who** The owner approved a fourth program for verification and named it TarsCI. The proposed split keeps existing operator commands and the two App identities.

**When** 2027-01-02

**What** Ship Gitruvius, TarsCI, sOCRates and Mergeval independently from one Blood workspace. Gitruvius manages repository policy and explicit operations. TarsCI plans and runs checks and records evidence. sOCRates assesses changes. Mergeval controls integration.

**Why** Planning checks and verifying their execution need a trust boundary separate from the caller asking for a green result. Multiple programs need the same verification work. Shared contracts and fixtures let one PR update the producer and consumers together.

**Where** `brain/architecture/platform.md`, `brain/architecture/verification.md`, `brain/languages.md`, `brain/migration.md` and `ROADMAP.md`.

**Tests** At migration require offline parity and compatible independent upgrades in `brain/migration.md`. Before reuse, test the invalidation and independent replay cases in `brain/architecture/verification.md`. Require the missing-test rehearsal in `brain/architecture/platform.md` for TarsCI itself.

**Evidence** Compare the workload selection in `.repo/evidence.py` with the execution and publication steps in `.github/workflows/evidence.yml`. Neither establishes a trusted local evidence store. DEC-20261231-229250 already separates candidate identity from authorization.

**Revisit** Before introducing a hosted TarsCI service, changing trusted publishers or replacing a required forge check with external evidence.

**Alternatives** Embed verification in Gitruvius, duplicate runners across consumers or give one privileged service control of review, checks and integration.

**Consequences** Pin an additional executable and test its consumers across versions. Retain the review and merge Apps, the existing CI path and the coordinated cutover. No additional App, distributed runner or shared cache is required for migration.
