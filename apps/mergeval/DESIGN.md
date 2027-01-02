---
name: Mergeval
description: A compact timetable for GitHub merge queues.
colors:
  bg: "#f4f6f5"
  paper: "#ffffff"
  line: "#dce4e1"
  fg: "#142d2a"
  dim: "#516963"
  jade: "#006859"
  sun: "#a44309"
  blue: "#285da8"
  danger: "#ae2634"
  junction: "#092f32"
typography:
  body: {fontFamily: "IBM Plex Sans Variable, sans-serif", fontSize: "15px", lineHeight: 1.45}
  heading: {fontSize: "1.85rem", fontWeight: 620, letterSpacing: "-.037em"}
  job: {fontSize: "1rem", fontWeight: 590}
  hash: {fontFamily: "ui-monospace, monospace", fontSize: ".85rem"}
rounded:
  status: "6px"
  control: "9px"
  map: "11px"
  workspace: "15px"
spacing:
  inline: "9px"
  toolbar: "12px"
components:
  tab: {textColor: "{colors.jade}"}
  search: {backgroundColor: "{colors.paper}", rounded: "{rounded.control}", padding: "0 12px"}
  job: {textColor: "{colors.fg}", typography: "{typography.job}"}
  testing: {textColor: "{colors.blue}", rounded: "{rounded.status}", padding: "3px 9px"}
  junction: {backgroundColor: "{colors.junction}", rounded: "{rounded.map}"}
  history: {textColor: "{colors.jade}", backgroundColor: "{colors.paper}", rounded: "{rounded.control}"}
  review: {textColor: "{colors.paper}", backgroundColor: "{colors.jade}", rounded: "{rounded.control}"}
---

# Mergeval

## Overview

**The merge timetable**

Read down the lanes to find a job, then across the rails to see which commits meet in the candidate. Keep the job, its checks and the outcome together on one screen whenever space allows.

- Group jobs by repository and target branch.
- Label each stop with its revision or state.

## Colors

Jade marks selection, links and successful outcomes. Blue marks work in progress, amber calls for attention and red flags failure. Use the light palette above or its dark counterpart in `dashboard/src/style.css`. The dotted emerald junction stays dark in both themes.

## Typography

IBM Plex Sans uses tabular figures to keep ages and counts steady during refresh. Reserve monospace for hashes. Keep the PR number prominent and the job ID, mode and age quieter.

## Layout

Center the workspace at up to 1420px. Give the queue 34% of the width (345 to 460px) and let each pane scroll independently. Tighten vertical gaps on desktops up to 780px tall. At 880px wide and below, replace the list with a 44px job picker and let the page scroll. At 600px and below, give the heading its own row.

## Elevation & Depth

Use fine rules between rows, a faint shadow around the workspace and a jade wash on the selected row.

## Shapes

Nest the rounded junction inside the workspace. Reserve circles for status dots and rail stops.

## Components

- Underline the active tab. Show keyboard focus in blue and use a blue border around the focused search or lane filter.
- Pair each status dot with text. Keep the status visible beside the selected PR.
- Bring the mint target and amber PR rails together at the candidate. Dash the final segment until confirmation. Move the dashes only during testing when motion is allowed.
- Outline Revision history and fill Review in sOCRates with jade.

## Do's and Don'ts

### Do

- **Do** label the destination Merge for live jobs and Verify for dry runs.
- **Do** give Candidate CI and Preview only separate rows.

### Don't

- **Don't** show a held job as failed or confirmed.
