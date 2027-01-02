# sOCRates processes and trust boundaries

The optional private runner requests scans over a Unix socket. The publisher runs immediately on startup, sleeps 60 seconds between scheduled scans and takes the same file lock for manual scans. Only the publisher can read the App key. It uses OpenSSL to sign the JWT and curl to call GitHub. Authentication headers and request bodies live in a private temporary directory. Installation tokens expire from the local cache after 50 minutes.

The worker accepts a bounded POST over the control network. Each request gets an empty repository and a new home on tmpfs. The worker fetches Git objects over HTTPS, selects a safe range, then asks OCR to preview the scope. It runs no PR code. A loopback proxy forwards the OCR alias to Remuda. Compare both deployed binaries with the reviewed build before switching traffic.

Host commands create a scoped project configuration or change the fallback under the Remuda lock. A generic CPU target lets the binary run on the compatible host. The compiler stays on the build machine.

The [integration driver](../../apps/socrates/testkit/integration.blood) launches the compiled service under kcov. Bubblewrap mounts one [Blood fixture executable](../../apps/socrates/testkit/fixture.blood) at the Git, OCR and curl paths. The Git fixture redirects fetches to a local repository. The other fixtures serve deterministic responses without reaching providers.

The [PR workflow](../../.github/workflows/evidence.yml) runs the [project test action](../../.github/actions/pr-test/action.yml), baseline checks and comparison as independent jobs. They share cancellation and one Actions result. The disposable CI runner has no access to the production dispatch socket. The [push workflow](../../.github/workflows/test.yml) reuses the test action. Both runs validate the base Compose file and the dashboard overlay. The [audit workflow](../../.github/workflows/baseline.yml) handles scheduled and manual runs.

An [optional Compose overlay](../../apps/socrates/compose.dashboard.yaml) adds a dedicated loopback listener. Only the publisher writes to the dashboard directory. Caddy reads static assets and two JSON files and has no access to the App key, dispatch socket, ledger or worker network. A write failure logs an error without changing the review outcome. See [the data contract](dashboard.md).

[Deployment settings](../../apps/socrates/deployment.env.example) supply the repository scope to both processes. Only the publisher receives the installation identity. The host resolves provider account names locally. The public repository uses hosted CI. An operator may run the [manual workflow](https://github.com/Arzaroth/sOCRates/blob/83f67f09a50b48e7fba60297e3d52a5bbc2fa560/deploy/dispatch.yml) in a separate private control repository.

The [shared test action](../../.github/actions/pr-test/action.yml) probes Bubblewrap as the runner user. If Ubuntu restricts user namespaces and the probe fails, the job grants namespace creation to `/usr/bin/bwrap` through an AppArmor profile on the disposable runner. The probe must then pass. The tests still use a separate network namespace and run as the runner user.

Only the publisher reads `SOCRATES_BASELINES`. Both processes read `SOCRATES_PINS`, and the worker uses it only for the paths to report. The publisher validates the repository names and profiles before requesting an installation token.

The integration tests and the [replay](../../apps/socrates/README.md#compare-two-versions) share one [sandbox](../../apps/socrates/tests/sandbox) without network access.

## Sources

[Compose](../../apps/socrates/compose.yaml), [launcher](../../apps/socrates/deploy/service), [worker](../../apps/socrates/src/worker.blood), [GitHub](../../apps/socrates/src/github.blood), [routing](../../apps/socrates/src/routing.blood), [test sandbox](../../apps/socrates/tests/run).
