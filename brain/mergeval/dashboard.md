# Reading the merge dashboard

The optional console shows the active FIFO in each lane. Select a job to trace
the PR head and target through the integration candidate. The diagram shows
the inputs at dispatch. A pending target means the worker has yet to select it.
The Actions link opens the recorded run. A preview is advisory and a verified
dry run leaves the PR open. A held lane needs [reconciliation](../../apps/mergeval/OPERATIONS.md#recovery).

History includes the 50 newest terminal jobs by job ID per lane. The queue
shows up to five recent results when idle. Open **Revision history** for all
visible attempts across branches matching the repository ID, PR number and
full head. The same key selects the sOCRates review. A missing match stays
unavailable. Neither dashboard participates in consent or eligibility.

## Dashboard checks

The PR `test` job runs `dashboard/check` for changes to `dashboard/`, `icon.png`,
`.mise.toml`, the dashboard push workflow or the shared test action. The action
fetches the public merge history to compare the PR head with its merge base.
This includes removals and moves out of the dashboard. The step runs even if
the backend tests fail, unless the job is cancelled. Pushes to `master`
still run the standalone Dashboard workflow.

## Build and serve privately

On a trusted build machine with the [repository tools](stack.md), SQLite CLI
3.38+ with JSON and jq, run from the project root. Set the optional origin
to the trusted HTTPS origin of sOCRates. Omit it to hide the review link.

```sh
VITE_SOCRATES_ORIGIN=https://reviews.example.org mise exec node@24.22.2 pnpm@10.33.0 -- dashboard/check
```

This tests and builds the standalone Blood exporter and the Vue app. Copy
`dashboard/dist/` contents into a dedicated read-only web root. Install
`dashboard/publish`, `dashboard/.snapshot` and `dashboard/export/queue.sql`
with their relative paths intact outside that root. The publisher needs
Bash, SQLite CLI, and read access to the config and database. The newest
changes are in `queue.sqlite-wal`, so it also needs to read the `-wal` and `-shm` files
next to the database. It needs no
signing credential or command socket. Run a single publisher on the coordinator
host every 5 seconds with absolute paths, for example from a systemd timer.

```sh
/opt/mergeval-dashboard/publish /etc/mergeval.json /var/lib/mergeval/queue.sqlite /srv/mergeval/data
```

Use a dedicated snapshot directory owned by the publisher, with a setgid
reader group for Caddy and mode 2750. The output is mode 0640. Publish only
for viewers authorized to see **all** configured lanes. Repository IDs come
from the current coordinator config. Do not reuse lane names across repository
identities or publish old data to a new audience. Remove old snapshots before
changing access, lane ownership or config. Caddy must have no access to the
database, secrets, socket, publisher or service account.

Run Caddy 2 with the supplied [Caddyfile](../../apps/mergeval/dashboard/Caddyfile). It binds
127.0.0.1:8788 on the private host. Use a host with trusted local accounts
and an authenticated TLS reverse proxy for remote viewers. Preserve the upstream
Host as 127.0.0.1:8788. Defaults are /srv/mergeval/web and /srv/mergeval/data,
overridable with MERGEVAL_WEB and MERGEVAL_DATA. Restrict both the app and
JSON to the same audience. Only navigation falls back to the app. A missing
snapshot returns 404. The routes are `/merges/{repo_id}/{pr}/{full_head_sha}`
and `/reviews/{repo_id}/{pr}/{full_head_sha}` on their respective origins.

## Freshness and failures

The browser reads one atomic snapshot every five seconds with active work
and every thirty seconds when idle or hidden. An invalid refresh keeps the
last view with a warning. A snapshot expires after 120 seconds. Lane health
separately flags worker heartbeats at ten minutes, API backoff, held writes,
unconfirmed merges, old pending work and a failure on the latest completed integration in the snapshot, ignoring cancellations. Keep running
the [host monitor](../../apps/mergeval/OPERATIONS.md) for all historical jobs and uncertain
dispatches. If publication stops, check the timer and source files. Disable
the timer and Caddy to remove the console without touching the service.

## Sources

- [Checks](../../apps/mergeval/dashboard/check)
- [Read-only query](../../apps/mergeval/dashboard/export/queue.sql), [Blood projection](../../apps/mergeval/dashboard/export/main.blood) and [atomic publication](../../apps/mergeval/dashboard/publish)
- [Snapshot client](../../apps/mergeval/dashboard/src/model.ts), [job selection](../../apps/mergeval/dashboard/src/Console.vue) and [routes](../../apps/mergeval/dashboard/src/routes.ts)
- [Publisher regression](../../apps/mergeval/dashboard/tests/export) and [browser component tests](../../apps/mergeval/dashboard/tests/console.test.ts)
