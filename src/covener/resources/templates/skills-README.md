# Skills

Skills are how this project teaches its agents *its* conventions. Each skill is a folder with a
`SKILL.md` in the [Agent Skills](https://agentskills.io) open standard, so the same file works in
Claude Code, Cursor, Codex, Copilot and other tools. `covener init` puts one link per skill in
`.claude/skills` (Claude Code) and `.agents/skills` (the portable location the others read), so
there is one copy. After adding a skill, run `covener init` once so the links exist.

```
skills/<name>/SKILL.md        required: front matter `name` (matching the folder) and `description`
skills/<name>/reference/…     optional: longer material the agent reads only when needed
skills/<name>/scripts/…       optional: scripts the agent runs instead of writing code
```

Rules that make a skill actually fire:

- The `description` is a routing rule, in the third person: what it does **and** when to use it.
  "This project's frontend conventions ... Use when creating or changing anything a user sees" beats
  "helps with frontend".
- One job per skill. Split rather than cover two workflows in one file.
- Keep `SKILL.md` short (a hundred lines is plenty) and move detail into `reference/`.
  `covener status` warns `skill.too-long` about a skill file over 30,000 bytes (`skills.max-bytes`
  in `.covener/config.yaml`): past that size an agent may read only part of it.
- Write your practice, not best practice. Generic advice is what the model already does.
- Update a skill when a review finds the same problem twice; that is the point of having one.
  When a machine can check the rule, the check is the fix, not another line.

`frontend` and `backend` ship as templates: fill them in, delete what does not apply, and add the
skills your stack needs (`api-design`, `data-migrations`, `mobile`).
