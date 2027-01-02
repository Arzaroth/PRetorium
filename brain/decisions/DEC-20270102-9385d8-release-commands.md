# DEC-20270102-9385d8 Check releases the way GitHub starts them

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose how to read workflows and which runs count.

**When** 2027-01-02

**What** Add the version and release commands to Gitruvius. Parse workflows with the `yaml` package that ships with Blood and apply GitHub's own rules for tag patterns. Reach GitHub only through `gh`, and only to read. Judge a release by the latest run of each workflow the tag started.

**Why** The frozen helper reads workflows by indentation and treats tag patterns as shell patterns. It reports that a valid tag starts nothing. It also looks at a single run, so a failed release can hide behind another workflow that passed.

**Where** `apps/gitruvius/src/version.blood`, `apps/gitruvius/src/release.blood`, `apps/gitruvius/src/pattern.blood` and `apps/gitruvius/src/main.blood`. `apps/gitruvius/package.blood` and `apps/gitruvius/package.lock` name the YAML package.

**Tests** `apps/gitruvius/tests/test_releases.py` covers version files, tag patterns and a fake GitHub CLI that replays a release step by step. `apps/gitruvius/tests/run` can also run only the chosen cases.

**Evidence** On 30 local repositories 109 of 120 answers were identical to the helpers. Eight of the others also list a workflow that every push starts. Two no longer take `stage` for `tag`. In the last one the helper rejects a tag whose release exists. Both programs find that release on GitHub.

**Revisit** When Gitruvius gets a forge library for the PR commands.

**Alternatives** Keep shell patterns and document the limit, which leaves the wrong answer in place. Call the GitHub API directly, which needs its own credentials.

**Consequences** `release watch` is the first command that contacts a forge. It uses the login of `gh` and cannot create, change or publish anything.
