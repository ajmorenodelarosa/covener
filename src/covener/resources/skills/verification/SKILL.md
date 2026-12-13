---
name: verification
description: How this project is started and how a change is checked by running it, not only by reading it — the tests it touches, the build, a real request against the running API, the page opened in a browser — and what evidence to record. Use before handing a change over, and when verifying one.
---

# Verification

<!-- TODO: under Start and Check a change, write this project's own commands, URLs and test users
in place of the descriptions. Keep it to what an agent runs, not advice. -->

Reading a diff shows what the code says; running it shows what it does. Check your own work this
way before you hand it over. It does not replace QA or the review: it leaves them what you could
not see.

## Start
The commands that bring the project up from a clean checkout — dependencies, database, seed data,
the servers — the URL each part answers on, and how to stop only what you started.

## Check a change
- **The tests it touches:** the command that runs one file or one test, per layer.
- **The build:** the command, and which warnings count as failures.
- **The API:** one real request against the running server for each endpoint the change touches,
  and the status and body it should return. How to sign in as a test user: where the credentials
  live, never the credentials.
- **The web UI:** the page opened in a browser (the Playwright MCP, or the harness's own browser).
  Check behaviour with the accessibility snapshot: roles, names, states, what an action changes.
  Take screenshots only for layout — clipping, overlap, wrapping — at phone width (390 px) and
  desktop width (1280 px). Screenshots are working material: keep them outside the repository and
  never commit them.

## Evidence
In `implementation.md`, one line per check: the command and its exit code, the request and the
status it returned, the page and what the snapshot showed. No logs, no screenshots.
