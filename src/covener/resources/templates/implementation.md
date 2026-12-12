---
status: in-progress
---

<!-- What happened, written by the agents once the tasks are approved; the human writes no entry
here, only the final `status: approved`. Entries in chronological order: `## Summary` (what, where,
how verified: the suite's commands and their exit codes over the change's final state, which QA
reads instead of running it again), `## Decisions`, `## QA` and `## Review` with
`Verdict: pass | pass with notes | fail` and their findings numbered (`Q1`, `R1`, …), `## Rework`
after a review, answering each id with `fixed`, `contested: <evidence>` or `follow-up`; the next
QA or Review entry then says `addressed` or `not addressed` per id. What the change found and
does not fix (a defect that predates it, the refactor a fix suggests) is one line under
`## Follow-ups`, whoever finds it, in a new `## Follow-ups` entry at the end when the last entry is
someone else's: `- bug|task: <the property in one line> — <place> (qa|review|engineer)`. Product
closes a line by appending `-> bugs/<id>`, `-> tasks/<id>` or `-> dropped: <reason>`;
`covener status` lists the open ones and they never block the archive. The engineer sets
`status: review` when every task is ticked and QA and the reviewer pass; the human sets
`status: approved`, and `covener change archive` refuses without it. With
`approvals: {implementation: off}` no one approves it: `covener change archive` closes the change
from `review` once the rule holds and writes `approval: off` here. -->
