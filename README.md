<img src="icon.png" alt="PRetorium eagle" width="128">

# PRetorium

PRetorium aims to reduce the human attention required per trustworthy change. People and agents will use the same tools to check their work, obtain independent review and submit a change for integration.

Four programs will share a Blood workspace, repository checks and evidence formats. Each will ship independently.

| Component | Responsibility | Authority |
| --- | --- | --- |
| [sOCRates](https://github.com/Arzaroth/sOCRates) | Review a particular change and publish evidence | Review GitHub App |
| [Mergeval](https://github.com/Arzaroth/Mergeval) | Decide whether that change can land and verify the result | Separate merge GitHub App |
| <img src="art/Gitruvius.png" width="24" alt=""> Gitruvius | Manage repository policy, prepare candidates and explain delivery decisions | Local CLI using explicit operator permissions |
| <img src="art/TarsCI.png" width="24" alt=""> [TarsCI](brain/architecture/verification.md) | Plan and run checks, record evidence and assess reuse | Trusted verification under approved policy, with no merge or release power |

**Migration in progress.** [sOCRates](apps/socrates/README.md) and [Mergeval](apps/mergeval/README.md) are imported and tested here. [TarsCI](apps/tarsci/README.md) answers its first questions. [Gitruvius](apps/gitruvius/README.md) checks decision records, the handbook, reviewer limits and releases, handles PRs and keeps the shared baseline in sync. The existing projects remain authoritative and the live services still deploy from them. There is no PRetorium binary to install or service to enable.

## Start here

- [Vision](VISION.md) describes the workflow we want and how to measure it.
- [Next changes](TODO.md) covers the review compatibility issue and import prerequisites.
- [Roadmap](ROADMAP.md) gives the delivery order.
- [Handbook](brain/BRAIN.md) explains the choices, source revisions and rollback procedure.

## Artwork

PRetorium uses the Aquila mark. Gitruvius uses the [Attic drawing](art/Gitruvius.svg). TarsCI uses [Paradox](art/TarsCI.png), two spheres inside a single black disc. sOCRates and Mergeval keep their owl and grail.

## Licence

[MIT](LICENSE)
