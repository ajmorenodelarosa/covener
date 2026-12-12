"""The checkouts of one repository and the changes open in each, read from ``git worktree list``.

Several agents work in parallel in several worktrees; a change opened in one is invisible from the
others until it is merged. Nothing here writes: it reads git's list and each checkout's ``changes/``.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config
from .repo import ARCHIVED_NAME_RE, Change, ItemKey, load_changes


@dataclass
class Checkout:
    root: Path  # where this repository's Covener files are in that worktree
    branch: str  # empty when its HEAD is detached
    current: bool  # the checkout the command runs in
    changes: list[Change] = field(default_factory=list)  # the open ones


def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", check=True)
    except (OSError, subprocess.CalledProcessError):
        return None  # no git, or not a repository: there is nothing to list
    return done.stdout


def checkouts(root: Path, config: Config) -> list[Checkout]:
    """Every checkout of this repository with its open changes; empty when git cannot say."""
    listing = _git(root, "worktree", "list", "--porcelain")
    prefix = _git(root, "rev-parse", "--show-prefix")  # the Covener root may sit below the git root
    if listing is None or prefix is None:
        return []
    found: list[Checkout] = []
    for block in listing.strip().split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        there = Path(fields.get("worktree", "")) / prefix.strip()
        if "worktree" not in fields or "bare" in fields or not there.is_dir():
            continue  # a bare repository has no files; a worktree whose folder is gone waits for `git worktree prune`
        found.append(
            Checkout(
                root=there,
                branch=fields.get("branch", "").removeprefix("refs/heads/"),
                current=there.resolve() == root.resolve(),
                changes=[change for change in load_changes(there, config, []) if not change.archived],
            )
        )
    return found


def last_changed(checkout: Checkout, change: Change) -> float:
    """When a file of the change was last written in that checkout, as a timestamp."""
    folder = checkout.root / change.path
    return max((path.stat().st_mtime for path in folder.rglob("*") if path.is_file()), default=folder.stat().st_mtime)


def archived_here(here: list[Change], other: Change, key: ItemKey) -> bool:
    """This checkout archived a change of that name holding the item: the other checkout is only behind."""
    return any(
        change.archived
        and key in change.items
        and (m := ARCHIVED_NAME_RE.match(change.name)) is not None
        and m["name"] == other.name
        for change in here
    )
