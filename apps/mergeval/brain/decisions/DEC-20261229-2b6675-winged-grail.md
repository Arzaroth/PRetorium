# DEC-20261229-2b6675 Winged Grail

**Kind** Rule

**Status** active

**Who** The user requested the same treatment as sOCRates. The agent chose the two knights and a read-only summary.

**When** 2026-12-29

**What** Use the Winged Grail for the GitHub App avatar and PR test summary. Show the head, target and test merge together. Keep the bot login and pinned integration workflows stable.

**Why** Reviewers can identify the bot and inspect both revisions without giving the App permission to comment. Only the queue can validate an authorized integration.

**Where** `icon.png`, `.github/actions/pr-test/action.yml`, `README.md`

**Tests** `.repo/scan` checks the workflow. Render the summary with distinct SHAs and verify the links and image on a pull request.

**Evidence** The two helmets in the existing icon frame a cup. The App profile assigns one knight to each branch tip.

**Revisit** When changing the artwork, App identity or review interface.
