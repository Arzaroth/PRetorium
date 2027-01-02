# Evaluation cases

Small synthetic cases for judging a reviewer, a skill or a check. They cover
what a good judge should catch, what it should leave alone and where agents
waste effort. See [how to compare](../../brain/architecture/evaluations.md).

| File | Contents |
| --- | --- |
| [defects.json](defects.json) | Pairs of snippets. One has a defect confirmed during this migration. Its twin looks similar and is correct. |
| [friction.json](friction.json) | Short traces of agent work, the wasted steps and the component that should prevent them. |
| [delivery.json](delivery.json) | What delivering a change cost in December 2026, before the cutover. |

Each pair shares one `claim` and one `reproducer`. The tests run the reproducer
against both. It must fail on `defect` and pass on `valid`, so the label comes
from behaviour and not from a reviewer's opinion. `origin` links the change or
fixture where the defect was found.

Show a judge the claim and one snippet, never the variant name, the reproducer
or the twin. Blocking `valid` is a false alarm. Accepting `defect` is a miss.
Report both by `family`.

In a trace, `wasted` numbers the steps that added nothing. One case has none:
asking before an unapproved deletion is part of the task.

## Delivery before the cutover

[One script](../../tests/cutover/effort.py) reads the public repositories:

```sh
python3 tests/cutover/effort.py 2026-12-01 2026-12-31 fleet.json
```

| All 15 repositories | |
| --- | --- |
| Merged PRs | 488 |
| Check minutes per merged PR | 73, between 1 and 129 by repository |
| Review threads per merged PR | 1.5 |
| Check runs that failed in the end | 185 |
| Runs that passed on a rerun | 194 |
| PRs that revert another one | 0 |

Both dates count. Check minutes add up every attempt of every workflow run for a PR, including runs for PRs that were not merged.
Waiting for a free runner counts too. A run that passes on a rerun points to an unreliable check or a cancelled run, not to a
defect.

Unknown: human minutes, interruptions, model cost, escaped defects and changes blocked by a wrong finding. No revert does not
mean no escaped defect, because fixes land as ordinary PRs. Compare each repository with itself. Their size and checks differ too
much for a ranking.

## Limits

- These cases are public. Use them as regression cases. A held-out set has to
  stay private and cover other families.
- The friction traces condense incidents reported by the operator. They show
  what happens, not how often.
- Nine pairs cannot rank two reviewers. They can only expose a judge that
  misses a known defect or blocks sound code.
