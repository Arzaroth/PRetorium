# Mergeval

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Blood publishes a read-only snapshot. Vue, TypeScript, Vite and pnpm build the console. Caddy serves it privately.

## Users

Repository operators supervise a self-hosted GitHub merge coordinator while agents submit reviewed changes from the CLI.

## Product Purpose

See which revision is moving, which lane needs intervention and what happened to earlier attempts. Keep routine desktop checks within one screen.

## Capabilities and Constraints

Separate preview feedback from candidate checks, verification from a live merge and an uncertain write from a failure. Link to sOCRates for the exact repository, PR and reviewed head. Keep consent, recovery and all writes outside the browser.

## Evidence on Hand

The Winged Grail in icon.png identifies Mergeval. SQLite holds queue records, runner reservations and lane heartbeats. See [the operator guide](OPERATIONS.md).
