# Gitruvius

<img src="../../art/Gitruvius.png" width="96" alt="Gitruvius">

Gitruvius checks the rules of a repository. It runs in the root of a checkout and
covers the first commands of the [operator contract](../../contracts/operations/README.md).
Repositories keep using their own copies of the scripts until the cutover.

| Command | What it does |
| --- | --- |
| `gitruvius decisions new SLUG [--adr]` | Creates a decision record to fill in and prints its path. |
| `gitruvius decisions index` | Lists the records by date. |
| `gitruvius decisions why TEXT` | Prints the records for a path, a term or an ID. |
| `gitruvius decisions audit` | Lists the files without a decision and the outdated guidance. |
| `gitruvius decisions check [--base REF]` | Fails on the same gaps. With a base, every changed file also needs an updated record or a commit trailer. |
| `gitruvius review limits [--base REF]` | Checks the reviewers file, then the size of the branch. |
| `gitruvius baseline check` | Fails if a managed file differs from the baseline manifest. |
| `gitruvius brain check [--base REF] [--audit]` | Fails on a broken link, an unreachable page or a feature page without sources. With a base, a change also needs its mapped pages updated or a commit trailer. `--audit` lists the pages to read again. |
| `gitruvius docs scope [--since REF \| --full]` | Lists the files of the last merged branch, the last commit or the given range. |
| `gitruvius docs impacted [--since REF \| --full]` | Lists the documents that name a changed file. |
| `gitruvius docs markers` | Lists the documents that state when they were last updated. |
| `gitruvius docs links [--docs FILE]` | Lists the links and source paths that no longer exist. |

Only `decisions new` writes to the checkout. No command contacts a forge. The exit status is 0
for success, 1 for a refusal or an empty result and 2 for a command Gitruvius does not know.

Output and exit codes match the frozen helpers. Only the wording differs when a date, a
JSON file or a Git call is invalid, or when a file cannot be read.
Two cases are stricter: a date must be written as `YYYY-MM-DD`, and OCR must report its file
count as a number. Windows is not supported yet.

Gitruvius reads Markdown with a CommonMark parser, where the helpers approximate it.
The handbook check therefore ignores links inside comments and HTML blocks, and the
outer link of two nested ones. `docs links` also ignores links inside code blocks. It
looks up a link that starts with `/` from the root of the repository. `docs` commands run in the
current directory and have no `--dir` option. They read only documents inside the
checkout and count every file of a repository with a single commit as changed.

## Check

```console
mise x -- apps/gitruvius/check
```

[The tests](tests/test_gitruvius.py) run the frozen helper and the built program on the
same repositories and compare their answers. [The handbook cases](tests/test_handbook.py) add 256
recorded Markdown documents. The `docs` helper is not part of this repository, so
[its cases](tests/test_docs.py) state the expected answers. The check downloads two pinned
Blood packages the first time and requires 98% line coverage.
