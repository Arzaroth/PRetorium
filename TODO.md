# Next changes

M0 and M1 are complete. Continue with [M3](ROADMAP.md#m3---complete-the-blood-implementation).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Qualify the checkers.** Show that a missing test, a broken checker and a stale result are each refused, as the [platform page](brain/architecture/platform.md#how-pretorium-checks-itself) asks.
2. **Compare GitLab answers.** The port of the PR commands is tested against recorded GitLab answers only. Compare it with the old helper on a real project. This needs a GitLab login, and it is the last open part of [M2](ROADMAP.md#m2---complete-gitruvius-and-tarsci-parity).
3. **Rehearse the cutover.** Begin [M4](ROADMAP.md#m4---rehearse-the-complete-cutover) with disposable copies of every consumer.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius follows the
[operator contract](contracts/operations/README.md).
