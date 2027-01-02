# Glossary

- **Baseline** means the approved project checks, workflow variant and tool versions at a trusted revision. A green baseline says nothing about whether a reviewer approved a change.
- **Evidence** records what ran, against which revision, who reported it and the outcome. Mergeval evaluates it under repository policy.
- **Head** is the exact proposed commit. **Base** is the target commit used for a comparison. A branch name can move between checks.
- **Attempt** counts a review execution, including a failed one. Repeated notifications of the same execution count once.
- **Inventory** maps repositories to their desired baseline, exceptions and rollout state. **Drift** is a verified difference. Unreadable state is unknown.
- **Shadow run** reads a fixed input or isolated copy of state and records intended effects. It has no production write credentials.
- **OCR** is the Open Code Review executable that sOCRates runs.
- **Ledger** is the durable history of review attempts and publication for each PR. **Delta** is the range from a published head to the current one.
- **Lane** is a repository and target branch that Mergeval serves. **Candidate** is the temporary integration of one reviewed head with one target tip.
