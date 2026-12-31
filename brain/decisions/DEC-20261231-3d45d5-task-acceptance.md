# DEC-20261231-3d45d5 Task acceptance

**Kind** ADR

**Status** active

**Who** The owner requested human validation of agent tasks before a GitHub Release. The maintainers proposed the evidence categories and enforcement tests.

**When** 2026-12-31

**What** Plan one recap issue per covered task. Pair the agent's demonstration with a ready-to-use scenario. Require current human acceptance of every covered task in a GitHub Release before publication. Keep merge consent and release permission separate.

**Why** A task can fail across individually correct PRs. Credit the agent for the checks it ran and let the human record what they tried, observed or consciously left untested.

**Where** `ROADMAP.md` and `brain/architecture/acceptance.md`.

**Tests** The planned cases in `brain/architecture/acceptance.md` cover mixed releases, partial tasks, stale evidence, missing links and unauthorized decisions. No release gate exists yet.

**Evidence** The owner already requests videos from agents and often skips hands-on testing because recreating the starting state takes too much work. The export example in `brain/architecture/acceptance.md` shows how to try a case missing from the video.

**Revisit** Before enabling a publisher, agree on trusted task attribution, authorized humans, evidence retention, required hands-on checks and how to prevent alternate publication paths.

**Alternatives** Require manual acceptance on each PR or rely on an advisory release checklist. The former misses the combined result. The latter lets outstanding tasks pass unnoticed.

**Consequences** Repositories adopting the gate need reliable change history and control over publication. Gitruvius can explain blockers without acquiring release credentials. This plan grants no new authority and adds no migration prerequisite.
