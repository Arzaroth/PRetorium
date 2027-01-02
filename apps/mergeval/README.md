<img src="icon.png" alt="Two winged helmets framing a grail" width="96">

# Mergeval

**Keeper of the Winged Grail.** Look between the two knights to see the cup.
One guards the reviewed PR head, the other the target branch. If either tip
moves, the old test result expires.

[Mergeval](https://github.com/apps/mergeval) is a self-hosted GitHub App that
queues explicitly authorized pull requests. Each repository and target branch
has its own queue. When a PR reaches the front, `mergeval[bot]` tests it against
the latest target and rechecks reviews and CI before merging. A failed candidate
leaves a reason and the next PR can proceed.

On this repository's PRs, open the **Test** run summary to see the head, target
and test merge side by side. Passing PR checks does not enqueue a PR.
An authorized operator must [request a merge](OPERATIONS.md#request-a-merge)
for the reviewed head.

**Dry run is the default.** It runs real CI and records the result without requesting a
merge token. There are no enrolled repositories in this distribution. Initial deployment
is limited to Arzaroth. The operator must install and verify a trusted workflow for
each target before considering live use.

- [Private dashboard](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/brain/dashboard.md) traces integration jobs and links to exact sOCRates revisions.
- [Agent guide](OPERATIONS.md) covers inspection, consent, cancellation and recovery.
- [Safety model](../../brain/mergeval/architecture.md) covers the trust boundary and GitHub races.
- [Roadmap](../../ROADMAP.md) tracks rollout and limitations.
- [MIT license](LICENSE)

## Implementation

[Blood](engine/) handles policy validation, consent, GitHub review and CI evidence,
queue transitions and merge recovery. A [Python host](mergeval/) owns the Unix
socket, SQLite transactions, HTTPS, signing and the CLI. The host passes JSON
over private pipes to a native child for each command or active queue tick.
The signing key and tokens stay on the host side of that protocol. Both programs
are trusted. Blood is pre-alpha and this project uses the system TLS and OpenSSL
implementations.

The [Blood pilot](OPERATIONS.md#switching-to-blood) is live for
`Arzaroth/Mergeval@master`. Each additional target needs its own verified dry run.

## Local verification

On x86-64-v3 Linux with Python 3.11+, OpenSSL, Bash, Clang 16+, Git and mise, run the following
from the root of a trusted checkout.

```sh
mise install
apps/mergeval/check
(cd apps/mergeval && mise-tasks/bundle /tmp/mergeval.pyz)
python3 -I /tmp/mergeval.pyz --help
```

The build targets a generic x86-64 CPU so the native engine can run on the
v2 pilot host. The compiler itself needs v3. Install `qemu-x86_64` on the
build machine to test the packaged executable against the qemu64 CPU model.
Build for the target Linux ABI on a trusted machine. The service needs Python, OpenSSL and an executable private
temporary directory. It does not need the compiler.

Tests use synthetic API responses, temporary keys, a real Unix socket and SQLite.
The candidate workflow runs lint and tests on a disposable GitHub-hosted runner.
The [workflow](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/.github/workflows/mergeval.yml) is specific to this project.
Adapt and audit the validation command before using it in any other repository.
