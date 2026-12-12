---
title: <What has to be done, in one line>
status: open
priority: medium
spec: <optional id of the spec it serves, e.g. billing/refunds; gives the task its domain>
references: []   # optional: the spec, bug or knowledge page that motivates it
# optional: size: small | medium | large; blocked-by: [task x, spec a/b] (done first); waits-on: "<external cause>"
---

## Goal
What is different when this is finished.

## Why
The reason it is worth a change: risk, cost, a spec that needs it, an upgrade that cannot wait.

## Scope
What is in and what is deliberately out.

## Done when
Verifiable statements: the migration ran without data loss, the old library is gone, CI is green.

## Risk and rollback
What can go wrong and how to undo it.
