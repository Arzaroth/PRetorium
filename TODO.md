# Next changes

M0 and M1 are complete. Fix the two defects below, then continue with [M2](ROADMAP.md#m2---complete-gitruvius-and-tarsci-parity).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Repost a lost review status.** If the publisher stops between its comment and its status, no later scan repeats the status and the PR stays blocked. Keep the result until GitHub accepts the status.
2. **Explain a stalled merge in the dashboard.** A merging job without a reason shows no lane alert although `mvq health` reports it.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).
