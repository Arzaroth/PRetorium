# Next changes

M0 is complete. Continue with [M1](ROADMAP.md#m1---establish-the-blood-workspace).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Start TarsCI in the workspace.** Give it its own package and check its answers against the [verification fixtures](contracts/verification/README.md).
2. **Define the evidence record.** Give a review the repository ID, base, head, run and reviewed range that the comment cannot carry. Reject a review after its PR moved to another base, and let sOCRates review that head again.
3. **Tidy the comparison.** Remove the case for a revision without the programs.
4. **Repost a lost review status.** If the publisher stops between its comment and its status, no later scan repeats the status and the PR stays blocked. Keep the result until GitHub accepts the status.
5. **Explain a stalled merge in the dashboard.** A merging job without a reason shows no lane alert although `mvq health` reports it.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).
