<img src="icon.png" alt="Winged Grail" width="160">

# Mergeval

Mergeval is a self-hosted GitHub App that queues explicitly reviewed pull requests.
Each repository and target branch has its own FIFO. One integration runs at a time
in each lane. A failed candidate leaves a reason and the next PR can proceed.

**Dry run is the default.** It runs real CI and records the result without requesting a
merge token. There are no enrolled repositories in this distribution. Initial deployment
is limited to Arzaroth. The operator must install and verify a trusted workflow for
each target before considering live use.

- [Agent guide](OPERATIONS.md) covers inspection, consent, cancellation and recovery.
- [Safety model](brain/architecture.md) covers the trust boundary and GitHub races.
- [Roadmap](ROADMAP.md) tracks rollout and limitations.
- [MIT license](LICENSE)

## Local verification

On Linux with Python 3.11+, OpenSSL, Bash, Git and mise installed, run the following
from a trusted checkout.

```sh
mise install
mise run check
.repo/test
mise run bundle /tmp/mergeval.pyz
python3 -I /tmp/mergeval.pyz --help
```

Tests use synthetic API responses, temporary keys, a real Unix socket and SQLite.
The candidate workflow runs lint and tests on a disposable GitHub-hosted runner.
The [workflow](.github/workflows/mergeval.yml) is specific to this project.
Adapt and audit the validation command before using it in any other repository.
