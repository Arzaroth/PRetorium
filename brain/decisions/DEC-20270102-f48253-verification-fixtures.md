# DEC-20270102-f48253 Define verification answers before TarsCI exists

**Kind** ADR

**Status** active

**Who** The owner approved TarsCI and its planned contract. The maintainers chose the cases and the record fields.

**When** 2027-01-02

**What** Fix the expected answers for selection, result acceptance and checker qualification. Run the workload when no rule covers a changed file. Judge a candidate with the definition from trusted policy. Count a local run only through an approved collector.

**Why** An implementation written first would define its own success. The frozen selector stays silent when a candidate removes the workload or replaces the script, and a job without work is green.

**Where** `contracts/verification/selection.json`, `contracts/verification/results.json`, `contracts/verification/qualification.json` and `brain/architecture/verification.md`.

**Tests** `tests/contracts/test_verification.py` runs the frozen selector on every selection case and checks the labels of the result and qualification cases.

**Evidence** The `frozen` and `difference` fields in `contracts/verification/selection.json`. DEC-20261231-2e9da2 already separates the checker from the change it judges.

**Revisit** When TarsCI gains its first implementation, another collector is approved or a check needs an outcome these records cannot express.

**Alternatives** Keep silence as the answer for unaffected and unknown changes. Trust counts reported by the run.

**Consequences** Undeclared dependencies cost extra runs until policy maps them. Every result has to record its inputs, including the toolchain and environment.
