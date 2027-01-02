# Language and distribution

## What Python solved

The [PR helpers](https://github.com/Arzaroth/skills/commit/965b33c8235c08d01d55b9510fd3c232895aebaa) and [release and documentation helpers](https://github.com/Arzaroth/skills/commit/0091a72caa193fb8a7b2e11e9be38ddbe23671ab) appeared together in October. Standard-library scripts made JSON, subprocesses, fixtures and quick edits cheap. Copying checks into a repository also lets its CI run the exact version reviewed with the change, offline.

That convenience has a cost. A change to one validator must be carried into many checkouts. An earlier sample found 52 matching script copies. The count was a snapshot. Recount against fixed revisions before sizing the rollout.

| Option | Benefit | Decision |
| --- | --- | --- |
| Keep copying scripts | Simple local edits and self-contained checks | Preserve compatibility while migrating. Avoid expanding the copied surface. |
| Pin a Python wheel or bundle a Python executable | One distribution, fewer copies | A wheel experiment passed six reviewer tests and nine scenario imports. It still leaves packaging, version skew and imports in both directions. Skip this intermediate migration. |
| Standalone Go CLI | Practical for an independent governance tool | Fallback if governance becomes independent. It would duplicate contracts and tooling already in Blood. |
| Compiled Blood components | One language for review, integration, verification and governance | Chosen. Cross-platform delivery is already available. Compare iteration time and correctness against existing implementations. |

## Helper inventory

PRetorium takes over 18 production Python responsibilities. Twelve scripts
live in skill directories and six validators ship inside the baseline assets.
Import their regression cases with the behavior. A command can share code with
other commands without preserving a one-script-per-command layout. The
[operator contract](../contracts/operations/README.md) maps each subcommand.

| Source in the [skills reference](https://github.com/Arzaroth/skills/tree/581f2b0a39523310922a89d705e79e8e61bff9ec/skills) | Helpers | Destination |
| --- | --- | --- |
| babysit-pr | `ocr.py`, `classify.py`, `forge.py` | Shared review and forge libraries |
| babysit-pr | `prctl.py`, `prwatch.py`, `claim_fix.py` | Gitruvius PR operations, observation and local fix claims |
| docs-update | `docscheck.py` | Documentation scope and link checks |
| merge-stack | `squashctl.py` | Explicit GitLab administration with crash-safe restoration |
| gh-release | `versiontool.py`, `relwatch.py` | Version checks and release observation |
| new-repo | `baseline.py`, `fleet.py` | Baseline management and repository audits |
| new-repo baseline | `stack.py`, `brain.py`, `decisions.py`, `reviewers.py` | Gitruvius rules for integrity, knowledge, decisions and reviewer limits |
| new-repo baseline | `evidence.py`, `security.py` | TarsCI comparison and scan execution under the repository's policy |

Gitruvius owns the operator commands and the remaining governance helpers.
It invokes pinned TarsCI for verification workloads and translates results
back to the existing interfaces. The review and merge services depend
only on the libraries they need. The baseline templates, workflow definitions
and scanner configuration move with their tests. Consumers use pinned binaries,
thin task entry points and project-specific checks.

## Boundaries for removal

- **Checks.** Keep frozen copies intact through rehearsal. Preserve command names, arguments, working directory, output, exit codes, skill permission rules and the ability to run offline. Test both a project scenario importing shared code and the shared runner loading a project scenario. Compare clean, stale, malformed, missing and unreadable inputs against the same revision. Pin the replacement by version and digest before removing any copy.
- **Mergeval.** The [adapter](https://github.com/Arzaroth/Mergeval/tree/23a23b592b3a3df0de883b65e732c4ca75a153fe/mergeval) owns effects around a Blood engine. Test SQLite transactions and restart, socket peer identity, credential isolation and certificate verification separately. An unproven boundary blocks completion of M3. Use maintained system TLS and cryptography, following the [review service](https://github.com/Arzaroth/sOCRates/tree/83f67f09a50b48e7fba60297e3d52a5bbc2fa560/src) where applicable. Never introduce a custom cryptographic implementation.
- **Skills.** Move every responsibility in the inventory. Rehearse the prepared skills in a disposable copy of each installation with its actual permission rules. Check allowed commands and refused mutations before removing helpers. Preserve the frozen installations and their dependencies until the refreshed installations pass the same checks. Leave instructions, human decisions and tool invocation permissions with each skill.
- **Lua.** [The render-plan filters](https://github.com/Arzaroth/skills/commit/23d76feb93e16379ed9a0a88a41ead5d89e0c574) run inside Pandoc and transform its document tree. They stay there.

For each replacement, compare the pinned old and new builds on identical inputs, record the differences and verify rollback to the old pin. A successful build alone does not demonstrate parity.
