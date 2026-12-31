# DEC-20261231-268b4c Engineering principles

**Kind** ADR

**Status** active

**Who** The project owner selected the engineering direction. The maintainers proposed the example and measures.

**When** 2026-12-31

**What** Put repeatable delivery rules in software, keep judgment in skills and leave agent coordination to the caller. Require independent evidence proportional to risk. Evaluate checks, reviews and guidance against outcomes.

**Why** A procedure that depends on an agent remembering every step consumes attention on every change. An ineffective automated check can waste that same attention across all repositories.

**Where** `VISION.md`, `README.md` and `brain/BRAIN.md`.

**Tests** The lost-response example in `VISION.md` defines a target behavior. Compare human effort and escaped defects together. Only documentation checks run at this stage.

**Evidence** The owner requested a common engineering direction for review, merge coordination and repository tools. The heading mismatch in `brain/migration.md` illustrates a rule interpreted differently by two readers.

**Revisit** If an operation depends on a particular agent harness or lower reported effort hides rework or missed defects.

**Alternatives** Maintain detailed procedures separately for each agent or build an agent orchestrator into PRetorium.

**Consequences** Callers can choose different builders and reviewers. Experiments need measured results before their recommendations become mandatory checks.
