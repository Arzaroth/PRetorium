# Next changes

M0, M1 and M3 are complete. Continue with [M4](ROADMAP.md#m4---rehearse-the-complete-cutover).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Compare GitLab answers.** The port of the PR commands is tested against recorded GitLab answers only. Compare it with the old helper on a real project. This needs a GitLab login, and it is the last open part of [M2](ROADMAP.md#m2---complete-gitruvius-and-tarsci-parity).
2. **Rehearse the cutover.** Begin [M4](ROADMAP.md#m4---rehearse-the-complete-cutover) with disposable copies of every consumer.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius follows the
[operator contract](contracts/operations/README.md).
