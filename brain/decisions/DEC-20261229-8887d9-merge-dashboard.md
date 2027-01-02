# DEC-20261229-8887d9 Merge dashboard

**Kind** ADR

**Status** active

**Who** The user requested the two dashboards and exact revision links. The agent chose Vue and a separate read-only exporter.

**When** 2026-12-29

**What** Publish a single allowlisted snapshot with Blood. Serve Vue assets and data via private Caddy, with exact repository ID, PR and full SHA links.

**Why** Observe merges without giving HTTP clients access to the coordinator. Keep generated data independent from merge decisions.

**Where** `.impeccable/design.json`, `.github/workflows/dashboard.yml`, `dashboard/**`, `brain/impact.json`

**Tests** `dashboard/**`

**Evidence** User request for a compact operator console coordinated with sOCRates. See [the trust model](../../../../brain/mergeval/architecture.md).

**Revisit** Before allowing different viewer audiences per lane, adding authenticated writes or querying unlimited history.

**Alternatives** A live API would require a service with continuous access to privileged state.

**Consequences** Recent results can lag the daemon. A stale snapshot never authorizes an action.
