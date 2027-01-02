# Next changes

Start with [M0](ROADMAP.md#m0---freeze-and-capture). Work in PRetorium only.
Keep skills, sOCRates, Mergeval and managed baselines frozen. Existing
services continue unchanged. No source import, service enrollment, deployment,
release or deletion is authorized by this list.

1. **Inventory the consumers.** The [source ledger](brain/migration.md#source-ledger) holds the frozen revisions. Record baseline consumers, schedules and external references privately. Recheck the pins before each import.
2. **Collect examples of friction.** The [review fixtures](contracts/review/README.md) cover evidence and attempts. Add sanitized examples of agent friction, missed defects and false alarms with an independent expected outcome.
3. **Import the first layer.** The [rehearsed layers](brain/migration.md#m1---import-in-reviewable-parts) are ready. Keep the private recovery copies before the first import.

TarsCI starts from its [verification fixtures](contracts/verification/README.md).
Implement selection and result acceptance against them. Leave reuse disabled
until a fresh full run confirms it. Gitruvius starts from the
[operator contract](contracts/operations/README.md).

M1 begins with the workspace and fixtures. Implement compatibility in PRetorium
against the frozen references. Keep the upstream reader unchanged.
