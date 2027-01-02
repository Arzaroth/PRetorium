# DEC-20270102-065a92 Lost review status

**Kind** Rule

**Status** active

**Who** The maintainers found the gap while importing sOCRates. The owner asked to continue through the plan.

**When** 2027-01-02

**What** Before the publisher posts its comment, it saves the finished ledger, the status text and the link next to the cached result. It deletes them only after GitHub accepts the status. A later scan restores a missing comment, saves the ledger and posts the status again. It starts no review and never counts the same one twice. A refused status also stays queued.

**Why** If the publisher stopped between its comment and its status, every later scan saw the comment and skipped the PR. The required status stayed missing until someone pushed a commit, which could cost the last attempt.

**Where** `apps/socrates/src/controller.blood`, `apps/socrates/src/publish.blood` and `apps/socrates/src/github.blood`.

**Tests** `apps/socrates/testkit/integration.blood` rejects the status once with `apps/socrates/testkit/fixture.blood`, then expects the next scan to post it without a review. It repeats this with a lost ledger, a new commit, a deleted comment and a refusal.

**Evidence** The previous build fails this test because it deletes the cached result before GitHub accepts the status.

**Revisit** If publication gets another required step after the comment.
