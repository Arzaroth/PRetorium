# Next changes

Start with [M0](ROADMAP.md#m0---agree-on-evidence). These can be reviewed independently. Keep the [source ledger](brain/migration.md#source-ledger) current as upstream changes land.

1. **Capture review fixtures.** Use synthetic events and public examples. Include both headings, the actual publisher identity, a renamed repository, wrong PR, stale head, skipped or failed run, duplicate delivery, body spoof, missing result and a second run with a delta. Record expected attempt counts and merge eligibility separately. Done when the old reader fails the new valid case and the suite demonstrates why.
2. **Update the readers first.** Propose the compatibility change in Mergeval through its existing merge process. Run the same fixtures through the skills reader. Require publisher, repository, PR, head and outcome checks even with a recognized heading. Done when both readers agree and no negative example grants permission.
3. **Clear import rights.** Confirm the licence or explicit grant for sOCRates, including artwork. List third-party notices, preserve Mergeval's MIT notice and record source SHAs and tag mappings. Hold any uncleared files upstream.
4. **Rehearse the import locally.** Try a history-preserving import in an isolated checkout with deployment and network writes disabled. Inventory path collisions, choose history treatment and component tag names, and measure each proposed PR against both review limits. Prove each intermediate checkout passes on its own.

After these land, open the workspace changes described in [M1](ROADMAP.md#m1---establish-the-blood-workspace). No service cutover is part of this list.
