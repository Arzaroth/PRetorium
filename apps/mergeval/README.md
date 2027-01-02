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

- [Private dashboard](../../brain/mergeval/dashboard.md) traces integration jobs and links to exact sOCRates revisions.
- [Agent guide](OPERATIONS.md) covers inspection, consent, cancellation and recovery.
- [Safety model](../../brain/mergeval/architecture.md) covers the trust boundary and GitHub races.
- [Roadmap](../../ROADMAP.md) tracks rollout and limitations.
- [MIT license](LICENSE)

## Implementation

Mergeval is one [Blood](src/) program. It owns the operator socket, the SQLite
queue, the GitHub API and the command line. Each command and each active tick of
a lane is decided by a separate [engine](engine/) process of the same program. The
engine starts without an environment and gets its evidence as JSON over private
pipes. The signing key and tokens stay on the service's side of that protocol.
Both sides are trusted. Blood is pre-alpha, so curl handles TLS and OpenSSL signs.

The [live pilot](OPERATIONS.md#upgrading-the-service) for `Arzaroth/Mergeval@master`
still runs the previous version with a Python host. Each additional target needs its
own verified dry run.

## Local verification

On x86-64-v3 Linux with Python 3.11+, OpenSSL, curl, Bash, Bubblewrap, kcov, Clang 16+,
Git and mise, run the following from the root of a trusted checkout.

```sh
mise install
apps/mergeval/check
mise run package mergeval /tmp/packages
```

The package targets a generic x86-64 CPU so it can run on the v2 pilot host. The
compiler itself needs v3. Build for the target's system libraries on a trusted machine.
The host needs OpenSSL, curl and getent. It needs neither Python nor the compiler.

Tests use synthetic API responses, temporary keys, a real Unix socket and SQLite.
The candidate workflow runs lint and tests on a disposable GitHub-hosted runner.
The [workflow](https://github.com/Arzaroth/Mergeval/blob/23a23b592b3a3df0de883b65e732c4ca75a153fe/.github/workflows/mergeval.yml) is specific to this project.
Adapt and audit the validation command before using it in any other repository.
