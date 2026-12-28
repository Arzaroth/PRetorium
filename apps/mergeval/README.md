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

## Implementation

[Blood](engine/) handles policy validation, consent, GitHub review and CI evidence,
queue transitions and merge recovery. A [Python host](mergeval/) owns the Unix
socket, SQLite transactions, HTTPS, signing and the CLI. The host passes JSON
over private pipes to a native child for each command or active queue tick.
The signing key and tokens stay on the host side of that protocol. Both programs
are trusted. Blood is pre-alpha and this project uses the system TLS and OpenSSL
implementations.

The deployed Python pilot predates the Blood rewrite. A new [dry-run pilot](OPERATIONS.md#switching-to-blood)
is required before enabling live writes with the new engine.

## Local verification

On x86-64-v3 Linux with Python 3.11+, OpenSSL, Bash, Clang 16+, Git and mise, run the following
from a trusted checkout.

```sh
mise install
mise run check
.repo/test
mise run bundle /tmp/mergeval.pyz
python3 -I /tmp/mergeval.pyz --help
```

The build targets a generic x86-64 CPU so the native engine can run on the
v2 pilot host. The compiler itself needs v3. Install `qemu-x86_64` on the
build machine to test the packaged executable against the qemu64 CPU model.
Build for the target Linux ABI on a trusted machine. The service needs Python, OpenSSL and an executable private
temporary directory. It does not need the compiler.

Tests use synthetic API responses, temporary keys, a real Unix socket and SQLite.
The candidate workflow runs lint and tests on a disposable GitHub-hosted runner.
The [workflow](.github/workflows/mergeval.yml) is specific to this project.
Adapt and audit the validation command before using it in any other repository.
