# Next changes

M0 and M1 are complete. Continue with [M2](ROADMAP.md#m2---complete-gitruvius-and-tarsci-parity).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Move the scanner and the comparison.** Port the behaviour and regression tests of the root security and comparison scripts to TarsCI.
2. **Start Gitruvius.** Implement the read-only commands first and compare each answer with the frozen helpers.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).
