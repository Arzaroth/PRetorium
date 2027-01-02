# Evaluation cases

Small synthetic cases for judging a reviewer, a skill or a check. They cover
what a good judge should catch, what it should leave alone and where agents
waste effort. See [how to compare](../../brain/architecture/evaluations.md).

| File | Contents |
| --- | --- |
| [defects.json](defects.json) | Pairs of snippets. One has a defect confirmed during this migration. Its twin looks similar and is correct. |
| [friction.json](friction.json) | Short traces of agent work, the wasted steps and the component that should prevent them. |

Each pair shares one `claim` and one `reproducer`. The tests run the reproducer
against both. It must fail on `defect` and pass on `valid`, so the label comes
from behaviour and not from a reviewer's opinion. `origin` links the change or
fixture where the defect was found.

Show a judge the claim and one snippet, never the variant name, the reproducer
or the twin. Blocking `valid` is a false alarm. Accepting `defect` is a miss.
Report both by `family`.

In a trace, `wasted` numbers the steps that added nothing. One case has none:
asking before an unapproved deletion is part of the task.

## Limits

- These cases are public. Use them as regression cases. A held-out set has to
  stay private and cover other families.
- The friction traces condense incidents reported by the operator. They show
  what happens, not how often.
- Nine pairs cannot rank two reviewers. They can only expose a judge that
  misses a known defect or blocks sound code.
