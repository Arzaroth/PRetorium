# DEC-20270102-9fd21c Read PRs through the forge tools

**Kind** ADR

**Status** active

**Who** The owner approved the M2 order. The maintainers chose the address rules and how accounts work.

**When** 2027-01-02

**What** Add the `forge` and `pr` commands that read. Reach GitHub through `gh` and GitLab through `glab`, always with an explicit host and repository. Read every page of a listing. Act as another account only when `--as` names it.

**Why** A wrong answer about a PR leads to a wrong merge. The frozen helper reads the first 100 review threads and checks and ignores the rest. It hides a failed approval request as an empty list. It switches to another account on its own when a token is refused, and it stores the detected forge in the Git configuration of whatever checkout it runs in.

**Where** `apps/gitruvius/src/forge.blood`, `apps/gitruvius/src/pull.blood`, `apps/gitruvius/src/reviewer.blood`, `apps/gitruvius/src/common.blood` and `apps/gitruvius/src/main.blood`.

**Tests** `apps/gitruvius/tests/test_forge.py` runs every command against fake copies of both tools, with several pages, unreadable answers and refused requests.

**Evidence** On 22 public GitHub PRs 151 of 154 answers were identical to the helper. In the other three the helper calls a bot account human. On four public GitLab merge requests all 28 answers were identical.

**Revisit** When the commands that write to a PR are added.

**Alternatives** Call the REST APIs directly, which needs TLS that Blood calls unaudited and its own credentials. Keep the account rotation, which hides who acts and works around a reviewer's limits.

**Consequences** A self-hosted forge needs a login in `gh` or `glab`, or `--forge`. Options replace the environment variables of the helper. A credentials file that other users can open is refused.
