# DEC-20261229-cd3eb8 Owner policy

**Kind** ADR

**Status** active

**Who** The user requested deployment configuration outside the engine. The agent chose a required global list of exact owner names.

**When** 2026-12-29

**What** Require `allowed_owners` at startup. Blood checks the owner of every configured repository before serving any lane. Read the owner and repository for GraphQL from the same validated lane used for REST.

**Why** A deployment can restrict enrollment without compiling the account name into the service or querying another owner's reviews during recovery.

**Where** `apps/mergeval/engine/commands.blood`, `apps/mergeval/engine/policy.blood`, `apps/mergeval/engine/review.blood`, `apps/mergeval/mergeval/service.py`, `apps/mergeval/mergeval/policy.py`, `.repo/scenario.py`

**Tests** `apps/mergeval/tests/test_policy.py`, `apps/mergeval/tests/test_service.py`, `apps/mergeval/tests/test_github.py`, `apps/mergeval/tests/test_engine.py`, `apps/mergeval/tests/test_preview.py`

**Evidence** The pilot previously repeated the rollout owner in validation and both GraphQL queries. The lane fingerprint already includes the full repository name.

**Revisit** Before accepting untrusted config sources or changing the identity covered by dry-run evidence.

**Alternatives** Inferring the permitted owners from requested lanes would let a newly added lane authorize its own owner.

**Consequences** Existing config must gain the list before startup. Adding another permitted owner never changes an existing lane's proof. Moving the lane to another owner changes the repository name and invalidates the proof.
