# Next changes

M0, M1, M3 and M4 are complete. [M5](ROADMAP.md#m5---coordinated-cutover) needs its own approval.
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Compare GitLab answers.** The port of the PR commands is tested against recorded GitLab answers only. Compare it with the old helper on a real project. This needs a GitLab login, and it is the last open part of [M2](ROADMAP.md#m2---complete-gitruvius-and-tarsci-parity).
2. **Choose the home of the private audit.** The [inventory page](brain/inventory.md) names two candidates.
3. **Plan the cutover window.** The owner approves the [M5 sequence](brain/migration.md#m5---coordinated-cutover), its services and its releases.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius follows the
[operator contract](contracts/operations/README.md).
