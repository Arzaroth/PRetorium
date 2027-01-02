---
name: release
description: Check readiness for an explicitly authorized PRetorium component release.
---

There are no releasable components yet. `mise run package` builds candidates for inspection only. Keep changes under Unreleased. Do not tag or publish planning documents.

Before the first release, agree on component version namespaces, build, verification and rollback commands in the handbook. Require a reproducible build, coverage and a successful restore rehearsal for the chosen component. Record a release bump decision and cite its ID in the branch-prefixed release commit. Update only that component's version and change log through a ready PR. Verify the merged tree, checks and intended artifact digest before an authorized release. Verify the published tag and mirror. Deployment requires separate authorization.
