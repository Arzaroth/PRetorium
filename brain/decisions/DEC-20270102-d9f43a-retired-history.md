# DEC-20270102-d9f43a Export and restore a repository before it retires

**Kind** Rule

**Status** active

**Who** The owner wants to delete the old sOCRates and Mergeval repositories after the cutover. The maintainers chose what an export has to hold.

**When** 2027-01-02

**What** `tests/cutover/history.py` saves the Git history with every PR head, the issues, PRs, comments, reviews, labels, releases, statuses and check runs. It restores the history from the saved file alone and compares the number of records with what GitHub counts.

**Why** A deleted repository takes its reviews and check results with it, and Git holds neither. An export that nobody restored proves little.

**Where** `tests/cutover/history.py`.

**Tests** `tests/cutover/test_history.py` exports a repository from a fake GitHub and reports a missing comment.

**Evidence** On 2027-01-02 both repositories were exported and restored with 24 and 29 references and no missing record. The [review replay](../../contracts/review/README.md) passed with the restored copies as its only source.

**Revisit** Right before the deletion, which needs a new export and its own authorization. Counting stops at 100 issues or PRs.
