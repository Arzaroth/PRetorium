# DEC-20261227-ddcf9f Coordinator

**Kind** ADR

**Status** active

**Who** The user requested an opt-in GitHub App on a single host. The agent chose Unix peer credentials, SQLite and trusted workflow dispatch.

**When** 2026-12-27

**What** Authorize a named operator for one reviewed head. Serialize per repository and branch. Verify an exact integration before using GitHub's PR API. Limit initial policies to the personal owner.

**Why** A dispatch result alone says nothing about which tree ran. The merge API has no target precondition.

**Where** `apps/mergeval/mergeval/**`

**Tests** `apps/mergeval/tests/**`

**Evidence** [GitHub merge endpoint](https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request) and the project brief.

**Revisit** Before allowing another owner, runner class or merge method.

**Alternatives** Direct ref updates miss PR policy enforcement. A distributed coordinator would require fencing at the forge.

**Consequences** Other writers must respect serialization. Ambiguous writes require reconciliation.
