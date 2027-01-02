# PRetorium handbook

- [What are we trying to improve?](../VISION.md) Start with the engineering principles and the lost-response example.
- [What should I work on next?](../TODO.md) The [roadmap](../ROADMAP.md) gives the order and completion criteria.
- [Which component can act on a pull request?](architecture/platform.md) The [glossary](glossary.md) defines the terms.
- [How will the workspace check its own tools?](architecture/platform.md#how-pretorium-checks-itself)
- [Where do reviews, credentials and Git objects live?](socrates/services.md) See the [review lifecycle](socrates/reviews.md) and the [dashboard](socrates/dashboard.md).
- [How does Mergeval authorize and recover a merge?](mergeval/architecture.md) See its [tools](mergeval/stack.md), [dashboard](mergeval/dashboard.md) and [operations](../apps/mergeval/OPERATIONS.md).
- [When does a review count, and what does it cost?](../contracts/review/README.md)
- [Which commands will Gitruvius offer, and when must they refuse?](../contracts/operations/README.md)
- [Which Gitruvius commands work today?](../apps/gitruvius/README.md)
- [What does an agent do?](architecture/agents.md) See the [verification contract](architecture/verification.md) for what it must prove.
- [What can TarsCI answer today?](../apps/tarsci/README.md)
- [Which cases must TarsCI get right?](../contracts/verification/README.md)
- [Which results can TarsCI reuse and what must run again?](architecture/verification.md#reuse-a-result)
- [What do I need to test or accept before a GitHub Release?](architecture/acceptance.md)
- [How will we evaluate skills, reviewers and checks?](architecture/evaluations.md) The [first cases](../contracts/evaluation/README.md) are public regression examples.
- [What moves, and how do we roll back?](migration.md) Start with the pinned sources and the review contract.
- [Why Blood? What happens to Python and Lua?](languages.md)
- [Which records belong outside this repository?](inventory.md)
- [Which decisions have been made?](decisions/README.md) Each record includes its evidence and a reason to revisit it.

Keep settled choices in decision records, future work on the roadmap and immediate acceptance checks in TODO. Move completed work into the [change log](../CHANGELOG.md). Keep operational records private.
