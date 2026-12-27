# DEC-20261227-70794c Project baseline

**Kind** Rule

**Status** active

**Who** The user requires the shared baseline. The agent chose Python and uv.

**When** 2026-12-27

**What** Publish under MIT as requested. Lock development dependencies and test on hosted Linux with at least 98% coverage. Keep the service on the standard library with system OpenSSL.

**Why** A small runtime makes the host installation reproducible without installing Python packages as root.

**Where** `LICENSE`, `icon.svg`, `.repo/**`, `.github/workflows/**`, `.agents/skills/**`, `.claude/skills/**`, `.gitignore`, `.mise.toml`, `.python-version`, `pyproject.toml`, `uv.lock`, `mise-tasks/**`, `brain/impact.json`

**Tests** `.repo/test`, `.repo/lint`

**Evidence** Project setup request and shared repository baseline.

**Revisit** When changing runtime or CI host.
