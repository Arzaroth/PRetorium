# Next changes

Start with [M0](ROADMAP.md#m0---freeze-and-capture). Work in PRetorium only.
Keep skills, sOCRates, Mergeval and managed baselines frozen. Existing
services continue unchanged. No source import, service enrollment, deployment,
release or deletion is authorized by this list.

1. **Inventory the consumers.** The [source ledger](brain/migration.md#source-ledger) holds the frozen revisions. Record baseline consumers, schedules and external references privately. Recheck the pins before each import.
2. **Collect examples of friction.** The [review fixtures](contracts/review/README.md) cover evidence and attempts. Add sanitized examples of agent friction, missed defects and false alarms with an independent expected outcome.
3. **Define the contracts.** Agree on versioned evidence, baseline format, operator commands and outputs, permissions and failure modes for the [helper inventory](brain/languages.md#helper-inventory). Record which checks run on shared changes, what constitutes zero work and how a trusted checker evaluates its own replacement. Include an offline consumer and an unauthorized write case.
4. **Import the first layer.** The [rehearsed layers](brain/migration.md#m1---import-in-reviewable-parts) are ready once the contracts are. Keep the private recovery copies before the first import.

For TarsCI, record the inputs and expected observations of a single check.
Test a fresh run, a changed dependency and an untrusted result against the
[verification contract](brain/architecture/verification.md). Capture them as
fixtures before implementing selection or caching.

M1 begins with the workspace and fixtures. Implement compatibility in PRetorium
against the frozen references. Keep the upstream reader unchanged.
