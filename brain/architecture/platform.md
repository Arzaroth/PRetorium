# Component boundaries (planned)

PRetorium is one repository with four independently shipped programs. A change
that affects several gets one diff, one review history and one set of checks.
The [authority decision](../decisions/DEC-20270102-bff0c0-tarsci.md) keeps
the programs separate where they act on the world.

| Program | Responsibility | Authority |
| --- | --- | --- |
| Gitruvius | Manage baselines, audit repositories, explain requirements, request checks and handle PRs, task acceptance records and release operations | Read by default. A mutation requires an explicit command, named scope and the caller's existing permissions. No service identity or independent merge power. |
| TarsCI | Plan verification under trusted policy, execute workloads, record observations and evaluate which results can be reused | Only an approved collector can attest to execution. Workers cannot change requirements, publish reviews, merge or release. |
| sOCRates | Assess a particular change and publish evidence of scope, attempts and findings | Isolated workers assess. Only the publisher can post using the review App. |
| Mergeval | Verify eligibility, serialize integration, reconcile writes and verify the result | Separate merge App, policy, approvals, queue and recovery ledger. Only an authorized operator can enqueue a reviewed head. |

## One workspace

| Location | Contents |
| --- | --- |
| Repository root | One baseline, toolchain pins, dependency resolution, task entry points, CI, security policy, handbook, roadmap and decision history |
| `apps/socrates/`, `apps/mergeval/`, `apps/tarsci/`, `apps/gitruvius/` | Program sources, local tests and fixtures, UI where applicable, packaging inputs and deployment manifests |
| `libs/` | Shared implementations where callers agree on semantics, such as stable forge IDs, evidence decoding and pure policy checks |
| `contracts/` | Versioned schemas and shared examples with independently defined expected results |
| `assets/baseline/`, `assets/pinned/` | Templates Gitruvius distributes to managed repositories. The second folder holds what changes once they pin its builds |
| `tests/` | Cross-program integration, parity, migration and evaluation cases |

[The Blood workspace](../../workspace.blood) lists the packages that share a
library. sOCRates and Gitruvius stay outside it until they use one. Gitruvius has its
own lock file for the Markdown, YAML and pattern packages it downloads. The workspace
lock pins the SQLite package of Mergeval.

Run tasks from the root, with optional component selection for development.
A component can need its own build manifest, browser tests or data migrations.
Register those requirements in the root build. Do not copy the baseline,
workflow suite, tool pins, skill set or governance scripts into component
directories. Generate consumer templates from the same rules the root checks
use and test them in disposable repositories.

A change to a shared parser runs the producer and every consuming suite. A UI
change exercises the affected UI and its program. Changes to tool selection,
root policy or dependency mapping run all suites. Unknown impact also selects
all suites. A fast local selection cannot narrow the trusted CI requirements.

`mise run package PROGRAM DIRECTORY` builds one program from a commit, without the
sources of the others, and prints its version and digest. [The rule](../decisions/DEC-20270102-74a57e-program-packages.md)
gives each program its own tags. The dashboards are not packaged yet. No program needs Python to run. TarsCI starts
it only for a project whose own workload script is written in Python.

`mise run kit DIRECTORY` builds the Gitruvius and TarsCI of a commit and adds the templates that pin them, and the
previous templates for the way back. A managed project then installs both with mise, by URL and checksum, and needs no
network afterwards. [The kit](../decisions/DEC-20270102-6b2d8e-baseline-kit.md) is what an approved baseline consists of.
It also lists the exact files that [sOCRates has to approve](../decisions/DEC-20270102-33e08e-operator-approved-pins.md) in such a project.

Give each program a version namespace, artifact digest, release history and
rollback build. Test the supported combinations of released producers and
consumers. A shared commit never implies a coordinated deployment. Keep keys,
writable state, signing, release permissions and recovery records separate.

## How PRetorium checks itself

The candidate can demonstrate that a new checker works. It cannot grant that
checker authority over the PR that introduces it.

1. **Bootstrap.** Keep the existing reviewed root checks and normal forge
   review until separately approved builds exist. Use an independently
   controlled reference workflow, policy and fixtures to qualify the first
   builds of Gitruvius and TarsCI. Record approved revisions and artifact
   digests outside candidate control. Neither program can approve itself.
2. **Check a change.** Load the workflow, check entry points, selectors,
   fixtures and result collector from the approved reference. Run the
   pinned Gitruvius and TarsCI against the candidate. Treat checkout-relative scripts,
   build hooks and tests as candidate code. Isolate their execution and the
   proposed tools in disposable environments without production credentials
   or write access to trusted state. Compare observed work, decisions and
   intended effects on the same inputs. Only the trusted collector can
   attest to the result.
3. **Review and integrate.** Where enrolled, the deployed sOCRates reviews
   changes to sOCRates. The deployed Mergeval integrates changes to Mergeval
   after fresh consent. Proposed builds can replay events but cannot publish,
   enqueue or merge. Require independent scrutiny of any intended change to
   the rules or expected results.
4. **Promote separately.** After integration and release verification, an
   authorized operator can advance the pin for subsequent changes. Preserve
   the previous build and a tested recovery path. If the trusted path fails,
   hold the operation and restore it. Never fall back to the candidate.

For example, a PR removes a required test and edits the selector to report
success on an empty set. The previous trusted policy still expects that test.
The missing result blocks the change even if the new selector reports green.
Also rehearse a change that keeps the check name but replaces its script with
an immediate successful exit. Require the reference harness to observe the
expected fixture outcomes, including rejection of a known bad input. A
check name, an exit code or a candidate-supplied count alone cannot pass.

Both cases are rehearsed. `mise run qualify REFERENCE CANDIDATE` judges the TarsCI and Gitruvius of a commit with the
[tests and examples](../../tests/qualification/reference.py) of an approved one, and lets the TarsCI of the reference decide.
It exits with 0 if the candidate qualifies, 1 if it does not and 2 if there is no answer. An intended change of a rule also fails, because the
reference still expects the old one. A person then has to compare the two. The [rule](../decisions/DEC-20270102-da49e9-qualify-checkers.md) has the details.

The rest is a target design. [TarsCI](../../apps/tarsci/README.md) can already judge a plan, a result
or a proposed checker, scan a branch and measure a workload. [Gitruvius](../../apps/gitruvius/README.md) runs the build that
a repository pins. No required check uses either yet, or calls `qualify`.
Enrolling a service, promoting a build and changing merge policy each require
separate authorization.

## Sources

- [Workspace trust decision](../decisions/DEC-20261231-2e9da2-trusted-workspace.md) and [verification contract](verification.md)
- [Existing root checks](../../mise-tasks/check), [delivery gate](../../mise-tasks/gate) and [documentation tests](../../.repo/test)
- [Migration and parity tests](../migration.md) and [private operator inputs](../inventory.md)
