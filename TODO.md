# Next changes

M0 and M1 are complete. Continue with [M2](ROADMAP.md#m2---complete-gitruvius-and-tarsci-parity).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Move the scanner and the comparison.** Port the behaviour and regression tests of the root security and comparison scripts to TarsCI.
2. **Finish Gitruvius.** Add the command that reads the review evidence. It uses the shared reader in `libs/review`.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius follows the
[operator contract](contracts/operations/README.md).
