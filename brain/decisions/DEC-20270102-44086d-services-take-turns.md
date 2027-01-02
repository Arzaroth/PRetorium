# DEC-20270102-44086d Let an old and a new service take turns

**Kind** Rule

**Status** active

**Who** The owner asked to rehearse the state transfer and the way back. The maintainers chose the method.

**When** 2027-01-02

**What** Before a service changes, run the build in use and its successor in turns on one saved state. For sOCRates, `FORMER=PROGRAM apps/socrates/tests/run ...` plays six short histories with a lost answer, a failed publication or a used-up budget in all 16 orders. No order may ask for another model review, comment or review thread than the new build alone. For Mergeval, `FORMER` does the same for its system tests.

**Why** A cutover and a rollback are both a change of program on the same state. A second model review costs one of two attempts, and a second merge request could act on a moved branch.

**Where** `apps/socrates/testkit/integration.blood`, `apps/socrates/tests/run`, `apps/socrates/check` and `apps/mergeval/tests/system/bench.py`.

**Tests** `apps/socrates/check` runs the turns with two builds of the same source, which also covers a restart after every step.

**Evidence** On 2027-01-02 the frozen sOCRates `83f67f0` and this one behaved alike in all 96 combinations. Only the status lost in DEC-20270102-065a92 differs: the frozen build does not post it again. The Python Mergeval and this one continued each other's queue before the Python code left.

**Revisit** When the saved state of a service changes its format.
