# Verification fixtures

These cases define TarsCI's answers. They were written before its code.
The [verification contract](../../brain/architecture/verification.md) gives the
reasons. All names and digests are synthetic. [TarsCI](../../apps/tarsci/README.md) returns
the expected answer in every case.

| File | Question |
| --- | --- |
| [selection.json](selection.json) | Does this change require the workload? Each case is a small Git history judged against a trusted policy. |
| [results.json](results.json) | Does this record satisfy the requirement? Each case changes the valid `result`, the `requirement` or what the caller `observed`. |
| [qualification.json](qualification.json) | Does a proposed checker behave like the reference? |

## Selection

A plan is `run`, `skip` or `refuse`, always with a reason. Only trusted policy
can mark a path as unaffected. A file that no rule covers selects the workload.
The candidate cannot shrink, remove or replace the definition that judges it.

`frozen` records what the [current selector](../../.repo/evidence.py) does.
The tests run it on every case. It misses an undeclared dependency, and a
candidate can silence it by deleting the workload or replacing the script.
Required review still covers those changes today. TarsCI has to
return the expected plan.

## Results

`accepted` needs a known record version, the right repository and check, the
current definition and policy, every input digest, an approved collector,
complete work and an intact artifact. `as` separates a fresh run from a reused
one. The caller fills in `observed` after it authenticates who attested to
the run, when it ran and what the stored artifact contains. The record cannot state any of
these facts about itself. The requirement decides which collectors are approved.

`expected_work` comes from trusted policy. Counts from the run cannot lower it.
Acceptance covers one check. It never carries consent, review evidence or a
merge decision to another head.

## Qualification

A checker has to pass a valid change and fail both a known defect and an empty
run. The reference collector observes the outcomes. A checker that
grades itself is not qualified, whatever it reports.

The [scanner](../../.repo/security.py) and [comparison](../../.repo/evidence.py)
behaviour moves with its upstream regression tests in M2.
