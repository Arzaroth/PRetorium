# DEC-20270102-6b2d8e Hand out the baseline as one kit

**Kind** ADR

**Status** active

**Who** The owner approved the M4 order. The maintainers chose the layout and the installer.

**When** 2027-01-02

**What** `mise run kit` builds Gitruvius and TarsCI from one commit and puts them in a folder with their digests, the templates that pin them the previous templates and the [files that sOCRates has to approve](DEC-20270102-33e08e-operator-approved-pins.md). A managed project installs both programs with mise, from a URL and a checksum in `.config/mise/conf.d/baseline.toml`.

**Why** An upgrade needs templates, programs and digests that belong together, and a rollback needs the old templates. mise already installs the other pinned tools of every project, checks the digest and works offline afterwards. A file of its own leaves each project's `.mise.toml` alone.

**Where** `mise-tasks/kit` and `assets/pinned/**`. The files that did not change come from `assets/baseline/**`.

**Tests** `tests/packages/test_kit.py` installs a kit from a local server into an empty home, runs the checks without a network, refuses a changed download, upgrades and rolls back one program at a time, checks the approved files against an installed project, and compares the project with the one before the move.

**Evidence** Building a kit takes 7 seconds. The new templates work on copies of all 14 managed projects, as DEC-20270102-bb306a describes.

**Revisit** Before the first release, which decides the final addresses. Also when a program ships for a platform other than Linux x86-64, because other platforms skip the installation.

**Alternatives** Edit `.mise.toml` in every project, which mixes managed and own lines. Unpack the programs with a script of our own, which repeats what mise does. Keep the templates inside the program, which Blood 0.0.28 cannot do.

**Consequences** A new project has to trust its mise configuration before the checks run. The two template folders repeat the workflows and tasks until the old one is retired.
