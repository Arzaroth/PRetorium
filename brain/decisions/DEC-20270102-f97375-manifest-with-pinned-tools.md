# DEC-20270102-f97375 Replace copied scripts with pinned tools

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose how a repository moves between the two versions.

**When** 2027-01-02

**What** Add version 3 of the baseline manifest. It pins Gitruvius and TarsCI by version and SHA-256 digest, and `retired` lists the scripts they replace. `gitruvius baseline sync` upgrades a repository if the templates come with a `tools.json`, and `--rollback` goes back.

**Why** Each copied script has to be updated in every repository, and a project can change its copy unnoticed. A pin is one line to review. An upgrade deletes only files that still match the last copy, and only if no other file of the project uses them, so it cannot lose local work. A stored copy of a retired script is no guidance, so the audit of decisions skips it. The manifest is written last. Until then the repository is still on version 2, so the same command finishes an interrupted upgrade.

**Where** `apps/gitruvius/src/baseline.blood`, `apps/gitruvius/src/fleet.blood`, `apps/gitruvius/src/tools.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_manifest.py` takes the expected results from `contracts/operations/baseline.json`. It upgrades clean, edited and imported copies, resumes an upgrade after each deletion and compares the tree after a rollback with the one before the upgrade. It also audits a stored copy of a script.

**Evidence** The seven scripts of the current templates are removed and restored byte for byte, with their modes. Copies of all 14 managed repositories moved to version 3 and back. No repository itself uses it yet.

**Revisit** At the cutover, when the first repository uses version 3.

**Alternatives** Delete the scripts without a record, which leaves a rollback nothing to check against. Keep them next to the pinned tools, which leaves two implementations that can disagree.

**Consequences** A machine without the pinned tools fails the check. The search for uses of a script reads text, Python imports and shell lists, so a name that is built while the program runs goes unnoticed.
