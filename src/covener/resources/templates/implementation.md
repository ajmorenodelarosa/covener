---
status: in-progress
---

<!-- What happened, written by the agents once the tasks are approved; the human writes no entry
here, only the final `status: approved`. Entries in chronological order: `## Summary` (what, where,
how verified: the suite's commands and their exit codes over the change's final state, which QA
reads instead of running it again), `## Decisions`, `## QA` and `## Review` with
`Verdict: pass | pass with notes | fail` and numbered findings, `## Rework` after a review,
answering each id. `## Follow-ups`, anyone's, one line each:
`- bug|task: <the property in one line> — <place> (qa|review|engineer)`. The engineer sets
`status: review` when every task is ticked and QA and the reviewer pass; the human sets
`status: approved`, and `covener change close` refuses without it. With
`approvals: {implementation: off}` no one approves it: `covener change close` closes the change
from `review` once the rule holds and writes `approval: off` here. -->
