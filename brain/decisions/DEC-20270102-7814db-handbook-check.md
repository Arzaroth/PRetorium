# DEC-20270102-7814db Read Markdown with a real parser

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the parser.

**When** 2027-01-02

**What** Build the handbook and documentation checks on the `md` and `regex` packages that ship with Blood. Follow CommonMark where the frozen helpers only approximate it. Keep Gitruvius outside the Blood workspace, with its own lock file.

**Why** The helper finds links with a hand-written scanner that has needed many corrections. A maintained parser settles those cases by the specification. A lock file at the root would make every other program download packages it does not use.

**Where** `apps/gitruvius/src/markdown.blood`, `apps/gitruvius/src/handbook.blood`, `apps/gitruvius/src/impact.blood`, `apps/gitruvius/src/docs.blood`, `apps/gitruvius/package.lock` and `workspace.blood`.

**Tests** `apps/gitruvius/tests/test_handbook.py` compares both programs on the 256 documents in `apps/gitruvius/tests/markdown.json` and on whole repositories. `apps/gitruvius/tests/test_docs.py` states the expected answers of the documentation commands.

**Evidence** 253 of the 256 documents give identical answers. The other three follow CommonMark and are listed in the test. On 20 local repositories 56 of 60 handbook answers were identical and four differ in the wording of an error. On 30 repositories 147 of 150 documentation answers were identical. One no longer reports links inside code blocks or to ignored files. Two refuse a shallow clone, where the helper saw no change.

**Revisit** When Gitruvius uses a library from `libs/`, or when an update of Blood changes the parser.

**Alternatives** Port the scanner line by line, which keeps its mistakes. Call the Python helper, which Gitruvius has to replace.

**Consequences** The coverage tracer sometimes kills a Git process or never returns, so `apps/gitruvius/tests/run` repeats those runs. A clean machine needs the network once to download the packages. A page can pass here while the frozen check still reports a link inside a comment.
