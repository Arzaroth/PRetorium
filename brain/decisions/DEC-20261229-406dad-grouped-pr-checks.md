# DEC-20261229-406dad Grouped PR checks

**Kind** Rule

**Status** superseded

**Who** The user requested one PR failure notification including Dashboard. The agent chose the shared grouped baseline and a path-sensitive dashboard step.

**When** 2026-12-29

**What** Use one PR workflow with parallel `compare`, `baseline` and `test` jobs. Run affected dashboard checks inside `test` even after a suite failure. Preserve separate master push tests, scheduled and manual audits, integration and preview dispatches.

**Why** GitHub sends workflow notifications per run. Grouping keeps the required check names and read-only permissions. The shared job uses Ubuntu 24.04 with a 25-minute limit. Dashboard shares its result and retries.

**Where** `brain/impact.json`, `.repo/baseline.json`, `.github/workflows/evidence.yml`, `.github/workflows/baseline.yml`, `.github/workflows/test.yml`, `.github/workflows/dashboard.yml`, `.github/actions/pr-test/**`

**Tests** `tests/test_pr_checks.py`, `.repo/test`, `dashboard/check`, `.repo/scan`

**Evidence** [GitHub workflow notifications](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs) and the [shared template](https://github.com/Arzaroth/skills/pull/22).

**Revisit** If Dashboard needs an independent required check, if the public checkout becomes private or if the test job exceeds its time budget.
