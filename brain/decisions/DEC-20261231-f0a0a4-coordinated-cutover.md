# DEC-20261231-f0a0a4 Build against frozen references and coordinate the cutover

**Kind** ADR

**Status** active

**Who** The owner chose a development freeze, one coordinated cutover and eventual removal of the old source repositories. The migration plan defines the sequence and verification criteria.

**When** 2026-12-31

**What** Develop in PRetorium only through M4. Freeze skills, sOCRates, Mergeval and all managed baseline updates. Replace all 18 helper responsibilities and the production Python adapter before transferring the services, skills and downstream consumers during M5.

**Why** Fixed inputs make differential tests repeatable and allow a single prepared transition without maintaining competing implementations.

**Where** `ROADMAP.md`, `TODO.md`, `brain/migration.md`, `brain/inventory.md` and `brain/languages.md`.

**Tests** Require fixture parity except reviewed corrections, a clean installation, offline consumers, a restored database, replay of interrupted writes and a partial-rollout rollback rehearsal under `brain/migration.md`.

**Evidence** The owner's migration brief and the reference inventory in `brain/migration.md`. This refines the sequence of DEC-20261230-670b39 and preserves DEC-20261230-8652b9.

**Revisit** If an upstream revision changes, a required interface remains unproven or any consumer cannot operate without an obsolete repository.

**Alternatives** Maintain parallel upstream development, migrate consumers over multiple windows or retain the existing adapter after rollout.

**Consequences** Existing services continue unchanged during development. A blocked runtime boundary holds cutover. Each write still requires its own authority. Old repository deletion remains a separate explicit decision after recovery and dependency verification.
