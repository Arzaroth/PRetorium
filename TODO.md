# Next changes

M0 is complete. Continue with [M1](ROADMAP.md#m1---establish-the-blood-workspace).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Verify the packages.** Build each program from its own sources and the shared libraries alone. Test new readers with old reports and the reverse.
2. **Tidy the comparison.** Remove the case for a revision without the programs.
3. **Keep replayable events.** Record what each service received and decided, so that the cutover can compare both versions on the same input.
4. **Repost a lost review status.** If the publisher stops between its comment and its status, no later scan repeats the status and the PR stays blocked. Keep the result until GitHub accepts the status.
5. **Explain a stalled merge in the dashboard.** A merging job without a reason shows no lane alert although `mvq health` reports it.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).
