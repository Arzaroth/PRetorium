# DEC-20270102-64f402 Take the baseline templates from a directory

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose how the program finds its templates.

**When** 2027-01-02

**What** Add `gitruvius baseline sync` and `gitruvius audit`. Keep the templates in `assets/baseline/` and name that directory with `--from`. Report the differences by default, and write only with `--apply`.

**Why** Blood 0.0.28 cannot embed files in a program. An explicit directory also shows which version of the templates a repository is compared with. The templates are copies of the frozen ones, so the first sync changes nothing in a managed repository. The template of `.repo/decisions.py` is a link to the root copy, because the baseline's own check rejects the guidance that script contains.

**Where** `apps/gitruvius/src/baseline.blood`, `apps/gitruvius/src/fleet.blood` and `apps/gitruvius/src/main.blood`. `apps/gitruvius/package.blood` and `apps/gitruvius/package.lock` name the TOML package. The templates are `assets/**`.

**Tests** `apps/gitruvius/tests/test_baseline.py` installs the templates in an empty repository, groups and separates the checks, and refuses local edits and unsafe paths before the first write. It audits local checkouts and a fake GitHub CLI.

**Evidence** On the public repositories the audit prints the same lines and exit codes as the frozen helper, locally and through GitHub. Of 143 sync answers 111 are identical. The others differ in how a refusal is worded, or also report an execute bit that only the owner has.

**Revisit** When Blood can embed files. DEC-20270102-6b2d8e hands out the templates next to the programs.

**Alternatives** Generate Blood source from the templates, which adds a build step and a second copy to review. Download the templates, which needs the network and a trusted revision for every check.

**Consequences** A caller needs a checkout or an unpacked package next to the program. The audit no longer looks at the installed skill, because Gitruvius replaces it.
