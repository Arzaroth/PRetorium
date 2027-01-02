# Operator contract

These files fix the command surface Gitruvius has to offer and the cases where
it has to stop. All names and replies are synthetic.

| File | Contents |
| --- | --- |
| [commands.json](commands.json) | The destination of every frozen helper and subcommand, its authority and the frozen exit codes. |
| [cases.json](cases.json) | Refusals and failures, run against the frozen helpers behind a fake forge. |
| [baseline.json](baseline.json) | A draft of the next baseline manifest and its upgrade, offline and identity cases. |
| [observed.json](observed.json) | The frozen command lines and what the helpers did. Written by the replay, never by hand. |

`mise run replay` reads the options of every [pinned helper](../review/sources.json)
from its own parser. A command that appears or disappears there fails the tests
until `commands.json` gives it one destination.

## Authority

| Authority | The command may |
| --- | --- |
| `read` | Read the repository and the forge. |
| `local` | Write in the checkout or in the operator's local state. |
| `execute` | Run project code or a scanner. |
| `forge` | Change a PR. |
| `admin` | Change a project setting. |

A command never exceeds its authority, whatever credentials it finds. Writing to
a forge needs the full repository address. Commands marked `runs: tarsci` keep
their name in Gitruvius and hand the work to the pinned TarsCI.

## Exit codes

Keep the frozen codes. They differ between helpers, so a caller reads them per
command. PR commands gain code 4 for an unknown outcome: the request was sent,
the reply was lost and reading the PR did not settle it. The caller must not
repeat the write.

## Cases

Each step lists the exit code, the forge writes and whether the checkout
changed. The replay records every request and rejects an unplanned or missing
one. A helper under `.repo/` runs from the synced checkout. Where the frozen behaviour is wrong, `expect` holds the required result
and `difference` explains it. Gitruvius must refuse a merge that does not name
the expected head, and read the PR back after a lost reply.

## Baseline

The draft manifest replaces copied validators with two pinned tools. `retired`
keeps the digest of the last copy so that an upgrade can recognize an edited file
and a rollback can restore the original. `executable` also names the retired files
that could run. A missing or wrong tool always fails the
check. Gitruvius passes these cases. Those about identity and attribution have no
implementation yet.

Author identity and the attribution rule stay with the operator. They apply
before the first commit, even without a remote, and never enter a tracked file.
