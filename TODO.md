# Next changes

M0 is complete. Continue with [M1](ROADMAP.md#m1---establish-the-blood-workspace).
Work in PRetorium only. Keep skills, sOCRates, Mergeval and managed baselines
frozen. Existing services continue unchanged. This list authorizes no service
enrollment, deployment, release or deletion.

1. **Import the Mergeval dashboard.** It is the last [layer](brain/migration.md#m1---import-in-reviewable-parts).
2. **Fix the review reader.** Read the whole report against the [review fixtures](contracts/review/README.md) in a shared library. Keep the upstream reader unchanged.
3. **Start TarsCI in the workspace.** Give it its own package and check its answers against the [verification fixtures](contracts/verification/README.md).
4. **Tidy the comparison.** Remove the case for a revision without the programs once no open branch predates the imports.

Leave result reuse disabled until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).
