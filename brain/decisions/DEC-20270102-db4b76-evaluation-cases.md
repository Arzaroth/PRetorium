# DEC-20270102-db4b76 Pair every defect example with a correct twin

**Kind** ADR

**Status** active

**Who** The owner asked for examples of friction, missed defects and false alarms. The maintainers chose the cases.

**When** 2027-01-02

**What** Pair each confirmed defect with a correct twin and run one reproducer on both. Record friction as traces with the wasted steps marked. Keep these public cases for regression only.

**Why** A label without a reproducer repeats the opinion of whoever wrote it. A defect without a correct twin rewards a judge that blocks everything.

**Where** `contracts/evaluation/defects.json` and `contracts/evaluation/friction.json`.

**Tests** `tests/contracts/test_evaluation.py` runs every reproducer against both variants.

**Evidence** The `origin` of each case. `brain/architecture/evaluations.md` defines how experiments use them.

**Revisit** When an escaped defect adds a family, or the first held-out set exists.

**Alternatives** Collect prose descriptions. Publish the whole evaluation set.

**Consequences** Every new case needs a correct twin and a reproducer that runs offline.
