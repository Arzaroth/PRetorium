# DEC-20261230-9218f0 One workspace with separate authorities

**Kind** ADR

**Status** superseded

**Who** PRetorium maintainers

**When** 2026-12-30

**What** Keep sOCRates, Mergeval and Gitruvius in one repository with three independently shipped programs and two distinct Apps.

**Why** A change in the review heading can break merge recognition. Coordinated fixtures allow one change to cover both ends.

**Where** `brain/architecture/platform.md` and `brain/migration.md`.

**Tests** The fixture matrix in `brain/migration.md` defines acceptance. No runtime parity is claimed yet.

**Evidence** The pinned report producer and merge consumer disagree about a valid heading.

**Revisit** Independent release or access constraints prevent isolated builds and coordinated contract changes.

**Alternatives** Three repositories with a versioned protocol, or one service holding both App credentials.

**Consequences** Share types and tests. Preserve separate state, credentials, deployments and rollback.
