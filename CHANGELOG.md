# Changelog

## [Unreleased]

## [0.12.0] - 2026-12-13

Every new field and section is optional, and the `--json` additions (`blocked`, `follow_ups`,
`governance.open_follow_ups`, `size`, `worktrees`) are additive. Three defaults do change; they are
listed first under Changed.

### Added
- **Agents check their work by running it.** A fourth starter skill, `verification`, a template to
  fill in like the others: how the project is started, how a change is checked for real (the tests
  it touches, the build, a real request against the running API, the page opened in a browser,
  behaviour through the accessibility snapshot and screenshots only for layout, never committed)
  and what evidence to record. The engineer and QA preload it through `skills:` in their front
  matter; no prompt text was added. Independent QA and review are unchanged: a self-check narrows
  what they find, it does not replace them, since tests an agent writes for its own code bias its
  own debugging (Chen et al., ACL 2025, arXiv:2501.12793). When `init` finds a web framework in a
  `package.json` (the root or two folders down, `node_modules` aside) and no Playwright server in
  `.mcp.json` or `.cursor/mcp.json`, it prints the entry to add; it installs and writes nothing,
  and needs no Node to run.
- **Follow-ups the CLI reads.** What a change finds and does not fix is one line under
  `## Follow-ups` in its `implementation.md`:
  `- bug|task: <the property in one line> — <place> (qa|review|engineer)`. The Product agent closes
  a line by appending `-> bugs/<id>`, `-> tasks/<id>` or `-> dropped: <reason>`. `covener status`
  counts the open lines under Governance, archived changes included, and lists each under Next for
  Product (`follow_ups` and `governance.open_follow_ups` in `--json` and in the MCP tool). A line
  closed on a bug or task that does not exist is a warning, `change.follow-up-unknown-target`.
  Open lines never block an archive. Pre-existing defects, the refactor a fix suggests and other
  improvements go there, where they used to go to an agent's recap.
- **Blocked and sized items.** Optional front matter on specs, bugs and tasks:
  `blocked-by: [task x, spec a/b, bug y]` (items of this repository), `waits-on: "<external cause>"`
  and `size: small | medium | large`. An item is blocked until everything in its `blocked-by` is
  done and it has no `waits-on` (an empty or false one counts as none). `status` lists the blocked
  items apart from the backlog a change may take, each with its reason (`blocked` in `--json` and
  in the MCP tool; backlog entries gain `size`), and `change start` refuses a blocked item and says
  why. A `blocked-by` that names no item of the repository (`<kind>.unknown-blocker`) or closes a
  loop (`<kind>.blocked-by-cycle`) is an error, checked on items that are not done; an unknown
  `size` is a warning. The planner takes the first ready item — "never skip" now means never skip
  a ready one — and may batch items of one domain when their sizes allow. Item references may be
  written `task x` as well as `task: x`, in a change's `items:` too.
- **A bar for decisions.** A decision is recorded under Decisions in the architecture skill only
  when it is hard to reverse, would surprise someone without the context, and came out of a real
  alternative; one that changes an earlier decision replaces it in place, and git keeps the old
  one. Stated in AGENTS.md's *The record is the interface* and in the architecture skill template
  (a skill you already filled in is yours and is not touched). A convention broken twice, when a
  machine can check it, is proposed as a `task:` follow-up for the check instead of another skill
  line.
- **`skill.too-long`.** `status` warns about every Markdown file of a skill, `SKILL.md` and its
  reference files alike, that is over a byte budget: 30,000 by default,
  `skills: {max-bytes: N}` in `.covener/config.yaml` to change it, `0` to turn it off. A long
  `SKILL.md` is told to move detail into `reference/`, a long reference file to split. The default
  is about 7,500 tokens read on every use, well above the 5,000 the Agent Skills guidance suggests
  for a `SKILL.md`, and the size past which a harness's shell tool may return only the first part
  of a file with no error: it marks a file that is too long, not one that is merely full.
- **`covener change close <name>`.** `archive` plus the commit made by hand after it, under the
  same rules: it requires what `archive` requires (the human's approval, or with
  `approvals: {implementation: off}` the record in `review` and the closing rule), archives, and
  commits `<name>: archive`. It stages only the change's own paths (its folder, the archive folder
  and the item files it marks done) and never everything; an item file with uncommitted edits is
  refused before anything is written, since the commit would carry them. It never sets `approved`.
  `change archive` is unchanged; `status` now names `change close` as the next step for a change
  that passed with the gate off.
- **Changes visible across worktrees.** `covener status --worktrees` reads `git worktree list` and
  adds a Worktrees section: each checkout with its branch, its open changes, their state and how
  long ago the newest file of each changed, and, when the same change is open in two checkouts,
  which ones (`worktrees` in `--json`; a `worktrees` argument on the MCP `status` tool). A change
  this checkout already archived, with the same name and the same items, is not listed: the other
  checkout is only behind. Outside git, or with a single checkout, nothing changes.

### Changed
- **Three defaults.** `status` warns `skill.too-long` about skill files over 30,000 bytes;
  `change start` refuses an item that an open change in another worktree of the repository holds,
  names the checkout and says to archive or remove that change there to release it (unless this
  checkout archived a change of that name holding the item); and a list line under a free-form
  `## Follow-ups` heading in an open change that is not `- bug: ...` or `- task: ...` gets a
  warning, `change.follow-up-unreadable`.
- **Findings with ids.** QA and Review entries number their findings and a `## Rework` entry
  answers each id (the `implementation.md` template); a second round looks for new breakage only
  in the rework's diff (AGENTS.md). The CLI reads verdicts as before.
- **The reviewer reads the diff before the record.** Its reading order is now the items and what
  was approved for them, then the diff, taking its own notes, and only then `implementation.md`,
  trying to refute each claim. Its check on tests is no longer "tests actually test the criteria":
  for each changed behaviour it names the smallest regression and the assertion that would fail on
  it — snapshots, no-throw, mock-call counts and assertions on source text do not count — and for
  deleted code, which contract it carried and where that lives now.
- **Open questions carry their recommended answer.** In the spec template and in Product's prompt:
  each open question of a spec comes with the answer Product recommends, so approving the spec
  accepts it instead of leaving the question open in an approved file.
- **The prompts are pruned, and their wording changed.** The AGENTS.md block and the five agent
  prompts are about 40% shorter (5,953 words to 3,509): each states the goal and the boundaries
  and trusts judgement for the rest. Cut: rules stated twice, rationale, procedure the change
  templates already carry, and checks the CLI enforces by refusing or that `status` names as the
  next step. Kept: who may set `status: approved`, the gates and when to escalate, what `fail`
  means, that evidence runs once, one commit per change, and the planner never skipping an item.
  One rule is stricter: Product no longer sets a spec `approved` when the human tells it to; only
  the human sets it. Otherwise the behaviour is meant to be the same, but this is a rewording an
  agent reads differently, not a refactor: read the diff once after upgrading. A new test,
  `tests/test_prompts.py`, lists the load-bearing phrases each prompt must still state, so later
  pruning cannot drop one by accident.

### Upgrading
```bash
pip install -U covener            # uv: uv tool install --reinstall --refresh "covener[mcp]"
git commit -am "wip"
covener init --update-defaults --install-agents
git diff
```
`--update-defaults` rewrites the agent prompts and `changes/TEMPLATE/` (the AGENTS.md block is
refreshed by any `init`); `--install-agents` adds the new `skills/verification/SKILL.md`, which a
plain `init` only reports as missing (it also restores the default definition of any configured
role whose agent file you deleted; set that role to `off` first if you meant it). The prompt wording changed throughout (see *The prompts are
pruned* above): read the diff once, and move any rule you had added inside a prompt into a skill.
Front matter is yours and is kept, so add the new skill to `agents/engineer.md` and `agents/qa.md`
by hand:
```yaml
skills:
  - verification
```
`specs/TEMPLATE.md`, `bugs/TEMPLATE.md`, `tasks/TEMPLATE.md` and your skills are yours and are not
rewritten: copy the optional front matter line and the open-questions line from this entry if you
want them there, and the Decisions bar into your own architecture skill. With a web UI, `init`
prints the Playwright MCP entry to add; nothing is installed.

## [0.11.0] - 2026-10-05

Five releases patched the prompts sentence by sentence, and each incident kept finding the same
three flaws: roles defined by task lists instead of by the evidence only they produce, so agents
maximise and every fix carves "not yours" by hand; a protocol smeared across four files as mutual
descriptions, kept in sync manually, thinnest exactly in AGENTS.md — the one file the orchestrator
reads — and overridden by every handoff; and accretion, with prompts growing 25–61% in a week while
compliance decays with length. This release restructures instead of patching. Same rules, new
homes; behaviour-neutral by intent.

### Changed
- AGENTS.md is the single home of the protocol and the policies. The cycle is a table — step,
  owner, output, gate — plus a *Gates* paragraph (delegation, escalation, the gate turned off).
  Six named policies state each cross-role rule once: *Evidence runs once, and each piece has one
  owner*; *A verdict judges the change, not the codebase*; *A design is shape, not behaviour*;
  *A fix stays a fix*; *A handoff is the change and the question*; *The record is the interface*.
  The ten numbered rules become five: authority and scope, nothing that is cycle or policy.
- Role prompts define each role by its unique product and cite policies by name instead of
  restating them: the engineer makes working software and the record (116 → 70 lines), QA gives
  the one evidence nobody else can — the change verified from outside, in a mode the engineer did
  not use (71 → 50) — and the reviewer gives the judgement of what costs more later than now
  (139 → 102). The mirror sentences describing other roles' duties are gone; they were three
  copies to keep consistent by hand.
- The handoff contract is now general: whoever hands work to an agent names the change, the item
  and the question, in two or three lines — a handoff that enumerates checks, restates rules or
  lists artefacts widens the work instead of aiming it. It was 0.10.1's rule for the design
  handoff; the matrix incident showed every handoff needs it.
- The design template's comment cites the policy instead of restating it.

Every rule from 0.9.1 to 0.10.4 has a traced home; the release notes of those versions remain the
rationale. War stories live here, not in the prompts.

### Upgrading
```bash
pip install -U covener            # uv: uv tool install --reinstall --refresh "covener[mcp]"
git commit -am "wip"
covener init --update-defaults    # rewrites every agent prompt and the AGENTS.md block
git diff                          # the prompts are rewritten wholesale: review once, not per line
```
Your `model:`/`effort:` front matter, your skills and `.covener/config.yaml` are untouched, as
always. Project-specific rules you added inside an agent prompt (rather than in `skills/`) will be
overwritten: move them to a skill first.

## [0.10.4] - 2026-09-29

A test-tool bug cost three and a half hours: its expected behaviour said "on every weekday and
hour", the plan turned that into nine full end-to-end runs, and the reviewer's plan gate approved
the matrix and widened it — although the change's own parameterised test already covered all the
classes. 0.10.2's equivalence-class rule lived only in QA, the gate where evidence is paid; the
cost was committed three gates earlier. A rule about cost belongs at the gate where the cost is
committed. Prompts only.

### Changed
- Criteria state the property and its worst case, never an enumeration of the runs that would prove
  it: how a criterion is verified is the plan's, and a criterion written as a matrix buys a matrix
  of executions downstream. In `product.md` for specs and for a bug's expected behaviour.
- The plan proves variants — days, zones, sizes, locales — with one parameterised test over their
  equivalence classes plus one end-to-end run on the current build to confirm the wiring
  (`engineer.md`). The reviewer's plan gate sends back a plan that repeats an expensive run over a
  matrix, the same way it sends back a domain-wide refactor: more runs of the same class raise the
  cost, not the bar (`reviewer.md`).
- A step whose execution turns out to repeat evidence already recorded — a matrix of runs, endless
  flaky retries — is stopped and the deviation proposed under `## Decisions`, not paid in full
  (`engineer.md`). Countable mid-flight, unlike a clock an agent cannot watch.
- One team-level sentence in AGENTS.md rule 3, read by every role: criteria, plans and reviews never
  multiply the same evidence over a matrix.

### Upgrading
```bash
pip install -U covener            # uv: uv tool install --reinstall --refresh "covener[mcp]"
git commit -am "wip"              # --update-defaults rewrites the agent prompts
covener init --update-defaults    # everything init does, plus the new prompts
git diff                          # what changed in the prompts
```

## [0.10.3] - 2026-09-29

Windows CI caught 0.10.2's release commit: a test rewrote an agent prompt without naming an
encoding, so it was written back as cp1252, and the em dash 0.10.2 added to the reviewer's prompt
made the next utf-8 read blow up. The published package was never affected; only the suite was red.

### Fixed
- Every file the tests read or write names utf-8 explicitly, and the suite now runs under
  `PYTHONWARNDEFAULTENCODING=1` with `EncodingWarning` as an error in CI, so any file I/O that
  relies on the platform locale fails the build before it can fail only on Windows.
- `covener change archive` decodes `git status` output as utf-8 instead of the platform locale, so
  a non-ASCII path in an uncommitted file cannot confuse the uncommitted check on Windows.

## [0.10.2] - 2026-09-29

Three hundred minutes on two bugs. A skill rule written as an absolute turned every QA round into a
platform audit: each round uncovered a real, pre-existing defect, and since any finding was a
`fail`, the change could not close although its own criteria had passed since round two. The other
bug's plan grew into a 97-file refactor, after which a 43-minute QA over 84 pages, 8 time zones and
2 browsers was legitimately in scope. Rounds are the multiplier and the diff is the base; this
release bounds both. Prompts only.

### Changed
- The verdict judges the change, not the codebase. `fail` is exactly four things, the same closed
  list for QA and the reviewer: a criterion of the change's items without evidence in a layer it
  touches, a defect the diff introduces, unrequested behaviour, or a requirement deferred to later.
  A defect that predates the change — even one the verification uncovered, even one that breaks a
  skill rule — is reported for the product agent to register as a bug and never blocks: a skill rule
  binds the code the change touches, not the codebase retroactively. When the item's own expected
  behaviour covers the path, that is the first case, not a pre-existing defect.
- A bug's plan is the smallest diff that delivers the expected behaviour, regression test first. The
  refactor the fix suggests — migrating callers, a stricter signature everywhere, a new lint rule —
  is proposed as a `tasks/<id>.md` item in the recap, and the reviewer sends back a bug's plan that
  changes signatures across a domain, migrates callers or touches files its expected behaviour does
  not need: the minimal fix stays, the rest becomes a task.
- QA samples equivalence classes instead of enumerating matrices: the worst time zone rather than
  all of them, one page per template rather than every page, the newest build rather than sixty days
  of them. A matrix multiplies the same evidence; it adds none. The round is sized to the item's
  priority: a medium bug does not get a money path's verification.
- Rework holds only what the failing verdict or the human names; anything else anyone would like
  improved is a follow-up in the recap. AGENTS.md rule 5 now covers rework after a failing verdict —
  the unattended case was not described — and rule 6's "what needs fixing is a `fail`" became "what
  this change introduced or left unmet".
- The rules hold in both flows: they are anchored in the verdicts and the plan gate, which exist
  whether a human or the reviewer approves and whether the implementation gate is on or off.

### Upgrading
```bash
pip install -U covener            # uv: uv tool install --reinstall --refresh "covener[mcp]"
git commit -am "wip"              # --update-defaults rewrites the agent prompts
covener init --update-defaults    # everything init does, plus the new prompts and templates
git diff                          # what changed in the prompts
```
This release is almost entirely prompts: without `--update-defaults` you get the AGENTS.md rules
without the agents that follow them.

## [0.10.1] - 2026-09-28

A design review took forty minutes, twice, on a bug fix, and a QA round another thirty-eight after
the change had already passed twice. The design had descended into the code: parameter parsing,
error handling, a port number, what a check does on Ctrl-C. QA re-ran the battery the engineer had
just run, plus an accessibility sweep over 61 pages for a diff about date formatting. Both agents
were doing the work again instead of doing their own. Prompts only.

### Changed
- A design names components, boundaries and decisions with their reason, and stops there. Behaviour
  rules, validation tables, error handling, parameter parsing, ports, flags, signatures, file lists,
  line numbers and tests belong to `tasks.md`, the code and the QA entry. Adding a check to CI is a
  design decision; what it does when its port is taken is not. The rule was advice before ("no
  tests, no lists of files, no line numbers") and lost; it is now what the gate checks first.
- The reviewer checks altitude before anything else and sends a design carrying the plan's detail
  back in that one finding, **without reading the rest**. Rejecting on form costs a minute; reading
  a design as if it were code costs the forty.
- The design and plan gate is self-contained in the reviewer's prompt, with its own closed read list
  (the items, `design.md`, `tasks.md`, `skills/architecture/SKILL.md`, `specs/vision.md`, the pages
  an item cites) and an explicit nothing else: no code, no `git diff`, no `implementation.md`, no
  `search_knowledge` sweep, no tooling, nothing to run. It resolved to "apply the checks above that
  apply" before, so the agent walked the code review's six checks, security and compliance included.
  Needing the code to decide is now the finding, not a reason to go reading.
- A second round judges the revision against the findings the first gave, and raises something new
  only where the revision introduced it.
- A bug usually has no `design.md`: its spec already says what the behaviour must be, and where the
  fix goes is the plan's. One is written when the fix carries a real choice — more than one
  reasonable approach with different trade-offs, a change to the shape of the system, or a pattern
  the same class of bug will follow — and opens with one line saying which; reproducing the bug and
  locating its cause is not a design, and the reviewer sends that back. "Too small for a design" was
  left to the engineer's judgement before, and an agent offered optional work does it.
- The engineer hands a design over with the decision it wants judged and what it assumed, two or
  three lines. Listing artefacts for the reviewer to check widens the review instead of aiming it.
- Each check runs once. The engineer runs the suite as its last task, over the change's final state,
  and records the commands and their exit codes in `implementation.md`. QA reads that instead of
  running it again, and re-runs only when the evidence is missing, is not from the final state, or
  contradicts what it sees, saying which of the three. CI runs the suite again regardless, so what
  QA's independence protects was never the suite. 0.9.4 gave execution to QA to stop the reviewer
  duplicating it; the duplication simply moved.
- QA starts from the acceptance criteria, not from the catalogue of checks, and spends its round on
  the angle nobody else took: every criterion verified from outside, hostile input against what the
  diff touches, and **a mode the engineer did not use** — the production build rather than the dev
  server, another time zone, another browser — named in its entry. That is what found a service
  worker serving the API from cache; re-running the suite found nothing.
- Scope follows the diff: no accessibility sweep without an interface change, no backend suite for a
  frontend-only diff, the journeys the change touches rather than all of them. A full sweep is for a
  cross-cutting change. QA names what it ran and what put it in scope.
- QA still confirms a bug's regression test fails without the fix, however plainly the record states
  it: one test against the code before the fix, not the suite. It is the only falsifiable claim in a
  fix and the one most easily got wrong by accident.

### Upgrading
```bash
pip install -U covener            # uv: uv tool install --reinstall --refresh "covener[mcp]"
git commit -am "wip"              # --update-defaults rewrites the agent prompts
covener init --update-defaults    # everything init does, plus the new prompts and templates
git diff                          # what changed in the prompts
```
`--update-defaults` is a flag on `init`, so one run is enough. Plain `covener init` refreshes
`.covener/states.yaml` and the AGENTS.md block but leaves the agent prompts alone, naming the ones
that differ; this release is almost entirely prompts, so without the flag you get the rules without
the fix. Your `model:` and `effort:` survive, an agent you renamed is skipped, and `skills/` and
`.covener/config.yaml` are never touched.

## [0.10.0] - 2026-09-28

The implementation gate can be turned off, for a prototype built in one go. No one approves, and the
record says so.

### Added
- `approvals: {implementation: off}` in `.covener/config.yaml`; `human` stays the default. The
  implementation gate takes `human` or `off`, never `reviewer`: QA and the reviewer already read the
  implementation, so handing it to an agent would be a second review or a signature for nothing.
- With the gate off, `covener change archive` closes a change in `review` when every task is ticked,
  the design and the plan are approved, the latest QA and review verdicts are `pass` or
  `pass with notes`, and nothing is uncommitted (tracked changes anywhere, or anything in the change
  folder). It writes `approval: off` next to `status: review` in `implementation.md` instead of an
  approval, marks the items done and archives.
- Checks: `change.closed-without-the-rule` re-checks the rule from an archived change's own files,
  whatever the configuration says today; `change.invalid-approval` for `approval:` with any other
  value, on a status other than `review`, or on an open change. An item closed this way is not
  `done-without-approval`.
- `covener status` does not count a change in review as yours with the gate off, tells the agents to
  archive it, marks the item *closed without approval* under Done, and the JSON carries `approval`
  per done item.

### Changed
- The engineer archives right after committing when the gate is off, and never writes
  `approval: off` or `status: approved` itself.
- QA and the reviewer say what fails: a criterion without evidence in a layer it touches, a
  requirement deferred to later, an edit to another open change's code the item does not require.
  `pass with notes` means nothing has to be fixed; with the gate off, what needs a person is
  escalated, never left as a note.
- AGENTS.md rules 3 and 6, the unattended runs paragraph, `.covener/states.yaml`, the
  `implementation.md` template and the README describe the gate.

### Upgrading
```bash
pip install -U covener          # uv: uv tool install --reinstall --refresh "covener[mcp]"
covener init                    # states.yaml and the AGENTS.md block
covener init --update-defaults  # the new prompts and templates, keeping each agent's model
```
Nothing changes until you add `implementation: off` under `approvals:` in `.covener/config.yaml`.

## [0.9.4] - 2026-09-28

After a day of unattended running: nothing was in git, QA and the reviewer ran the same suite, and
every change paid a round of fixes because the engineer tested the happy path only. Prompts only.

### Changed
- Commits are part of the cycle. The engineer commits the change when `implementation.md` goes to
  `review` (code, tests and the three files, one commit named after the change), again after
  rework, and the archive is committed too. Nothing waits for review uncommitted: the reviewer
  reads the commit's diff instead of whole files, and a checkout cannot lose a day's work. An
  unattended run stacks its changes on one branch; a branch and a pull request per change is for
  the flow the human drives.
- QA owns execution: the suite, the reproduction of every failure, the regression test against the
  reverted fix. The reviewer reads design, code, security and compliance, uses QA's table when it
  exists, and makes only the targeted checks its own reading calls for. Same suite twice is the
  same evidence twice, not independence.
- The engineer exercises the adverse paths its design and the item's edge cases name before handing
  over: hostile input, concurrency, a dependency down, a partial failure. QA verifies the evidence;
  it does not discover the failures.

## [0.9.3] - 2026-09-27

Upgrading no longer means re-editing the agents, and the rest of what a second unattended run turned up.

### Added
- `covener init --update-defaults` replaces each agent prompt and each file in `changes/TEMPLATE/`
  with the packaged version, keeping the agent's own front matter: the `model` and `effort` you
  chose survive the upgrade, and git shows what changed in the prompts. Without the flag `init`
  only says which ones differ, and it now compares the prompt body, so a changed model is not a
  customised agent. The change templates get the same notice; they were silently kept before.

### Changed
- AGENTS.md rule 2: code delivered by another open change is edited only where this change's item
  requires it, said in `design.md` and recorded in `implementation.md`; the other change's rework
  keeps waiting for the human. The reviewer treats anything beyond that as unrequested behaviour.
- `tasks.md` holds engineering steps only: asking QA and the reviewer is not a task. The engineers
  kept listing it, and a plan showed 30 of 31 while QA worked.
- QA and the reviewer reread `implementation.md` right before writing and append at the end, since
  0.9.2 lets them run at the same time.

### Fixed
- `{{` no longer marks a file as a template: a skill that documents Django, Jinja or Handlebars
  syntax was reported as unfilled. Only `<!-- TODO` and `TODO:` do.

### Upgrading
```bash
pip install -U covener          # uv: uv tool install --reinstall --refresh "covener[mcp]"
covener init                    # states.yaml and the AGENTS.md block; says what else differs
covener init --update-defaults  # take the packaged prompts and templates, keeping your models
```
Then add `approvals:` to `.covener/config.yaml` by editing the file (the key must appear once):
```yaml
approvals:
  design: reviewer
  tasks: reviewer
```

## [0.9.2] - 2026-09-27

Prompt and template fixes from an unattended run where a design took twenty minutes to write and
three files repeated the same tests. No change to the checker or the gates.

### Changed
- `design.md` is bounded: approach, flows, interfaces, decisions with their reason, risks; read in
  five minutes. No tests, no lists of files, no line numbers: the tests go in `tasks.md` and the
  evidence in the QA entry. The template, the engineer and the reviewer say so, and a design that
  does the plan's work goes back for that, not for more detail.
- With both gates delegated, the engineer hands `design.md` and `tasks.md` together and the
  reviewer judges them in one pass, each approved in its own front matter.
- QA and the reviewer are independent and can work at the same time; the reviewer reads the QA entry
  when it exists and does not wait for it.
- The reviewer's verification depth follows the risk of the change: a library's source for
  authentication, money and personal data, lighter where a mistake costs little.
- No agent reads the files of other changes, open or archived; what outlived them is in the skills.
  The planner's briefing is the item and its references, not a reading list.
- Unattended runs also stop when as many changes as the human allowed are waiting for them
  ("until three changes wait for me"); AGENTS.md says why stacking unapproved changes costs.
- `covener init` says when an `agents/<name>.md` differs from the definition packaged with the
  installed version, with the two ways to take the new one. Agents are still never overwritten.

### Upgrading from 0.8 or 0.9.0
`pip install -U covener && covener init` refreshes `.covener/states.yaml` and the Covener block in
`AGENTS.md`, and leaves the configuration alone (no `approvals:` means every gate is yours). The
agent definitions are the project's and are not refreshed: for each one you did not customise,
delete it and run `covener init --install-agents`; merge the others by hand from the note `init`
prints.

## [0.9.1] - 2026-09-27

Prompt fixes from a first unattended run, where the chain broke at the design. No CLI change.

### Changed
- A change delivers its item whole: every acceptance criterion, in every layer it touches, and the
  plan has as many steps as that takes (AGENTS.md rule 3, engineer, reviewer). A design that
  leaves a layer for later is incomplete.
- `design.md` carries no open questions. Engineering decisions are the engineer's to take and
  write, with the reason; what it assumed and could not confirm goes under `## Decisions` in
  `implementation.md`, which the human reads when approving the implementation. The engineer's
  recap ends with what to look at first, not with what the human must decide.
- The reviewer sends back a design with a question in it instead of escalating it, and escalates
  only when the architecture skill is still the template, after two rounds without agreement, or
  when the item itself contradicts another item or a cited source.
- The planner never skips an item: it takes the first of the ordered backlog, and an item too big
  for one change goes to the product agent instead of being sliced. It keeps going while a change
  waits for the human's review of its implementation; before, any open change stopped it.
- An engineer facing a layer skill that is still the template follows the existing code and
  records the convention it assumed, and asks the human only when they are in the conversation.
- AGENTS.md gains a short *Unattended runs* paragraph: routine decisions are the agents' and are
  recorded, the implementation is the only human gate when both others are delegated, and the run
  stops on an escalation, two failed verdicts on one change, or an empty backlog. The README says
  what "run the backlog unattended" then means.

## [0.9.0] - 2026-09-27

You can hand the design gate, the plan gate or both to the reviewer and read only the result. The
implementation is always yours.

### Added
- `approvals:` in `.covener/config.yaml`: `design` and `tasks`, each `human` (the default, also when
  absent) or `reviewer`. `init` writes both gates as `human` in a new configuration and never
  touches an existing one. `reviewer` on a gate while the reviewer role is `off` is a configuration error.
- `approved-by:` in the front matter of `design.md` and `tasks.md`: the reviewer signs
  `approved-by: reviewer` when it approves a delegated gate; a person approving a delegated gate
  writes `approved-by: human`. A gate that is yours carries no signature.
- Checks: `change.approval-not-delegated` (signed by the reviewer on a gate the configuration keeps
  for you), `change.approver-missing` (a delegated gate approved with no signature),
  `change.invalid-approver` and `change.approver-on-draft`. Archived changes are only checked for a
  valid value, since the configuration may have changed since.
- `covener status` counts only your gates in *Pending human review*, tells the reviewer what to
  approve on a delegated gate, prints `design approved by reviewer` and `tasks approved by
  reviewer`, and the JSON carries `approvers` per change.

### Changed
- The reviewer is the team's architect and most senior engineer: its identity says so, it is
  invoked for designs and plans as well as finished changes, and a section tells it how to approve a
  delegated gate (which checks apply before there is code, the bar for a design, when to escalate:
  the architecture skill still a template, two rounds without agreement, a decision that is the
  product's or yours). The only status it ever sets is `approved` on a delegated gate.
- The engineer hands a delegated design or plan to the reviewer instead of stopping for you, and
  records what changed after the reviewer's or your objections under `## Decisions` when the reason
  matters later.
- The planner is no longer described as optional: it is who you ask what is most important now, and
  the agent that runs the backlog unattended when the first two gates are delegated.
- Default models: Opus for the engineer and QA, Fable for product, planner and reviewer.
- The AGENTS.md block, `.covener/states.yaml` and the `design.md` and `tasks.md` templates describe
  the delegated gate.

## [0.8.1] - 2026-09-23

### Fixed
- `covener init` refreshes `.covener/states.yaml` when the packaged one changed, so upgrading the
  package upgrades the state model the agents read. It is Covener's file, not the project's; the
  configuration, the agents and the vision are still never overwritten.
- `covener init` says so when `changes/TEMPLATE/` still holds `change.md` or `work.md` from 0.7.

## [0.8.0] - 2026-09-23

The change cycle now follows what OpenSpec, Spec Kit and Kiro settled on, and every human approval is
a status in the file being approved, the way a spec is approved.

### Changed
- A change is three files, each with its own `status` in front matter: `design.md` (how;
  `draft | approved`; optional), `tasks.md` (the items it covers and the plan, one checkbox per step;
  `draft | approved`) and `implementation.md` (what happened; `in-progress | review | approved`).
  `change.md` and `work.md` are gone: the items and the checklist moved to `tasks.md`, the agents'
  entries (summary, decisions, QA, review, rework) to `implementation.md`, and `opened`, `closed`,
  `title` and the change's own `status` were redundant with the folder, the archive date and the
  three files.
- Three gates in order, design before tasks and tasks before code, all crossed the same way: the
  engineer writes the file and stops, you edit it, ask for changes in the conversation and set
  `status: approved`. `## Feedback` entries and `Approved: Yes | No` no longer exist; feedback is
  incorporated in the file, and rework after review is a task you add under `## Rework` in
  `tasks.md`, which reopens the change until it is ticked.
- The state of a change is derived from the three files and never stored: `not_started`,
  `awaiting_design`, `awaiting_tasks`, `in_progress`, `in_review`, `approved`, `done`.
  *Pending human review* counts the three gates.
- `covener change start` creates only `tasks.md`, as a draft listing the items; the engineer adds
  `design.md` from `changes/TEMPLATE/` when the change needs one. `--title` is gone.
- `covener change archive` refuses unless `implementation.md` is `approved` and every task is
  ticked, and no longer writes a `closed` date: the archive folder carries it.
- New checks: `change.tasks-before-design`, `change.implementation-before-tasks`,
  `change.archived-without-approval`, one `invalid-<file>-status` per file, and a warning when an
  approved implementation still has open tasks. `change.no-work-log`, `change.review-without-work`,
  `change.done-without-approval`, `change.archived-open`, `change.invalid-status` and
  `change.duplicate-name` are gone with the files they checked.
- `status` prints `tasks 5/6` and `design approved` instead of `checklist 5/6` and `design`; the
  JSON carries `tasks`, `design` and `implementation` per change instead of `status`, `checklist`
  and `design`.
- The engineer prompt states that the plan is the engineer's to write (the planner only chooses the
  item, and there is no architect role: `skills/architecture` is what an architect would carry);
  QA and the reviewer record their verdicts in `implementation.md`; the AGENTS.md block,
  `.covener/states.yaml` and the templates carry the new cycle.

### Migrating a repository from 0.7
For each change, open or archived: create `tasks.md` with a front matter holding `status: approved`
and the `items:` list copied from `change.md`, and move the checklist from `work.md` under it;
rename `work.md` to `implementation.md` and give it a front matter with `status: approved` for an
archived change, `in-progress` or `review` for an open one; give `design.md` a front matter with
`status: approved`; delete `change.md`. Without `tasks.md` a change is not read, and an archived
change without its `items:` leaves the specs it closed as `done` with no approving change, which is
an error. Delete `changes/TEMPLATE/change.md` and `changes/TEMPLATE/work.md`; `init` adds the new
templates next to them but never removes files.

## [0.7.0] - 2026-09-21

### Added
- The design is a human gate. The engineer writes `design.md`, logs a `## Design` entry in the
  change's work log and stops; `covener status` reports the change as `awaiting design`, counts it
  in *Pending human review* and points at the file to read. You extend the design, reject it with
  `Approved: No`, or approve it with `Approved: Yes`, and only then is code written.
- `## Design` is a work-log entry kind of its own, next to `## Feedback` and the agents' entries.
- `skills/architecture/SKILL.md` ships as a third starter skill: the shape of the system, its
  boundaries, patterns, data ownership and the decisions every change must respect. `design.md`
  describes one change; this file is what outlives it. The engineer reads it before designing, the
  reviewer judges the design against it, and a decision that constrains future changes is added to
  it in the same change.
- The QA and Review verdicts are read by the checker. `Verdict: pass | pass with notes | fail` in
  `## QA` and `## Review` shows up in `covener status` next to the change, and a change in `review`
  whose latest verdict is `fail` is an error (`change.review-with-failing-verdict`): you are never
  asked to approve work an agent failed, and the agents are told to fix it first.

### Changed
- An `Approved: Yes` on a change that is still `open` approves the design, not the work: only a
  change in `review` (or already archived) counts as approved. This also closes a loophole, since
  `covener change archive` used to accept an approval written before the change ever reached review.
- `covener change archive` says which of the two approvals is missing instead of reporting a generic
  one.
- The engineer prompt, the AGENTS.md block, `.covener/states.yaml` and the `work.md` and `design.md`
  templates carry the gate; a change too small for a design skips it and says so, and a human who
  wants no design review for a change (an unattended run) says so and the `## Design` entry records it.
- QA and the reviewer treat a spec that was already `done` as its delta: they diff it against the
  last archived change that touched it, so editing one line of a living spec is reviewed as one line.

## [0.6.0] - 2026-09-21

### Added
- `covener init` runs a preflight check and refuses, writing nothing, when one of its directories
  already belongs to something else (a `specs/` of OpenAPI files, a `tasks/` of scripts, a
  `changes/` holding a changelog). The message names every clashing path and what was found.
- `covener init --adopt` shares those directories instead: your files stay, Covener's are added.
- Content already in Covener's shape is adopted without asking: your `agents/*.md` with `name` and
  `description`, your `specs/*.md` with `title` and `status`, your `skills/<name>/SKILL.md`.
- A repository that already has `.covener/config.yaml` is never blocked, so re-running `init` is
  still idempotent.

## [0.5.0] - 2026-09-21

### Changed
- Agents and skills are linked one entry at a time instead of by linking the whole directory.
  Claude Code documents a skill entry that is a symlink to a directory elsewhere as supported, while
  a symlinked skills directory is undocumented and has open discovery bugs. `covener init` replaces
  the directory links created by 0.4.0 and reports it.
- Skills now reach every harness through two locations: `.claude/skills/` (Claude Code, and Copilot)
  and `.agents/skills/` (Cursor, Codex, Copilot). The redundant `.cursor/skills/` is gone, since
  Cursor reads `.agents/skills/` natively.
- Existing tool directories keep their own agents and skills; Covener only adds its own links.

## [0.4.0] - 2026-09-21

### Added
- Skills: `skills/<name>/SKILL.md` in the Agent Skills open standard, linked into `.claude/skills`
  (Claude Code), `.cursor/skills` (Cursor) and `.agents/skills` (portable), the same way agents are.
- `frontend` and `backend` starter skills with the sections that matter and a done checklist.
  `covener status` lists the skills, marks the ones still in template form and says to fill them in.
- `status` reports broken skills: missing SKILL.md, missing name or description, a name that does not
  match its folder, an invalid name, a description over 1024 characters.
- The engineer reads the skill for the layer it touches, QA takes test expectations from it, and the
  reviewer proposes a line for it when a convention is broken twice.

### Fixed
- Two agent descriptions contained a colon, which broke their own YAML front matter and made the IDE
  ignore the file. A test now validates the front matter of every packaged agent and skill.

## [0.3.0] - 2026-09-21

### Added
- Changes as the unit of work: `changes/<name>/` with `change.md` (status and the items it touches),
  `design.md` (how it will be built, archived with the change) and `work.md` (checklist, summaries,
  decisions, QA, review, human feedback). Finished changes go to `changes/archive/YYYY-MM-DD-<name>/`.
- `covener change start <name> --spec|--bug|--task <id>` scaffolds a change and refuses an item that
  does not exist, is not ready, or is already in another open change.
- `covener change archive <name>` refuses unless the work log ends with a human `Approved: Yes`, then
  marks the change and its items done and files it by date. The approval rule is now executed, not
  only reported.

### Removed
- Sprints. Work goes item by item; the archive of changes is the history.
- The planner is now optional: it picks the next item from the backlog and starts the change, and does
  nothing once a change is open.

### Changed
- `covener status` lists open changes with their state, checklist progress and design, and the items
  each one touches.
- Agent prompts rewritten for the change flow: the engineer writes the design before the code, and no
  agent writes `## Feedback` or closes a change.

## [0.2.0] - 2026-09-14

### Added
- Domains: the first folder under `specs/` is the spec's domain (`specs/billing/refunds.md`).
  `covener status` counts specs per domain, and `--domain <name>` (also on the MCP `status` tool)
  shows only that domain: its specs, the bugs and tasks that name them, its sprints and next actions.
- `spec:` field on bugs and tasks links them to a spec and its domain; `status` warns when it names a
  spec that does not exist.
- Product reads the whole domain before writing a spec; the reviewer checks changes against sibling specs.

### Removed
- The `epic` field. Grouping is by domain folder; ordering is by `priority`. Existing `epic:` lines are
  ignored.

## [0.1.2] - 2026-09-14

### Changed
- README: clearer team review section, explicit limits of the approval rule, no unverifiable claims.

## [0.1.1] - 2026-09-14

### Changed
- README rewritten around governance, with a regulated example (bank account closure under GDPR and
  EU anti-money-laundering retention rules), and a section on team review: review the work log and the
  reviewer's findings instead of every generated line, including the reviewer agent in CI.
- `covener status` shows "checklist n/m" for work log progress.

### Fixed
- Citation graph recognises English references such as "Article 40 of Directive (EU) 2015/849".
- Link tests pass on Windows (symlinks or junctions).

## [0.1.0] - 2026-09-12

### Added
- Project Knowledge (`covener knowledge build | ask | serve`): sources in `knowledge/` converted to
  page-anchored Markdown, `INDEX.md`, a deterministic citation graph (`CITATIONS.md`), and the optional
  Knowledge Oracle (LightRAG graph + vectors, Claude + Voyage) served as one MCP tool, `search_knowledge`,
  returning answer, relations and evidence. `references:` field on specs and bugs, validated by `status`.
- `covener serve`: one local MCP server exposing `status`, `search_knowledge` and `list_knowledge_sources`
  to Claude Code, Cursor and any MCP client; registered by `init` when the `mcp` extra is installed.
- `covener init` (`--tools`, `--dry-run`, `--install-agents`): the Covener structure, the default
  team, `AGENTS.md` integration that never overwrites, `CLAUDE.md` import, and `.claude/agents` /
  `.cursor/agents` as links to `agents/` (junctions or copies where symlinks are unavailable).
- `covener status` (`--json`, `--verbose`, `--strict`): derived backlog by priority, open
  sprints with work states and task progress, done list, consistency errors that protect human
  approval, and what to do next.
- Five-agent default team (product, planner, engineer, qa, reviewer), one Markdown file each.
- One file per spec, bug or task; living specs (editing a done spec reopens it); sprints with one work
  log per item (checklist, entries, human feedback); bugs first in the backlog, then priority; hotfix as
  a one-bug sprint; closed sprints archived by date.
