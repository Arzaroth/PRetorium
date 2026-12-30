# Language and distribution

## What Python solved

The [PR helpers](https://github.com/Arzaroth/skills/commit/965b33c8235c08d01d55b9510fd3c232895aebaa) and [release and documentation helpers](https://github.com/Arzaroth/skills/commit/0091a72caa193fb8a7b2e11e9be38ddbe23671ab) appeared together in October. Standard-library scripts made JSON, subprocesses, fixtures and quick edits cheap. Copying checks into a repository also lets its CI run the exact version reviewed with the change, offline.

That convenience has a cost. A change to one validator must be carried into many checkouts. An earlier sample found 52 matching script copies. The count was a snapshot. Recount against fixed revisions before sizing the rollout.

| Option | Benefit | Decision |
| --- | --- | --- |
| Keep copying scripts | Simple local edits and self-contained checks | Preserve compatibility while migrating. Avoid expanding the copied surface. |
| Pin a Python wheel or bundle a Python executable | One distribution, fewer copies | A wheel experiment passed six reviewer tests and nine scenario imports. It still leaves packaging, version skew and imports in both directions. Skip this intermediate migration. |
| Standalone Go CLI | Practical for an independent governance tool | Fallback if governance becomes independent. It would duplicate contracts and tooling already in Blood. |
| Compiled Blood components | One language for the review service, merge engine and governance rules | Chosen. Cross-platform delivery is already available. Compare iteration time and correctness against existing implementations. |

## Boundaries for removal

- **Checks.** Keep the six shared Python validators while repositories consume them. Preserve command names, arguments, working directory, output, exit codes, skill permission rules and the ability to run offline. Test both a project scenario importing shared code and the shared runner loading a project scenario. Compare clean, stale, malformed, missing and unreadable inputs against the same revision. Pin the replacement by version and digest before removing any copy.
- **Mergeval.** The [adapter](https://github.com/Arzaroth/Mergeval/tree/23a23b592b3a3df0de883b65e732c4ca75a153fe/mergeval) owns effects around a Blood engine. Test SQLite transactions and restart, socket peer identity, credential isolation and certificate verification separately. Keep the existing boundary wherever Blood lacks proven support. Use maintained system TLS and cryptography, following the [review service](https://github.com/Arzaroth/sOCRates/tree/03af8cd354fb3dfbcefa3da92a6e39ad8e20271f/src) where applicable. Never introduce a custom cryptographic implementation.
- **Skills.** Start with [new-repo](https://github.com/Arzaroth/skills/tree/e81d8744efffed95d2347619ccab25a4abc94963/skills/new-repo). Consider deterministic parsing or policy checks from babysit-pr, docs-update, merge-stack and gh-release only after two consumers need them. Leave instructions, human decisions and tool invocation permissions with each skill.
- **Lua.** [The render-plan filters](https://github.com/Arzaroth/skills/commit/23d76feb93e16379ed9a0a88a41ead5d89e0c574) run inside Pandoc and transform its document tree. They stay there.

For each replacement, compare the pinned old and new builds on identical inputs, publish the differences and verify rollback to the old pin. A successful build alone does not demonstrate parity.
