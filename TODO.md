# Next changes

M0 is complete. Continue with [M1](ROADMAP.md#m1---establish-the-blood-workspace).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Import Mergeval.** Follow the [runbook](brain/migration.md#m1---import-in-reviewable-parts). Recheck the [pin](brain/migration.md#source-ledger) first and keep the import mechanical.
2. **Measure both programs.** The comparison covers sOCRates. Add Mergeval's policy workload and remove the empty-base case.
3. **Fix the review reader.** Read the whole report against the [review fixtures](contracts/review/README.md) in the shared library. Keep the upstream reader unchanged.

TarsCI starts from its [verification fixtures](contracts/verification/README.md).
Implement selection and result acceptance against them. Leave reuse disabled
until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).
