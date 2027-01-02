# Next changes

M0 is complete. Continue with [M1](ROADMAP.md#m1---establish-the-blood-workspace).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Start TarsCI in the workspace.** Give it its own package and check its answers against the [verification fixtures](contracts/verification/README.md).
2. **Stop paying for empty reviews.** When a PR selects no files, sOCRates must neither spend an attempt nor record a reviewed commit. Let a follow-up with nothing to review keep the earlier full review valid. Use the [attempt fixtures](contracts/review/README.md).
3. **Define the evidence record.** Give a review the repository ID, base, head, run and reviewed range that the comment cannot carry. Reject a review after its PR moved to another base.
4. **Tidy the comparison.** Remove the case for a revision without the programs.
5. **Explain a stalled merge in the dashboard.** A merging job without a reason shows no lane alert although `mvq health` reports it.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).
