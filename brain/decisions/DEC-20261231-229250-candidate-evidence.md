# DEC-20261231-229250 Candidate identity and evidence

**Kind** ADR

**Status** active

**Who** The owner selected the direction of independent verification and operator-controlled delivery. The maintainers proposed the division of evidence responsibilities.

**When** 2026-12-31

**What** Track candidate identity separately from PR identity. Gitruvius exposes required checks and explicit operator operations, sOCRates publishes review scope and outcomes, and Mergeval verifies eligibility against current forge state. Keep coordination in the calling harness.

**Why** A PR can retain its number while the proposed code, base or feedback changes. Shared evidence makes these transitions testable without granting the CLI or reviewer merge authority.

**Where** `brain/architecture/verification.md`, `brain/architecture/agents.md` and `brain/architecture/evaluations.md`.

**Tests** The fixture matrix in `brain/migration.md` must distinguish stale heads, partial reviews, conflicting identities and duplicate events. The lost-response example in `brain/architecture/agents.md` must produce no repeated write.

**Evidence** The existing producer and readers linked from `brain/migration.md` disagree on a report heading. DEC-20261230-9218f0 keeps authorization independent.

**Revisit** Before introducing another submission path, changing the review budget or allowing a new service to write.

**Alternatives** Key all decisions by PR number or let one service control review and integration.

**Consequences** Gitruvius mutations require explicit caller authority and scoped targets. Experiments cannot bypass approvals or consume live reviews. A new evidence format must be tested with its producers and consumers.
