# Repository inventory and infrastructure

The original question was why [fleet.json](https://github.com/Arzaroth/skills/blob/e81d8744efffed95d2347619ccab25a4abc94963/fleet.json) lives in a skills repository. The [weekly workflow](https://github.com/Arzaroth/skills/blob/e81d8744efffed95d2347619ccab25a4abc94963/.github/workflows/fleet.yml) uses that list to compare public projects with a managed baseline. The [reader](https://github.com/Arzaroth/skills/blob/e81d8744efffed95d2347619ccab25a4abc94963/skills/new-repo/scripts/fleet.py) rejects private entries in remote mode. A separate local inventory can contain private entries. Keep that separation throughout migration.

| Owner | Responsibility |
| --- | --- |
| PRetorium and Gitruvius | Define the schema, use synthetic examples, compare desired and observed revisions, explain results and validate proposed changes. |
| Private operations configuration | Store actual repository membership, desired versions, workflow variants, approved exceptions, rollout cohorts and schedule. Decide its permanent home before moving the job. |
| Necronomiconf and host tooling | Provision machines, runners, credentials, timers, service configuration and capacity. Supply inputs at runtime. |
| Skills | Describe when to use the tools and how to interpret the results. Preserve existing entry points for installed consumers. |

Necronomiconf is a candidate for deploying the operational configuration. A separate private configuration repository would make sense if policy ownership or access differs from host administration. Choose by who can read and approve the inventory. Neither choice requires placing machine management inside Gitruvius.

## First read-only audit

1. Read an operator-approved baseline revision, schema, repository IDs, expected tool pins, workflow mode and exceptions with owners and expiry. Reject duplicate identities and ambiguous local paths. Never derive desired versions from observed values or the proposed PR.
2. Resolve a target once and record its commit. Use the forge tree and blob APIs at that revision for public inputs. Avoid checkout and execution. For explicitly authorized local inputs use the selected revision and a separate output destination. Keep private names, paths, errors and totals out of public jobs.
3. Compare the manifest, managed file contents, modes, tool pins and grouped or standard workflows. Report verified matches, drift, approved time-limited exceptions and unknowns separately. A verified missing file is drift. Incomplete trees, rate limits and permission failures are unknown and must fail the audit.
4. Save machine-readable and human-readable results with both revisions. Replay against the legacy reader on the same inputs. Explain each disagreement and rehearse a failed run and rollback before handing over the timer.

Keep the old job authoritative until parity. Remove its public list and workflow in a follow-up skills PR only after the new private schedule has run successfully and has a rollback source. Previously published history remains public.

## Possible growth

After read-only operation proves useful, generate a proposed diff for one explicitly selected repository. Recheck the target before writing, open a normal reviewable PR, detect an existing repair before retrying and keep merges under Mergeval policy. Expand only by deliberate cohorts. Track exceptions and reversions without auto-accepting observed pins or granting the CLI standing write access.
