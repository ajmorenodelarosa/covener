"""``covener status``: a deterministic overview of the repository, ending with what to do next."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import states
from .config import Config
from .repo import ItemKey, Repository, load_changes, load_repository
from .validate import PLACEHOLDER_MARKERS as PLACEHOLDERS
from .validate import Report, validate
from .worktrees import archived_here, checkouts, last_changed


@dataclass
class StatusSnapshot:
    root: str
    vision: str
    specs: dict[str, int]  # status -> count
    domains: dict[str, int]  # spec count per domain folder
    skills: list[dict[str, Any]]  # name, template (still the shipped template)
    bugs: dict[str, int]
    tasks: dict[str, int]
    backlog: list[dict[str, Any]]  # what a change may take now: kind, id, domain, priority, size
    blocked: list[dict[str, Any]]  # the rest of the backlog: the same, plus reasons (why it waits)
    # open changes: name, state, items, tasks, design, implementation, verdicts, approvers (who signed a gate)
    changes: list[dict[str, Any]]
    done: list[dict[str, str]]  # kind, id, change, closed, approval ("human", or "off" when no one approved it)
    follow_ups: list[dict[str, str]]  # open lines under ## Follow-ups, archive included: change, path, kind, text
    pending_human_review: int
    pending_spec_approval: int
    errors: int
    warnings: int
    actions: list[str] = field(default_factory=list)
    issues: list[dict[str, str]] = field(default_factory=list)
    domain: str | None = None  # set when the snapshot is filtered to one domain
    # Only with --worktrees: each checkout (path, branch, current) and its open changes (name, state,
    # items, changed: when its files were last written, also_in: the other checkouts where it is open).
    worktrees: list[dict[str, Any]] | None = None

    def to_dict(self) -> dict[str, Any]:
        asked = {} if self.worktrees is None else {"worktrees": self.worktrees}
        return {
            "root": self.root,
            "domain": self.domain,
            "product": {"vision": self.vision},
            "specs": self.specs,
            "domains": self.domains,
            "skills": self.skills,
            "bugs": self.bugs,
            "tasks": self.tasks,
            "backlog": self.backlog,
            "blocked": self.blocked,
            "changes": self.changes,
            "done": self.done,
            "follow_ups": self.follow_ups,
            "governance": {
                "pending_human_review": self.pending_human_review,
                "pending_spec_approval": self.pending_spec_approval,
                "open_follow_ups": len(self.follow_ups),
                "errors": self.errors,
                "warnings": self.warnings,
            },
            "actions": self.actions,
            "issues": self.issues,
            **asked,
        }


def _counts(repo: Repository, kind: str, keep: Any) -> dict[str, int]:
    allowed = states.ITEM_STATES[kind]
    items = [i for i in repo.of_kind(kind) if keep(i.key)]
    counter = Counter(i.status if i.status in allowed else "invalid" for i in items)
    result = {"total": len(items)}
    result.update({state: counter.get(state, 0) for state in allowed})
    if counter.get("invalid"):
        result["invalid"] = counter["invalid"]
    return result


def build_snapshot(repo: Repository, report: Report, domain: str | None = None) -> StatusSnapshot:
    def keep(key: ItemKey) -> bool:
        return domain is None or repo.domain_of(key) == domain

    vision_state = "OK"
    if not repo.vision_exists:
        vision_state = "MISSING"
    elif not repo.vision_text.strip():
        vision_state = "EMPTY"
    elif report.count("vision.placeholder"):
        vision_state = "TEMPLATE"

    changes: list[dict[str, Any]] = []
    awaiting = 0
    for change in repo.open_changes():
        if domain is not None and change.items and not any(keep(key) for key in change.items):
            continue
        # A change in review with a failing verdict is the agents' to fix, not yours to approve,
        # and a gate delegated to the reviewer is not waiting for you either.
        failing = "fail" in change.verdicts.values()
        approvals = repo.config.approvals
        awaiting += (
            (change.state == "awaiting_design" and approvals["design"] == "human")
            or (change.state == "awaiting_tasks" and approvals["tasks"] == "human")
            or (change.state == "in_review" and not failing and approvals["implementation"] == "human")
        )
        changes.append(
            {
                "name": change.name,
                "state": change.state,
                "items": [f"{kind} {item_id}" for kind, item_id in change.items],
                "tasks": list(change.checklist),
                "design": change.design,
                "implementation": change.implementation,
                "verdicts": change.verdicts,
                "approvers": change.approvers,
            }
        )

    done: list[dict[str, str]] = []
    for item in repo.items:
        if item.status == "done" and keep(item.key):
            closing = [c for c in repo.changes_of(item.key) if c.completed]
            last = closing[-1] if closing else None
            done.append(
                {
                    "kind": item.kind,
                    "id": item.id,
                    "change": last.name if last else "",
                    "closed": last.closed if last else "",
                    "approval": "off" if last and last.closed_without_approval else "human",
                }
            )

    follow_ups = [
        {"change": change.name, "path": change.implementation_file, "kind": follow_up.kind, "text": follow_up.text}
        for change in repo.changes
        if domain is None or not change.items or any(keep(key) for key in change.items)
        for follow_up in change.follow_ups
        if not follow_up.closed
    ]

    backlog: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    for item in repo.backlog():
        if keep(item.key):
            entry = {
                "kind": item.kind,
                "id": item.id,
                "domain": repo.domain_of(item.key),
                "priority": item.priority,
                "size": item.size or None,
            }
            reasons = repo.blockers(item)
            if reasons:
                blocked.append({**entry, "reasons": reasons})
            else:
                backlog.append(entry)

    specs = _counts(repo, "spec", keep)
    return StatusSnapshot(
        root=str(repo.root),
        vision=vision_state,
        specs=specs,
        domains={d: n for d, n in repo.domains().items() if domain is None or d == domain},
        skills=[
            {"name": skill.name or skill.folder, "template": any(m in skill.body for m in PLACEHOLDERS)}
            for skill in repo.skills
        ],
        bugs=_counts(repo, "bug", keep),
        tasks=_counts(repo, "task", keep),
        backlog=backlog,
        blocked=blocked,
        changes=changes,
        done=done,
        follow_ups=follow_ups,
        pending_human_review=awaiting,
        pending_spec_approval=specs.get("draft", 0),
        errors=len(report.errors),
        warnings=len(report.warnings),
        actions=[
            action
            for action in report.actions
            if domain is None
            or not report.action_items.get(action)
            or any(keep(key) for key in report.action_items[action])
        ],
        issues=[{"level": i.level, "code": i.code, "path": i.path, "message": i.message} for i in report.issues],
        domain=domain,
    )


def worktree_view(root: Path, config: Config) -> list[dict[str, Any]]:
    """The open changes of every checkout of this repository, and where the same one is open twice."""
    found = checkouts(root, config)
    here = load_changes(root, config, [])
    for checkout in found:  # a change this checkout already archived is the other one being behind
        if not checkout.current:
            checkout.changes = [
                c for c in checkout.changes if not (c.items and all(archived_here(here, c, key) for key in c.items))
            ]
    return [
        {
            "path": str(checkout.root),
            "branch": checkout.branch,
            "current": checkout.current,
            "changes": [
                {
                    "name": change.name,
                    "state": change.state,
                    "items": [f"{kind} {item_id}" for kind, item_id in change.items],
                    "changed": datetime.fromtimestamp(last_changed(checkout, change), timezone.utc).isoformat(
                        timespec="seconds"
                    ),
                    "also_in": [
                        str(other.root)
                        for other in found
                        if other is not checkout and any(c.name == change.name for c in other.changes)
                    ],
                }
                for change in checkout.changes
            ],
        }
        for checkout in found
    ]


def _ago(moment: str, now: datetime) -> str:
    minutes = int((now - datetime.fromisoformat(moment)).total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} min ago"
    return f"{minutes // 60} h ago" if minutes < 48 * 60 else f"{minutes // (24 * 60)} d ago"


def _worktree_lines(worktrees: list[dict[str, Any]]) -> list[str]:
    lines = ["", "Worktrees"]
    if not worktrees:
        return lines + ["  git lists no checkout here"]
    now = datetime.now(timezone.utc)
    for checkout in worktrees:
        here = " (this checkout)" if checkout["current"] else ""
        lines.append(f"  {checkout['path']} [{checkout['branch'] or 'detached'}]{here}")
        for change in checkout["changes"]:
            also = f"; also open in {', '.join(change['also_in'])}" if change["also_in"] else ""
            state = change["state"].replace("_", " ")
            lines.append(f"    {change['name']}: {state}, changed {_ago(change['changed'], now)}{also}")
        if not checkout["changes"]:
            lines.append("    no open change")
    return lines


def _count_lines(title: str, counts: dict[str, int]) -> list[str]:
    return [title] + [f"  {key.capitalize()}: {value}" for key, value in counts.items()]


def _backlog_entry(entry: dict[str, Any]) -> str:
    size = f", {entry['size']}" if entry["size"] else ""
    return f"{entry['kind']} {entry['id']} (priority {entry['priority']}{size})"


def render_text(snapshot: StatusSnapshot, verbose: bool = False) -> str:
    lines: list[str] = ["Covener" + (f" (domain: {snapshot.domain})" if snapshot.domain else "")]
    lines += ["", "Product", f"  Vision: {snapshot.vision}", ""]
    lines += _count_lines("Specs", snapshot.specs)
    if snapshot.domains:
        lines.append("  Domains: " + ", ".join(f"{d} {n}" for d, n in snapshot.domains.items()))
    for title, counts in (("Bugs", snapshot.bugs), ("Tasks", snapshot.tasks)):
        if counts["total"]:
            lines += [""] + _count_lines(title, counts)
    if snapshot.skills:
        marks = ", ".join(f"{s['name']}{' (template)' if s['template'] else ''}" for s in snapshot.skills)
        lines += ["", f"Skills: {marks}"]
    lines += ["", "Backlog", f"  Items: {len(snapshot.backlog)}"]
    lines += [f"  - {_backlog_entry(entry)}" for entry in snapshot.backlog]
    if snapshot.blocked:
        lines.append(f"  Blocked: {len(snapshot.blocked)}")
        lines += [f"  - {_backlog_entry(entry)}: {'; '.join(entry['reasons'])}" for entry in snapshot.blocked]
    lines += ["", "Changes"]
    if snapshot.changes:
        for change in snapshot.changes:
            done_n, total = change["tasks"]
            progress = f", tasks {done_n}/{total}" if total else ""
            approvers = change["approvers"]
            design = ", design approved" if change["design"] == "approved" else ""
            if design and approvers.get("design") == "reviewer":
                design += " by reviewer"
            plan = ", tasks approved by reviewer" if approvers.get("tasks") == "reviewer" else ""
            verdicts = "".join(f", {role} {verdict}" for role, verdict in change["verdicts"].items())
            lines.append(f"  {change['name']}: {change['state'].replace('_', ' ')}{progress}{design}{plan}{verdicts}")
            for item in change["items"]:
                lines.append(f"    - {item}")
    else:
        lines.append("  Open: none")
    if snapshot.worktrees is not None:
        lines += _worktree_lines(snapshot.worktrees)
    if snapshot.done:
        lines += ["", "Done"]
        for entry in snapshot.done:
            when = f" {entry['closed']}" if entry["closed"] else ""
            where = f"{entry['change']}{when}" if entry["change"] else "no approving change"
            if entry["approval"] == "off":
                where += ", closed without approval"
            lines.append(f"  - {entry['kind']} {entry['id']} ({where})")
    lines += ["", "Governance"]
    lines.append(f"  Pending human review: {snapshot.pending_human_review}")
    lines.append(f"  Pending spec approval: {snapshot.pending_spec_approval}")
    if snapshot.follow_ups:
        lines.append(f"  Open follow-ups: {len(snapshot.follow_ups)}")
    lines.append(f"  Errors: {snapshot.errors}")
    lines.append(f"  Warnings: {snapshot.warnings}")
    if snapshot.actions:
        lines += ["", "Next"] + [f"  * {action}" for action in snapshot.actions]
    shown = [issue for issue in snapshot.issues if verbose or issue["level"] == "error"]
    if shown:
        lines += ["", "Issues"]
        lines += [f"  {i['level'].upper():7} {i['code']:30} {i['path']}: {i['message']}" for i in shown]
        hidden = len(snapshot.issues) - len(shown)
        if hidden:
            lines.append(f"  ({hidden} warning(s) hidden; use --verbose to show them)")
    return "\n".join(lines)


def render_json(snapshot: StatusSnapshot) -> str:
    return json.dumps(snapshot.to_dict(), indent=2)


def compute(
    root: Path, config: Config, domain: str | None = None, worktrees: bool = False
) -> tuple[Repository, Report, StatusSnapshot]:
    repo = load_repository(root, config)
    report = validate(repo)
    snapshot = build_snapshot(repo, report, domain)
    if worktrees:
        snapshot.worktrees = worktree_view(root, config)
    return repo, report, snapshot
