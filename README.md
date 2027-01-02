<img src="icon.png" alt="PRetorium eagle" width="128">

# PRetorium

PRetorium aims to reduce the human attention required per trustworthy change. People and agents will use the same tools to check their work, obtain independent review and submit a change for integration.

One Blood workspace will share a toolchain, repository checks and evidence formats. Each program will ship independently.

| Component | Responsibility | Authority |
| --- | --- | --- |
| [sOCRates](https://github.com/Arzaroth/sOCRates) | Review a particular change and publish evidence | Review GitHub App |
| [Mergeval](https://github.com/Arzaroth/Mergeval) | Decide whether that change can land and verify the result | Separate merge GitHub App |
| <img src="art/Gitruvius.png" width="24" alt=""> Gitruvius | Check repositories, prepare candidates and manage delivery operations | Local CLI using explicit operator permissions |

**Planning stage.** The existing projects remain authoritative. There is no PRetorium binary to install or service to enable.

## Start here

- [Vision](VISION.md) describes the workflow we want and how to measure it.
- [Next changes](TODO.md) covers the review compatibility issue and import prerequisites.
- [Roadmap](ROADMAP.md) gives the delivery order.
- [Handbook](brain/BRAIN.md) explains the choices, source revisions and rollback procedure.

## Artwork

PRetorium uses the Aquila mark. Gitruvius uses the [Attic drawing](art/Gitruvius.svg). The [TarsCI mark](art/TarsCI.svg) shows one sphere becoming two. sOCRates and Mergeval keep their owl and grail.

## Licence

[MIT](LICENSE)
