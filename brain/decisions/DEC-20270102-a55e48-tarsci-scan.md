# DEC-20270102-a55e48 Tarsci scan

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the answer and the exit statuses.

**When** 2027-01-02

**What** Add `tarsci scan`. It runs the same five scanners as the root script, compares workflows and dependencies with the base by the same rules, and answers in JSON. Exit status 1 means new findings. Status 2 means the scan is incomplete, even if it has findings.

**Why** Gitruvius hands `security scan` to TarsCI, and an agent needs to tell a new defect from a broken scanner. The root script uses status 1 for both and prints text. An old finding must not block a PR, and a moved line must not look new.

**Where** `apps/tarsci/src/scan.blood`, `apps/tarsci/src/workflow.blood`, `apps/tarsci/src/leaks.blood` and `apps/tarsci/src/main.blood`.

**Tests** `apps/tarsci/tests/test_scan.py` runs the built program with fake scanners. `apps/tarsci/tests/workflows.json` holds 109 workflow edits with the lines the frozen script matched.

**Evidence** The line matcher gave the same answer as the frozen script on the 109 edits and on 2,250 random pairs. With the real scanners both gave the same exit status and the same number of existing and new findings in 34 runs on 19 local repositories.

**Revisit** When a scanner changes its report, or when the root script is retired.

**Alternatives** Calling the Python script from TarsCI keeps Python as a requirement in every consumer. Comparing line numbers alone reports every moved line as new.

**Consequences** Until the cutover the rules exist twice. The root script stays the required check. actionlint can quote a secret in its message, so TarsCI withholds its messages when the branch adds a secret.
