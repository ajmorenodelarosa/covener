"""Deterministic checks over a loaded :class:`~covener.repo.Repository`.

No model is involved. Errors protect traceability and human authority and fail
``covener status --strict``. Warnings are hygiene. Actions are what to do next.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import states
from .config import APPROVERS, Config
from .repo import (
    APPROVED_BY_KEY,
    BLOCKED_BY_KEY,
    SIZES,
    SKILL_FILE,
    SKILL_NAME_RE,
    WAITS_ON_KEY,
    Change,
    ItemKey,
    Repository,
    parse_item_ref,
)
from .roles import ROLE_KEYS

# What the shipped templates leave to fill in. Not `{{`: a skill that documents Django or Jinja is not a template.
PLACEHOLDER_MARKERS: tuple[str, ...] = ("<!-- TODO", "TODO:")


@dataclass(frozen=True)
class Issue:
    level: str  # "error" | "warning"
    code: str
    path: str
    message: str


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)
    # The items each action is about, so a domain view keeps only its own next steps.
    action_items: dict[str, list[ItemKey]] = field(default_factory=dict)

    def error(self, code: str, path: str, message: str) -> None:
        self.issues.append(Issue("error", code, path, message))

    def warning(self, code: str, path: str, message: str) -> None:
        self.issues.append(Issue("warning", code, path, message))

    def act(self, text: str, *items: ItemKey) -> None:
        self.actions.append(text)
        if items:
            self.action_items.setdefault(text, []).extend(items)

    @property
    def errors(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.level == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.level == "warning"]

    def count(self, *codes: str) -> int:
        wanted = set(codes)
        return sum(1 for issue in self.issues if issue.code in wanted)


def _check_vision(repo: Repository, report: Report) -> None:
    if not repo.vision_exists:
        report.error("vision.missing", repo.vision_path, "product vision file is missing")
    elif not repo.vision_text.strip():
        report.error("vision.empty", repo.vision_path, "product vision is empty")
    elif any(marker in repo.vision_text for marker in PLACEHOLDER_MARKERS):
        report.warning("vision.placeholder", repo.vision_path, "vision still contains template placeholders")
        report.actions.append(f"Fill in {repo.vision_path}")


def _check_agents(repo: Repository, report: Report) -> None:
    by_name = {agent.name for agent in repo.agents if agent.name}
    for agent in repo.agents:
        if not agent.name or not agent.description:
            report.error("agent.incomplete", agent.path, "agent definition needs 'name' and 'description'")
        elif not agent.body.strip():
            report.error("agent.empty", agent.path, "agent definition has an empty body (system prompt)")
    for role in ROLE_KEYS:
        name = repo.config.agents[role]
        if name is not None and name not in by_name:
            report.error(
                "agent.missing",
                f"{repo.config.paths['agents']}/{name}.md",
                f"config maps role '{role}' to agent '{name}' but no such definition exists",
            )


def _check_skills(repo: Repository, report: Report) -> None:
    """Skills follow the Agent Skills open standard: name matching the folder, and a description.
    A file an agent must read whole stays within the byte budget."""
    for skill in repo.skills:
        if not skill.has_skill_file:
            report.warning("skill.no-file", skill.path, "skill folder has no SKILL.md; agents will not see it")
            continue
        budget = repo.config.skill_bytes
        for path, size in skill.sizes.items():
            if budget and size > budget:
                fix = "move detail into reference/" if path == f"{skill.path}/{SKILL_FILE}" else "split the file"
                report.warning(
                    "skill.too-long",
                    path,
                    f"{size:,} bytes, over the budget of {budget:,} (skills.max-bytes in .covener/config.yaml): "
                    f"{fix}, or delete what a check already enforces",
                )
        if not skill.name or not skill.description:
            report.error("skill.incomplete", skill.path, "SKILL.md needs 'name' and 'description' in its front matter")
            continue
        if skill.name != skill.folder:
            report.error(
                "skill.name-mismatch", skill.path, f"name {skill.name!r} must match the folder {skill.folder!r}"
            )
        if not SKILL_NAME_RE.match(skill.name):
            report.error("skill.invalid-name", skill.path, "name must be lowercase letters, numbers and hyphens")
        if len(skill.description) > 1024:
            report.error("skill.long-description", skill.path, "description must be at most 1024 characters")
        if any(marker in skill.body for marker in PLACEHOLDER_MARKERS):
            report.warning(
                "skill.placeholder", skill.path, "skill is still the template; fill in this project's conventions"
            )
            report.act(f"Fill in {skill.path} with this project's conventions")


def _check_items(repo: Repository, report: Report) -> None:
    for item in repo.items:
        allowed = states.ITEM_STATES[item.kind]
        if item.status not in allowed:
            report.error(
                f"{item.kind}.invalid-status",
                item.path,
                f"status {item.status or 'missing'!r} is not one of {', '.join(allowed)}",
            )
            continue
        if item.kind == "spec" and item.status == "draft":
            report.act(f"Review and approve {item.path} (draft)", item.key)
        if item.ready and any(marker in item.body for marker in PLACEHOLDER_MARKERS):
            report.warning(f"{item.kind}.placeholder", item.path, f"{item.kind} still contains template placeholders")
        if item.spec and ("spec", item.spec) not in repo.item_by_key:
            report.warning(f"{item.kind}.unknown-spec", item.path, f"spec {item.spec!r} does not exist")
        for reference in item.references:
            target = reference.split("#", 1)[0]
            if "/" in target and not target.startswith(("http://", "https://")) and not (repo.root / target).is_file():
                report.warning(
                    f"{item.kind}.reference-missing",
                    item.path,
                    f"references {reference!r} but that file does not exist",
                )
        open_changes = repo.changes_of(item.key, open_only=True)
        if len(open_changes) > 1:
            report.error(
                f"{item.kind}.in-several-changes",
                item.path,
                "listed in more than one open change: " + ", ".join(c.name for c in open_changes),
            )
        if item.status == "done" and not any(c.completed for c in repo.changes_of(item.key)):
            report.error(
                f"{item.kind}.done-without-approval",
                item.path,
                f"{item.kind} is 'done' but no change has an approved implementation for it, "
                "or closed it with the implementation gate off",
            )
        if item.ready and not open_changes and item.kind == "bug" and not repo.blockers(item):
            report.act(f"Start a change for bug {item.id}: covener change start <name> --bug {item.id}", item.key)


def _check_blockers(repo: Repository, report: Report) -> None:
    """``blocked-by`` names items of this repository and never closes a loop; a done item is history."""
    by_key = repo.item_by_key
    waiting: dict[ItemKey, list[ItemKey]] = {}  # item -> the items it waits for, none of them done
    for item in repo.items:
        if item.status == "done":
            continue
        if item.size and item.size not in SIZES:
            report.warning(f"{item.kind}.invalid-size", item.path, f"size {item.size!r} is not {', '.join(SIZES)}")
        for reference in item.blocked_by:
            key = parse_item_ref(reference, repo.config.paths)
            if key is None or key not in by_key:
                report.error(
                    f"{item.kind}.unknown-blocker",
                    item.path,
                    f"{BLOCKED_BY_KEY} {reference!r} is not a spec, bug or task of this repository "
                    f"(`task x`, `spec a/b`, `bug y`; an external cause goes in {WAITS_ON_KEY})",
                )
            elif by_key[key].status != "done" and key not in waiting.setdefault(item.key, []):
                waiting[item.key].append(key)

    seen: set[ItemKey] = set()

    def visit(key: ItemKey, path: list[ItemKey]) -> None:
        if key in path:
            loop = path[path.index(key) :]
            first = by_key[min(loop)]
            chain = " -> ".join(by_key[k].label for k in [*loop, key])
            report.error(
                f"{first.kind}.blocked-by-cycle",
                first.path,
                f"{BLOCKED_BY_KEY} closes a loop, so none of these can ever start: {chain}",
            )
            return
        if key in seen:
            return
        seen.add(key)
        for blocker in waiting.get(key, []):
            visit(blocker, [*path, key])

    for key in sorted(waiting):
        visit(key, [])


def _check_change_statuses(change: Change, report: Report) -> bool:
    """Each file of a change carries a status from the model; False when one does not."""
    checks = (
        (change.tasks_file, change.tasks, states.TASKS_STATES, "tasks"),
        (change.design_file, change.design, states.DESIGN_STATES, "design"),
        (change.implementation_file, change.implementation, states.IMPLEMENTATION_STATES, "implementation"),
    )
    valid = True
    for where, status, allowed, label in checks:
        if status is not None and status not in allowed:
            report.error(
                f"change.invalid-{label}-status",
                where,
                f"status {status or 'missing'!r} is not one of {', '.join(allowed)}",
            )
            valid = False
    return valid


def _check_approvers(change: Change, config: Config, report: Report) -> None:
    """A delegated gate says who signed it; a gate that is yours carries no agent's signature."""
    gates = (
        ("design", change.design_file, change.design, change.design_approver),
        ("tasks", change.tasks_file, change.tasks, change.tasks_approver),
    )
    for gate, where, status, approver in gates:
        if status is None:
            continue
        filename = where.rsplit("/", 1)[1]
        if approver and approver not in APPROVERS:
            report.error(
                "change.invalid-approver", where, f"{APPROVED_BY_KEY} {approver!r} is not one of {', '.join(APPROVERS)}"
            )
            continue
        if approver and status != "approved":
            report.error("change.approver-on-draft", where, f"{APPROVED_BY_KEY} is set while status is {status!r}")
            continue
        if change.archived:
            continue  # history: the configuration may have changed since
        expected = config.approvals[gate]
        if approver == "reviewer" and expected != "reviewer":
            report.error(
                "change.approval-not-delegated",
                where,
                f"{filename} is approved by the reviewer but approvals.{gate} is 'human' in .covener/config.yaml",
            )
        elif status == "approved" and expected == "reviewer" and not approver:
            report.error(
                "change.approver-missing",
                where,
                f"approvals.{gate} is 'reviewer': say who approved ({APPROVED_BY_KEY}: reviewer, or human)",
            )


def _gate_action(change: Change, config: Config, gate: str, report: Report) -> None:
    """What to do next at a design or tasks gate: yours, or the reviewer's when delegated."""
    where = change.design_file if gate == "design" else change.tasks_file
    what = "design" if gate == "design" else "tasks"
    if config.approvals[gate] == "reviewer":
        report.act(
            f"Reviewer: approve the {what} of change {change.name} (status: approved, {APPROVED_BY_KEY}: reviewer "
            f"in {where}) or ask the engineer for changes",
            *change.items,
        )
    else:
        report.act(f"Review the {what} of change {change.name}: set status: approved in {where}", *change.items)


def _check_approval_key(change: Change, report: Report) -> bool:
    """``approval: off`` is written by ``change archive`` on a change in review, and nowhere else."""
    if not change.approval:
        return True
    where = change.implementation_file
    if change.approval != "off":
        report.error("change.invalid-approval", where, f"approval {change.approval!r} can only be 'off'")
        return False
    if change.implementation != "review":
        report.error(
            "change.invalid-approval",
            where,
            f"approval: off marks a change closed with no approval, but status is {change.implementation!r}",
        )
        return False
    if not change.archived:
        report.error(
            "change.invalid-approval",
            where,
            "approval: off is written by `covener change archive` when it closes the change; remove it",
        )
        return False
    return True


def _check_changes(repo: Repository, report: Report) -> None:
    config = repo.config
    for change in repo.changes:
        if not _check_change_statuses(change, report):
            continue
        if not _check_approval_key(change, report):
            continue
        _check_approvers(change, config, report)
        if not change.items:
            report.warning("change.no-items", change.tasks_file, "change lists no spec, bug or task")
        if change.archived:
            # History: only the approval rules apply; items may have moved on since.
            if change.closed_without_approval:
                # Closed with the gate off: the rule is re-checked from the change's own files.
                problems = change.closing_rule_problems()
                if problems:
                    report.error(
                        "change.closed-without-the-rule",
                        change.implementation_file,
                        "closed with approval: off but " + "; ".join(problems),
                    )
                    continue
            drafts = [
                (where, status)
                for where, status in (
                    (change.implementation_file, change.implementation),
                    (change.tasks_file, change.tasks),
                    (change.design_file, change.design),
                )
                if status != "approved"
                and (status is not None or where == change.implementation_file)
                and not (where == change.implementation_file and change.closed_without_approval)
            ]
            if drafts:
                where, status = drafts[0]
                filename = where.rsplit("/", 1)[1]
                report.error(
                    "change.archived-without-approval",
                    where,
                    f"change is in the archive but {filename} is {status or 'missing'!r}, not 'approved'",
                )
                continue
            for key in change.items:
                item = repo.item_by_key.get(key)
                if item is not None and item.status != "done":
                    report.warning(
                        f"{key[0]}.not-done",
                        item.path,
                        f"change {change.name} closed it but status is {item.status!r}",
                    )
            continue
        for key in change.items:
            kind, item_id = key
            item = repo.item_by_key.get(key)
            if item is None:
                report.error("change.unknown-item", change.tasks_file, f"lists unknown {kind} {item_id!r}")
                continue
            if not item.ready and item.status != "done":
                report.error(
                    "change.item-not-ready",
                    change.tasks_file,
                    f"{item.path} is {item.status!r}; a change only takes {states.READY_STATE[kind]} {kind}s",
                )
        # The order of the gates: design before tasks, tasks before code.
        if change.tasks == "approved" and change.design == "draft":
            report.error(
                "change.tasks-before-design",
                change.tasks_file,
                f"tasks are approved while {change.design_file} is still a draft",
            )
        if change.implementation is not None and change.tasks != "approved":
            report.error(
                "change.implementation-before-tasks",
                change.implementation_file,
                f"work started while {change.tasks_file} is still a draft: no code before the tasks are approved",
            )
        failing = [role for role, verdict in change.verdicts.items() if verdict == "fail"]
        if change.implementation == "review" and failing:
            report.error(
                "change.review-with-failing-verdict",
                change.implementation_file,
                f"in review while the latest {' and '.join(failing)} verdict is 'fail'",
            )
            report.act(
                f"Agents: {change.name} is in review with a failing verdict; fix it before asking", *change.items
            )
        if change.approved and change.open_tasks:
            report.warning(
                "change.approved-with-open-tasks",
                change.tasks_file,
                f"implementation approved with {change.open_tasks} open task(s); tick or remove them to archive",
            )
            report.act(
                f"Tick or remove the {change.open_tasks} open task(s) in {change.tasks_file} before archiving "
                f"{change.name}",
                *change.items,
            )
        state = change.state
        if state == "not_started":
            report.act(
                f"Agents: plan change {change.name} in {change.tasks_file} (design.md first if it needs one)",
                *change.items,
            )
        elif state == "awaiting_design":
            _gate_action(change, config, "design", report)
        elif state == "awaiting_tasks":
            _gate_action(change, config, "tasks", report)
        elif state == "in_review" and not failing and config.approvals["implementation"] == "off":
            report.act(
                f"Agents: close change {change.name} with `covener change close {change.name}` "
                "(the implementation gate is off): it archives and commits the archive",
                *change.items,
            )
        elif state == "in_review" and not failing:
            report.act(
                f"Review the implementation of change {change.name}: set status: approved in "
                f"{change.implementation_file}, or add rework tasks to {change.tasks_file}",
                *change.items,
            )
        elif state == "in_progress" and change.implementation == "review":
            report.act(f"Agents: rework {change.name} from the open tasks in {change.tasks_file}", *change.items)
        elif state == "approved" and not change.open_tasks:
            report.act(f"Archive {change.name}: covener change archive {change.name}", *change.items)


def _check_follow_ups(repo: Repository, report: Report) -> None:
    """What a change found and did not fix waits for Product, in the archive too; it never blocks a close."""
    for change in repo.changes:
        for follow_up in change.follow_ups:
            if not follow_up.closed:
                report.act(
                    f"Product: register or drop the follow-up in {change.implementation_file}: "
                    f"{follow_up.kind}: {follow_up.text}",
                    *change.items,
                )
            elif follow_up.target and parse_item_ref(follow_up.target, repo.config.paths) not in repo.item_by_key:
                report.warning(
                    "change.follow-up-unknown-target",
                    change.implementation_file,
                    f"a follow-up is closed with -> {follow_up.target}, which does not exist",
                )
        if not change.archived:
            for line in change.unread_follow_ups:
                report.warning(
                    "change.follow-up-unreadable",
                    change.implementation_file,
                    f"line {line!r} under ## Follow-ups is not `- bug: ...` or `- task: ...`, so it is not counted",
                )


def validate(repo: Repository) -> Report:
    report = Report()
    for problem in repo.problems:
        report.error("parse", problem.path, problem.message)
    _check_vision(repo, report)
    _check_agents(repo, report)
    _check_skills(repo, report)
    _check_items(repo, report)
    _check_blockers(repo, report)
    _check_changes(repo, report)
    _check_follow_ups(repo, report)
    report.actions = list(dict.fromkeys(report.actions))
    return report
