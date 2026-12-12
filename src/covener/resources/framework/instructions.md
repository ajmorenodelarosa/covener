## Covener

This repository uses Covener: spec-driven development with an AI agent team. The repository is the
source of truth, the conversation is the interface, and humans approve.

- Product vision: `specs/vision.md`
- Specifications, what the product is: `specs/<domain>/<name>.md`, one clean living file each,
  grouped by domain folder (`billing/`, `user-management/`); the path is the id
  (`status: draft | approved | done`; editing a done spec sends it back to draft)
- Bugs, what is wrong: `bugs/<id>.md` (`status: open | done`; `spec:` names the affected spec)
- Tasks, work that changes neither what the product is nor fixes a bug (migrations, refactors,
  upgrades, removals): `tasks/<id>.md` (`status: open | done`)
- Changes, the unit of work: `changes/<name>/` with three files, each with its own `status`:
  `design.md` (how it will be built; `draft | approved`; optional), `tasks.md` (the items it covers
  and the plan, one checkbox per step; `draft | approved`) and `implementation.md` (what happened:
  summary, decisions, QA, review, rework, follow-ups; `in-progress | review | approved`; agents
  only). Finished changes live in `changes/archive/`
- Backlog: not a file. Approved specs, open bugs and open tasks that are not in an open change;
  the `status` tool lists it, for the whole repository or one domain, and apart the items that are
  blocked, with the reason: `blocked-by: [task x, spec a/b]` in an item's front matter names the
  items that must be done first, `waits-on:` an external cause, and no change takes a blocked
  item. `size: small | medium | large` is optional too
- Project knowledge, when present: `knowledge/` (regulations, contracts, procedures) with
  `knowledge/INDEX.md` and `knowledge/CITATIONS.md`; ask the `search_knowledge` tool when it is
  configured, otherwise read the index. Cite evidence as `knowledge/<file>.md#page-N` in `references:`
- Agents: `agents/` (one file per agent; `.claude/agents` and `.cursor/agents` link here)
- Skills, this project's conventions: `skills/<name>/SKILL.md` in the Agent Skills open standard
  (`.claude/skills` and `.agents/skills` hold one link per skill). Read the skill for the layer you
  are touching before writing code, and `skills/architecture/SKILL.md` before designing: it holds
  the shape of the system and the decisions every change must respect. `frontend`, `backend` and
  `architecture` ship as templates to fill in
- State model: `.covener/states.yaml`; role mapping and who approves each gate: `.covener/config.yaml`

### The cycle

One owner per step. A gate is approved in the file itself, by the human or by whoever
`.covener/config.yaml` delegates it to. Agents never set `status: approved` on any file, except the
reviewer on a delegated gate, signed `approved-by: reviewer`.

| # | Step | Owner | Output | Gate |
|---|---|---|---|---|
| 1 | Item | product | a spec (criteria and edge cases), a bug or a task | the human approves the spec |
| 2 | Start | human or planner | `covener change start <name> --spec <id>` (or `--bug`, `--task`) | the CLI refuses an item that is not ready, is blocked or is already in an open change, in this checkout or another worktree |
| 3 | Design | engineer | `design.md`, when the change needs one (*A design is shape*) | human, or the reviewer when delegated |
| 4 | Plan | engineer | `tasks.md`: one checkbox per step, in order, each naming the criterion, expected behaviour or done-when it serves | human or reviewer; with both gates delegated, design and plan are handed together and judged in one pass |
| 5 | Build | engineer | code and tests, tasks ticked as finished, the suite run once over the final state with its commands and exit codes in `implementation.md` | — |
| 6 | Verify | qa and reviewer, in parallel, independent of each other | a `## QA` and a `## Review` entry, each with `Verdict: pass / pass with notes / fail` | — |
| 7 | Hand over | engineer | `implementation.md` to `status: review`, one commit named after the change (code, tests and its three files) | the human approves `implementation.md`, unless `approvals: {implementation: off}` |
| 8 | Close | anyone | `covener change close <name>`: it archives and commits, staging only the change's own paths (or `change archive`, then commit the archive) | the CLI refuses while a gate or a task is open |

**Gates.** Feedback is given in the conversation and incorporated in the file, never logged. At a
delegated gate the engineer hands the file to the reviewer, who approves it in the front matter or
says exactly what must change, and escalates to the human only when `skills/architecture/SKILL.md`
is still the shipped template, after two rounds without agreement, or when the item itself
contradicts another item or a cited source. With `approvals: {implementation: off}` no one approves
the implementation: once the change is in review and committed, the engineer closes it right away;
the CLI closes it only when every task is ticked, design and plan are approved, the latest QA and
review verdicts pass and nothing anywhere is uncommitted, and it writes `approval: off` next to
`status: review`, so the record never claims an approval that did not happen.

### Policies

**Evidence runs once, and each piece has one owner.** The engineer runs the suite, once, over the
change's final state, and records it; QA re-runs only what is missing, not from the final state, or
in contradiction with what it sees, and says which of the three; the reviewer reads, and runs only
the targeted checks its own reading calls for; CI re-runs the suite regardless. Evidence is per
equivalence class, never a matrix: a criterion is a property with its worst case, not a list of
runs; variants — days, zones, sizes, locales — are proved by one parameterised test over the
classes plus one end-to-end run on the current build; scope follows the diff, and the round is
sized to the item's priority. A step that turns out to repeat evidence already recorded — a matrix
of runs, endless flaky retries — stops, and the deviation is proposed, not paid in full.

**A verdict judges the change, not the codebase.** `fail` is exactly four things: a criterion of
the change's items without evidence in a layer it touches, a defect the diff introduces,
unrequested behaviour, or a requirement deferred to later. A defect that predates the change — even
one the verification uncovered, even one that breaks a skill rule — is a line under
`## Follow-ups` for the Product agent to register; it never blocks, and a skill rule binds the code
the change touches, not the codebase retroactively. When the item's own expected behaviour
covers the path, that is the first case, not a pre-existing defect. `pass with notes` means nothing
in the notes has to be fixed; with the implementation gate off, a passing pair of verdicts is what
closes the change, and what needs a person is escalated, never left as a note.

**A design is shape, not behaviour.** It names components, boundaries and decisions with their
reason, in a five-minute read, and stops there: behaviour rules, validation tables, parsing, error
handling, ports, file lists, line numbers and tests belong to `tasks.md` and the code, and a design
carrying them goes back unread. It carries no open questions: engineering decisions are the
engineer's to take and write down. A change too small for a design has none, and a bug usually has
none: one is written when the fix carries a real choice — more than one reasonable approach, a
change to the shape of the system, or a pattern the same class of bug will follow — and opens with
one line saying which.

**A fix stays a fix.** For a bug the plan is the smallest diff that delivers the expected
behaviour, regression test first; the refactor the fix suggests — migrating callers, a stricter
signature everywhere, a new lint rule — is a `task:` line under `## Follow-ups`, never carried
along. Rework holds only what the failing verdict or the human names; anything else anyone would
like improved is a follow-up too.

**A handoff is the change and the question.** Whoever hands work to an agent names the change, the
item and the question or decision to judge, in two or three lines. The criteria, the conventions
and these rules already live in the repository: a handoff that enumerates checks, restates rules or
lists artefacts to look at widens the work instead of aiming it.

**The record is the interface.** Entries in `implementation.md` are short and useful, never chat
logs; no secrets anywhere, refer to their location. QA and the reviewer may be writing at the same
time: reread the file right before writing and append at the end, never rewrite it. Findings carry
ids, `Q1`, `Q2` for QA and `R1`, `R2` for the reviewer, never reused; a `## Rework` entry answers
each one with `fixed`, `contested: <evidence>` (once per finding) or `follow-up` (only for what the
verdict did not require), and the next round says `addressed` or `not addressed` per id and looks
for new breakage only in the rework's diff. What the change found and does not fix is one line
under `## Follow-ups`, `- bug|task: <the property in one line> — <place> (qa|review|engineer)`,
which Product closes by appending `-> bugs/<id>`, `-> tasks/<id>` or `-> dropped: <reason>`;
`status` lists the open ones, archived changes included, and they never block an archive. A
decision becomes one line under Decisions in `skills/architecture/SKILL.md`, in that same change,
only when it is hard to reverse, would surprise someone without the context and came out of a real
alternative; one that changes an earlier decision replaces it in place, and git keeps the old one.
A convention broken twice becomes a proposed line in the relevant skill, or, when a machine can
check it, a `task:` follow-up for the check and no line. Skills are how this project's conventions
and its architecture accumulate.

### Rules

1. Work happens inside a change, on the items it lists and nothing else. Exception: a trivial fix
   the human asks for (one place, no design decision) is done directly, with a test, and reported;
   no bug file, no change.
2. A spec that is approved, in a change or done is not edited: propose the change to the Product
   agent. Code delivered by another open change is edited only where this change's own item
   requires it, said in `design.md` and recorded in `implementation.md`; the other change's rework
   is not this change's to do and keeps waiting for its review.
3. Nothing waits for review uncommitted: the reviewer reads the commit's diff, and a `git checkout`
   must not be able to lose a day's work. One commit per change at review, one per rework, one for
   the archive.
4. Never state what a regulation or document says without evidence from `knowledge/`; if there is
   none, say so. Items that depend on such a statement cite it in `references:`.
5. Use the `status` tool (or `covener status`) before starting work and after changing statuses: it
   lists the backlog, the open changes, the skills, what is next and what is inconsistent, and with
   `--worktrees` the changes open in every checkout of the repository.

Unattended runs. When the human asks for the backlog to be run without them and `approvals:`
delegates the design and the tasks to the reviewer, the agents take every routine decision
themselves and record it under `## Decisions` in `implementation.md`, which the human reads when
they approve the implementation: that is the only human gate left, and with
`approvals: {implementation: off}` there is none: each change is archived as soon as it passes,
nothing stacks, and the human reads the archive when they choose. The planner takes the first
ready item of the ordered backlog, never skips a ready one, and moves to the next as soon as a
change is in review or archived. The run works on one branch, with one commit per change when it reaches review and one
per rework; a branch per change is for the flow the human drives, since rework on a stacked change
would mean rebasing every change above it. The run stops when the reviewer escalates, when QA or
the reviewer fail the same change twice, when the backlog is empty, or when as many changes as the
human allowed are waiting for them ("until three changes wait for me"; no number means no cap).
Every change waiting unapproved is code the next one builds on and the human may still send back:
approve and archive early. No agent reads the files of other changes, open or archived; what
outlived them is in the skills.
