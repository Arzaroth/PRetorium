# Working on PRetorium

Read the [handbook](brain/BRAIN.md) and [next changes](TODO.md). The migration is in progress. Imported programs live under `apps/` and each has a `check` script that the root test runs. Keep live inventories, credentials and operator records outside Git. Source imports, service enrolment, deployment and releases each require their own scope.

## Development

Use Git, Bash, Python 3.11 or newer, mise, Clang, kcov and Bubblewrap on Linux. Install the pinned tools with `mise install`. Run `mise run check` and `.repo/test` while editing, then `mise run audit` for the repository. After changing the [review fixtures](contracts/review/README.md) or the [operator contract](contracts/operations/README.md) run `mise run replay`. After changing the [import manifest](tests/migration/imports.json) run `mise run rehearse-import`. Build one program from a commit with `mise run package PROGRAM TARGET_DIRECTORY`. Fetch the target and run `BASE_REF=origin/master mise run gate` on the clean committed branch before pushing. Resolve scanner dependencies reported by the gate. The managed scripts come from the [shared baseline](https://github.com/Arzaroth/skills/tree/e81d8744efffed95d2347619ccab25a4abc94963/skills/new-repo). Change them upstream and sync with grouped PR checks enabled.

Record new decisions with `mise run decision new <slug> --adr` and update affected handbook pages with the implementation. Use `mise run why -- <term>` to find existing decisions. From the first production import require at least 98% whole-project line coverage, excluding tests and tooling, and a real comparison workload.

## Delivery

Use layered commits prefixed with the branch name in brackets. Open a topic PR against GitHub Arzaroth/PRetorium master. Follow babysit-pr and the [review limits](.repo/reviewers.json). Coordinate shared review slots. Verify hosted OCR enrolment before relying on it. Use only the hosted path when enrolled. Otherwise use the approved local review path. Two attempts per PR include failures. A second attempt covers the delta. Never retrigger reviewers. Verify and correct material findings even after the cap. Require the current head, checks, reviews and applicable approvals before merging via a merge commit. Verify the resulting tree and the read-only mirror. Never push to master or publish a release as part of routine delivery.
