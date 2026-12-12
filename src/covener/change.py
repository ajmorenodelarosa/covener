"""``covener change``: start a change, and archive it once you have approved the implementation.

Deterministic file operations with the rules enforced, not merely reported:
``start`` refuses an item that is not ready, is blocked or is already in an open change, here or in
another worktree of the repository, and ``archive``
refuses a change whose ``implementation.md`` you did not set to ``approved``, or with an open task.
``close`` is ``archive`` plus the commits done by hand around it, staging the change's own paths only.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

from .config import Config
from .init import read_resource
from .repo import (
    ARCHIVE_DIR,
    ARCHIVED_NAME_RE,
    IMPLEMENTATION_FILE,
    TASKS_FILE,
    Change,
    ItemKey,
    Repository,
    is_git_repo,
    load_repository,
)
from .worktrees import checkouts

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RESERVED_CHANGE_NAMES: frozenset[str] = frozenset({ARCHIVE_DIR, "template"})
COMMIT_THE_ARCHIVE = "Commit the archive."  # the one step `archive` leaves to you, and `close` takes


class ChangeError(ValueError):
    """Raised when a change cannot be started, archived or closed."""


@dataclass
class ChangeReport:
    action: str
    name: str
    created: list[str] = field(default_factory=list)
    moved: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    touched: list[str] = field(default_factory=list)  # every path the action wrote, moved or removed

    def render(self) -> str:
        lines = [f"Change {self.name}: {self.action}"]
        lines += [f"  + {path}" for path in self.created]
        lines += [f"  > {path}" for path in self.moved]
        lines += [f"  ~ {path}" for path in self.updated]
        lines += [f"  - {note}" for note in self.notes]
        return "\n".join(lines)


def _items_from(specs: list[str], bugs: list[str], tasks: list[str]) -> list[ItemKey]:
    return [("spec", i) for i in specs] + [("bug", i) for i in bugs] + [("task", i) for i in tasks]


def start(
    root: Path,
    config: Config,
    name: str,
    specs: list[str] | None = None,
    bugs: list[str] | None = None,
    tasks: list[str] | None = None,
) -> ChangeReport:
    """Create ``changes/<name>/tasks.md`` (a draft listing the given items) and nothing else."""
    if not NAME_RE.match(name) or name in RESERVED_CHANGE_NAMES:
        raise ChangeError(f"{name!r} is not a valid change name: lowercase words separated by hyphens")
    wanted = _items_from(specs or [], bugs or [], tasks or [])
    if not wanted:
        raise ChangeError("a change needs at least one item: --spec, --bug or --task")

    directory = root / config.paths["changes"] / name
    if directory.exists():
        raise ChangeError(f"{directory.relative_to(root).as_posix()} already exists")

    repo = load_repository(root, config)
    by_key = repo.item_by_key
    for key in wanted:
        kind, item_id = key
        item = by_key.get(key)
        if item is None:
            raise ChangeError(f"{kind} {item_id!r} does not exist ({config.paths[f'{kind}s']}/{item_id}.md)")
        if not item.ready:
            raise ChangeError(
                f"{item.path} is {item.status!r}; a change only takes {kind}s that are "
                f"{'approved' if kind == 'spec' else 'open'}"
            )
        open_change = next((c for c in repo.changes_of(key, open_only=True)), None)
        if open_change is not None:
            raise ChangeError(f"{kind} {item_id} is already in the open change {open_change.name!r}")
        reasons = repo.blockers(item)
        if reasons:
            raise ChangeError(f"{kind} {item_id} is blocked and no change takes it yet: {'; '.join(reasons)}")
    # Another worktree of this repository may hold the item in a change this checkout cannot see yet.
    # A change already archived here is that checkout being behind, not the item being taken.
    archived_here = {m.group("name") for c in repo.changes if c.archived and (m := ARCHIVED_NAME_RE.match(c.name))}
    for checkout in checkouts(root, config):
        for other in [] if checkout.current else checkout.changes:
            taken = next((key for key in wanted if key in other.items), None)
            if taken is not None and other.name not in archived_here:
                raise ChangeError(
                    f"{taken[0]} {taken[1]} is already in the open change {other.name!r} in another worktree: "
                    f"{checkout.root} [{checkout.branch or 'detached'}]"
                )

    report = ChangeReport(action="started", name=name)
    directory.mkdir(parents=True)
    item_lines = "\n".join(f"  - {kind}: {item_id}" for kind, item_id in wanted)
    tasks_md = read_resource("templates/tasks.md").replace("items: []", f"items:\n{item_lines}")
    (directory / TASKS_FILE).write_text(tasks_md, encoding="utf-8")
    report.created.append(f"{directory.relative_to(root).as_posix()}/{TASKS_FILE}")
    report.notes.append(
        "Engineer: write design.md if the change needs one (changes/TEMPLATE/design.md) and stop; once the "
        "human sets it approved, write the tasks and stop again. No code before tasks.md is approved."
    )
    return report


def _uncommitted(root: Path, change: Change) -> list[str]:
    """Tracked files with uncommitted changes anywhere, and anything uncommitted in the change folder."""
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=root,
            capture_output=True,
            encoding="utf-8",  # git speaks utf-8; the platform locale (cp1252 on Windows) does not
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ChangeError(f"could not ask git whether the change is committed: {exc}") from exc
    dirty: list[str] = []
    for line in result.stdout.splitlines():
        path = line[3:].strip().strip('"')
        if not line.startswith("??") or path.startswith(f"{change.path}/") or path == change.path:
            dirty.append(path)
    return dirty


def _open_change(repo: Repository, name: str) -> Change:
    """The open change of that name, with a record to judge; otherwise say what is there instead."""
    change = next((c for c in repo.changes if c.name == name and not c.archived), None)
    if change is None:
        archived = next(
            (c for c in repo.changes if c.archived and (c.name == name or c.name.endswith(f"-{name}"))), None
        )
        if archived is not None:
            raise ChangeError(f"change {name!r} is already archived in {archived.path}")
        raise ChangeError(f"change {name!r} does not exist")
    if change.implementation is None:
        raise ChangeError(
            f"{change.path} has no {IMPLEMENTATION_FILE} (state: {change.state.replace('_', ' ')}); "
            "nothing is archived without your approval of the implementation"
        )
    return change


def archive(root: Path, config: Config, name: str, when: str = "") -> ChangeReport:
    """Mark the change's items done and move it to ``changes/archive/<date>-<name>/``.

    Refuses unless ``implementation.md`` is ``approved`` by the human, and while a task is open. With
    ``approvals: {implementation: off}`` there is no approval: a change in ``review`` closes when every
    task is ticked, the design and the plan are approved, QA and the reviewer pass and the change is
    committed, and ``implementation.md`` records ``approval: off``.
    """
    repo = load_repository(root, config)
    change = _open_change(repo, name)
    gate_off = config.approvals["implementation"] == "off"
    by_rule = gate_off and not change.approved
    if by_rule:
        problems = change.closing_rule_problems()
        if problems:
            raise ChangeError(
                f"change {name} cannot close without approval (approvals.implementation is off): " + "; ".join(problems)
            )
    elif not change.approved:
        raise ChangeError(
            f"{change.implementation_file} is {change.implementation!r}, not 'approved' "
            f"(state: {change.state.replace('_', ' ')}); nothing is archived without your approval"
        )
    for where, status in ((change.design_file, change.design), (change.tasks_file, change.tasks)):
        if status is not None and status != "approved":
            raise ChangeError(
                f"{where} is {status!r}, not 'approved': the implementation was approved over a draft; "
                "approve the file or fix it before archiving"
            )
    if change.open_tasks:
        raise ChangeError(
            f"{change.tasks_file} still has {change.open_tasks} open task(s); tick or remove them before archiving"
        )

    if by_rule and is_git_repo(root):
        dirty = _uncommitted(root, change)
        if dirty:
            shown = ", ".join(dirty[:5]) + (f" and {len(dirty) - 5} more" if len(dirty) > 5 else "")
            raise ChangeError(
                f"change {name} cannot close without approval while work is uncommitted: {shown}. "
                "Commit the change first; with no approval, the commit is what the record points at."
            )

    report = ChangeReport(action="archived", name=name)
    stamp = when or date.today().isoformat()
    source = root / change.path
    target = root / config.paths["changes"] / ARCHIVE_DIR / f"{stamp}-{name}"
    if target.exists():
        raise ChangeError(f"{target.relative_to(root).as_posix()} already exists")

    if by_rule:
        record = root / change.implementation_file
        text = record.read_text(encoding="utf-8")
        stamped = re.sub(r"^(status:.*)$", r"\1\napproval: off", text, count=1, flags=re.MULTILINE)
        record.write_text(stamped, encoding="utf-8")
        report.updated.append(f"{change.implementation_file} (approval: off)")
        report.notes += [
            "Closed without approval: approvals.implementation is off, and QA and the reviewer passed.",
            COMMIT_THE_ARCHIVE,
        ]

    for kind, item_id in change.items:
        item = repo.item_by_key.get((kind, item_id))
        if item is None:
            report.notes.append(f"{kind} {item_id} no longer exists; left alone")
            continue
        path = root / item.path
        item_text = path.read_text(encoding="utf-8")
        updated = re.sub(r"^status:.*$", "status: done", item_text, count=1, flags=re.MULTILINE)
        if updated != item_text:
            path.write_text(updated, encoding="utf-8")
            report.updated.append(f"{item.path} (status: done)")
            report.touched.append(item.path)

    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))
    report.moved.append(f"{change.path} -> {target.relative_to(root).as_posix()}")
    report.touched += [change.path, target.relative_to(root).as_posix()]
    return report


def _git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", check=True)
    except OSError as exc:
        raise ChangeError(f"could not run git: {exc}") from exc
    except subprocess.CalledProcessError as exc:
        raise ChangeError(f"git {args[0]} failed: {(exc.stderr or exc.stdout or '').strip()}") from exc
    return result.stdout


def _commit(root: Path, message: str, paths: list[str]) -> str:
    """Commit exactly these paths, whatever else is staged or modified, and say which commit it was."""
    # A folder that moved away is named only when git knew it: a pathspec that matches nothing is fatal.
    paths = [path for path in paths if (root / path).exists() or _git(root, "ls-files", "--", path)]
    _git(root, "add", "--", *paths)
    _git(root, "commit", "-q", "-m", message, "--", *paths)
    return f"Committed {_git(root, 'rev-parse', '--short', 'HEAD').strip()} {message!r}"


def close(root: Path, config: Config, name: str, when: str = "") -> ChangeReport:
    """``archive`` and the commits around it, in one command; the rules are ``archive``'s.

    With ``approvals: {implementation: off}``: check the closing rule, set ``implementation.md`` to
    ``review`` when it is still in progress, commit the change's folder, archive, commit the archive.
    With the gate on: refuse unless the human approved, then archive and commit. Only the change's
    own paths are ever staged (its folder, the archive folder, the items it marked done), and
    nothing here sets ``approved``.
    """
    if not is_git_repo(root):
        raise ChangeError(
            f"`change close` commits, and {root} is not the root of a git repository; "
            "use `covener change archive` and commit by hand"
        )
    change = _open_change(load_repository(root, config), name)
    notes: list[str] = []
    if config.approvals["implementation"] == "off" and not change.approved:
        in_progress = change.implementation == "in-progress"
        # The rule as it will stand once the record is in review: nothing is written before it holds.
        problems = (replace(change, implementation="review") if in_progress else change).closing_rule_problems()
        if problems:
            raise ChangeError(
                f"change {name} cannot close without approval (approvals.implementation is off): " + "; ".join(problems)
            )
        dirty = _uncommitted(root, change)
        outside = [path for path in dirty if path != change.path and not path.startswith(f"{change.path}/")]
        if outside:
            shown = ", ".join(outside[:5]) + (f" and {len(outside) - 5} more" if len(outside) > 5 else "")
            raise ChangeError(
                f"change {name} cannot close while work outside its folder is uncommitted: {shown}. "
                "Commit the change's code first: `change close` stages only the change's own files."
            )
        if in_progress:
            record = root / change.implementation_file
            text = record.read_text(encoding="utf-8")
            record.write_text(
                re.sub(r"^status:.*$", "status: review", text, count=1, flags=re.MULTILINE), encoding="utf-8"
            )
        if in_progress or dirty:
            notes.append(_commit(root, f"{name}: review", [change.path]))
    report = archive(root, config, name, when)
    report.action = "closed"
    try:
        notes.append(_commit(root, f"{name}: archive", report.touched))
    except ChangeError as exc:
        raise ChangeError(
            f"change {name} is archived but the archive is not committed: {exc}. "
            f"Commit these paths by hand: {', '.join(report.touched)}"
        ) from exc
    report.notes = [note for note in report.notes if note != COMMIT_THE_ARCHIVE] + notes
    return report
