# DEC-20270102-cbd0b1 TarsCI mark

**Kind** Rule

**Status** superseded

**Who** The owner chose the name TarsCI and the one-to-two sphere motif. The agent chose the palette and geometry.

**When** 2027-01-02

**What** Use the original vector drawing of one sphere becoming two for TarsCI. Keep the square PNG export alongside the source.

**Why** The drawing alludes to Banach-Tarski. Repeating the same segmented sphere makes the transformation visible at small sizes.

**Where** `art/TarsCI.svg`, `art/TarsCI.png` and `README.md`.

**Tests** Render `art/TarsCI.svg` with rsvg-convert at its intrinsic size and compare the pixels with `art/TarsCI.png`. Inspect the mark at 24 pixels and check the links with `.repo/test`.

**Evidence** All three spheres share one vector definition. The 1254-pixel export matches the size of the Gitruvius mark.

**Revisit** If small displays obscure the split or the visual identity changes.
