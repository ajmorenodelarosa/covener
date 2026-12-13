## Covener

This repository uses Covener: spec-driven development with an AI agent team. The repository is the
source of truth, the conversation is the interface, and humans approve.

- Vision: `specs/vision.md`. Specs, what the product is: `specs/<domain>/<name>.md`, the path is the
  id (`draft | approved | done`; editing a done spec sends it back to draft). Bugs, what is wrong:
  `bugs/<id>.md`. Tasks, work that is neither (migrations, refactors, upgrades): `tasks/<id>.md`
- Changes, the unit of work: `changes/<name>/` with `design.md` (optional), `tasks.md` (the items
  and the plan) and `implementation.md` (what happened; agents only); `changes/TEMPLATE/` says what
  goes in each. Finished changes live in `changes/archive/`
- Backlog: not a file. The `status` tool (or `covener status`) lists it, the open changes, what is
  next and what is inconsistent: use it before starting work and after changing a status
- Knowledge, when present: `knowledge/`; ask `search_knowledge`, or read `knowledge/INDEX.md`
- Agents: `agents/`. Skills, this project's conventions: `skills/<name>/SKILL.md`. Read the skill
  for the layer you touch before writing code, and `skills/architecture/SKILL.md` before designing
- Who approves each gate: `.covener/config.yaml`

### The cycle

| # | Step | Owner | Output | Gate |
|---|---|---|---|---|
| 1 | Item | product | a spec (criteria and edge cases), a bug or a task | the human approves the spec |
| 2 | Start | human or planner | `covener change start <name> --spec <id>` (or `--bug`, `--task`) | the CLI refuses an item that is not ready |
| 3 | Design | engineer | `design.md`, when the change needs one | human, or the reviewer when delegated |
| 4 | Plan | engineer | `tasks.md`: one checkbox per step, each naming what it serves | human, or the reviewer when delegated; no code before it is approved |
| 5 | Build | engineer | code and tests, tasks ticked, the suite run once over the final state, commands and exit codes recorded | — |
| 6 | Verify | qa and reviewer, in parallel, independent of each other | a `## QA` and a `## Review` entry, each ending `Verdict: pass / pass with notes / fail` | — |
| 7 | Hand over | engineer | `implementation.md` to `status: review`, one commit named after the change (code, tests and its three files) | the human approves `implementation.md`, unless `approvals: {implementation: off}` |
| 8 | Close | anyone | `covener change close <name>` | the CLI refuses while a gate or a task is open |

**Gates.** A gate is approved in the file itself. Agents never set `status: approved` on any file,
except the reviewer on a gate delegated to it, signed `approved-by: reviewer`. Feedback is given in
the conversation and incorporated in the file. At a delegated gate the reviewer approves or says
exactly what must change, and escalates to the human only when `skills/architecture/SKILL.md` is
still the shipped template, after two rounds without agreement, or when the item contradicts
another item or a cited source. With `approvals: {implementation: off}` no one approves the
implementation: once it is in review and committed, the engineer runs `covener change close`,
which refuses until the closing rule holds and records `approval: off` itself.

### Policies

**Evidence runs once, and each piece has one owner.** The engineer runs the suite once, over the
change's final state, and records it; QA re-runs only what is missing, stale or contradicted, and
says which; the reviewer runs only the targeted checks its own reading calls for. Scope follows
the diff. A criterion is a property with its worst case, proved per equivalence class — one
parameterised test plus one end-to-end run — never by a matrix of runs. Work that turns out to
repeat recorded evidence stops, and the deviation is proposed.

**A verdict judges the change, not the codebase.** `fail` is exactly four things: a criterion of
the change's items without evidence in a layer it touches, a defect the diff introduces,
unrequested behaviour, or a requirement deferred to later. A defect that predates the change, even
one that breaks a skill rule, is a line under `## Follow-ups` and never blocks: skills bind the code
the change touches. When the item's own expected behaviour covers the path, it is the first case,
not a pre-existing defect. `pass with notes` means nothing in the notes has to be fixed; what needs
a person is escalated, never left as a note. A second round checks the findings and looks for new
breakage only in the rework's diff.

**A design is shape, not behaviour.** Components, boundaries and decisions with their reason, in a
five-minute read, with no open questions; behaviour, validation, error handling, file lists and
tests belong to `tasks.md` and the code. Most bugs need no design.

**A fix stays a fix.** For a bug, the smallest diff that delivers the expected behaviour,
regression test first; the refactor it suggests is a `task:` follow-up. Rework holds only what the
failing verdict or the human names.

**A handoff is the change and the question,** in two or three lines. The criteria, conventions and
rules are already in the repository; restating them widens the work.

**The record is the interface.** Entries in `implementation.md` are short; no secrets, refer to
where they live. QA and the reviewer may write at the same time: reread the file right before
writing and append, never rewrite. What a change finds and does not fix is one line under
`## Follow-ups`, which Product closes. A decision that is hard to reverse, would surprise someone
without the context and came out of a real alternative becomes one line under Decisions in
`skills/architecture/SKILL.md`, in the same change. A problem found twice becomes a proposed skill
line, or a check when a machine can run one.

### Rules

1. Work happens inside a change, on the items it lists and nothing else. Exception: a trivial fix
   the human asks for (one place, no design decision) is done directly, with a test, and reported.
2. A spec that is approved, in a change or done is not edited: propose the change to Product. Code
   another open change delivered is edited only where this change's item requires it, and recorded;
   that change's rework stays its own.
3. Nothing waits for review uncommitted. One commit per change at review, one per rework, one for
   the archive.
4. Never state what a regulation or document says without evidence from `knowledge/`; if there is
   none, say so. Items that depend on one cite it in `references:`.
5. No agent reads the files of other changes, open or archived, except Product closing a follow-up:
   what outlived them is in the skills.

**Unattended runs.** When the human asks for the backlog to be run without them, the agents take
every routine decision themselves and record it under `## Decisions` in `implementation.md`. The
planner takes the first ready item and never skips one. The run works on one branch, one commit
per change at review and one per rework. It stops when the reviewer escalates, when QA or the reviewer fail the same change
twice, when the backlog is empty, or when as many changes as the human allowed wait for them.
