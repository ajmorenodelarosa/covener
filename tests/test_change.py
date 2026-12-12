"""covener change: the unit of work, from the backlog to the archive."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from conftest import bug, change, spec, task, write
from covener import change as change_module
from covener import config
from covener.cli import main
from covener.status import compute, render_text


def cfg(root: Path) -> config.Config:
    return config.load(root)


def state(root: Path) -> str:
    return compute(root, cfg(root))[2].changes[0]["state"]


def errors(root: Path) -> set[str]:
    return {issue.code for issue in compute(root, cfg(root))[1].errors}


def actions(root: Path) -> list[str]:
    return compute(root, cfg(root))[1].actions


def test_start_scaffolds_the_change_and_takes_the_item(repo: Path) -> None:
    spec(repo, "billing/refunds")
    report = change_module.start(repo, cfg(repo), "refund-flow", specs=["billing/refunds"])
    assert report.created == ["changes/refund-flow/tasks.md"]  # the design and the record come later
    text = (repo / "changes" / "refund-flow" / "tasks.md").read_text(encoding="utf-8")
    assert text.startswith("---\nstatus: draft\nitems:\n  - spec: billing/refunds\n---\n")
    # The item is taken: it leaves the backlog, so no other agent picks it up.
    _, report_, snapshot = compute(repo, cfg(repo))
    assert snapshot.backlog == [] and snapshot.changes[0]["name"] == "refund-flow"
    assert snapshot.changes[0]["state"] == "not_started" and report_.errors == []
    assert "Agents: plan change refund-flow in changes/refund-flow/tasks.md (design.md first if it needs one)" in (
        report_.actions
    )
    with pytest.raises(change_module.ChangeError, match="already in the open change"):
        change_module.start(repo, cfg(repo), "second", specs=["billing/refunds"])


def test_start_refuses_what_would_break_the_rules(repo: Path) -> None:
    spec(repo, "draft-spec", status="draft")
    bug(repo, "rounding")
    with pytest.raises(change_module.ChangeError, match="does not exist"):
        change_module.start(repo, cfg(repo), "ghost", specs=["nope"])
    with pytest.raises(change_module.ChangeError, match="a change only takes"):
        change_module.start(repo, cfg(repo), "too-early", specs=["draft-spec"])
    with pytest.raises(change_module.ChangeError, match="at least one item"):
        change_module.start(repo, cfg(repo), "empty")
    for name in ("Not A Name", "archive", "template"):  # the archive and template folders are not changes
        with pytest.raises(change_module.ChangeError, match="not a valid change name"):
            change_module.start(repo, cfg(repo), name, bugs=["rounding"])
    # A blocked item is not ready either, and the refusal says what it waits for.
    task(repo, "migrate", **{"blocked-by": "[bug rounding]", "waits-on": "the provider's sandbox"})
    waits = r"blocked and no change takes it yet: waits on the provider's sandbox; blocked by bug rounding \(open\)"
    with pytest.raises(change_module.ChangeError, match=waits):
        change_module.start(repo, cfg(repo), "migrate", tasks=["migrate"])
    change_module.start(repo, cfg(repo), "fix-rounding", bugs=["rounding"])
    with pytest.raises(change_module.ChangeError, match="changes/fix-rounding already exists"):
        change_module.start(repo, cfg(repo), "fix-rounding", bugs=["rounding"])


def test_a_gate_delegated_to_the_reviewer_is_signed_and_is_not_yours(repo: Path) -> None:
    """`approvals:` hands the design and the plan to the reviewer; the implementation stays yours."""
    spec(repo, "privacy/account-closure")
    items = ["spec: privacy/account-closure"]
    plan = "## Tasks\n- [ ] a (AC1)\n"
    delegated = cfg(repo)
    delegated.approvals["design"] = "reviewer"
    write(repo, ".covener/config.yaml", delegated.render())

    # The design waits for the reviewer, not for you; the plan still waits for you.
    change(repo, "account-closure", items=items, tasks="draft", body="", design="draft")
    _, report, snapshot = compute(repo, cfg(repo))
    assert snapshot.changes[0]["state"] == "awaiting_design" and snapshot.pending_human_review == 0
    assert any(a.startswith("Reviewer: approve the design of change account-closure") for a in report.actions)
    change(repo, "account-closure", items=items, tasks="draft", body=plan, design="approved", design_by="reviewer")
    _, report, snapshot = compute(repo, cfg(repo))
    assert snapshot.changes[0]["state"] == "awaiting_tasks" and snapshot.pending_human_review == 1
    assert snapshot.changes[0]["approvers"] == {"design": "reviewer"} and errors(repo) == set()
    assert "design approved by reviewer" in render_text(snapshot)

    # A delegated gate says who approved it: the reviewer, or you.
    change(repo, "account-closure", items=items, tasks="draft", body=plan, design="approved")
    assert errors(repo) == {"change.approver-missing"}
    change(repo, "account-closure", items=items, tasks="draft", body=plan, design="approved", design_by="human")
    assert errors(repo) == set()
    # A gate you kept carries no reviewer signature, and a signature is only valid on an approval.
    signed = dict(items=items, body=plan, design="approved", design_by="reviewer")
    change(repo, "account-closure", tasks="approved", tasks_by="reviewer", **signed)
    assert errors(repo) == {"change.approval-not-delegated"}
    change(repo, "account-closure", tasks="draft", tasks_by="reviewer", **signed)
    assert errors(repo) == {"change.approver-on-draft"}
    change(repo, "account-closure", items=items, tasks="draft", body=plan, design="approved", design_by="architect")
    assert errors(repo) == {"change.invalid-approver"}

    # History is not re-judged against today's configuration: only the value must be valid.
    change(
        repo,
        "2026-09-01-old",
        items=[],
        implementation="approved",
        design="approved",
        design_by="reviewer",
        archived=True,
    )
    delegated.approvals["design"] = "human"
    write(repo, ".covener/config.yaml", delegated.render())
    change(repo, "account-closure", tasks="draft", **signed)
    flagged = {issue.path for issue in compute(repo, cfg(repo))[1].errors}
    assert flagged == {"changes/account-closure/design.md"}


def _git(root: Path, *args: str) -> None:
    identity = ["-c", "user.email=t@example.com", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *identity, *args], cwd=root, check=True, capture_output=True)


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_with_the_implementation_gate_off_the_rule_closes_the_change(repo: Path) -> None:
    """No one approves: QA and the reviewer passed, the change is committed, and the record says so."""
    (repo / ".git").rmdir()
    _git(repo, "init", "-q")
    closing = cfg(repo)
    closing.approvals["implementation"] = "off"
    write(repo, ".covener/config.yaml", closing.render())
    spec(repo, "privacy/account-closure")
    items = ["spec: privacy/account-closure"]
    ticked = "## Tasks\n- [x] a (AC1)\n"

    def build(entries: str) -> None:
        change(
            repo,
            "account-closure",
            items=items,
            body=ticked,
            design="approved",
            implementation="review",
            entries=entries,
        )

    # A failing verdict never closes; passing verdicts make the next step the agents', not yours.
    build("## Summary\nBuilt.\n\n## QA\nVerdict: pass\n\n## Review\nVerdict: fail\n- high: x\n")
    with pytest.raises(change_module.ChangeError, match="latest review verdict is 'fail'"):
        change_module.archive(repo, cfg(repo), "account-closure")
    build("## Summary\nBuilt.\n\n## QA\nVerdict: pass\n\n## Review\nVerdict: pass with notes\n- low: y\n")
    _, report, snapshot = compute(repo, cfg(repo))
    assert snapshot.changes[0]["state"] == "in_review" and snapshot.pending_human_review == 0
    assert any(a.startswith("Agents: close change account-closure") for a in report.actions)

    # Nothing closes uncommitted: with no approval, the commit is what the record points at.
    with pytest.raises(change_module.ChangeError, match="uncommitted"):
        change_module.archive(repo, cfg(repo), "account-closure")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "account-closure")
    (repo / "notes.txt").write_text("untracked and unrelated\n", encoding="utf-8")  # does not block
    closed = change_module.archive(repo, cfg(repo), "account-closure", when="2026-09-28")
    assert "changes/account-closure/implementation.md (approval: off)" in closed.updated
    path = repo / "changes/archive/2026-09-28-account-closure/implementation.md"
    record = path.read_text(encoding="utf-8")
    assert record.startswith("---\nstatus: review\napproval: off\n")
    _, report, snapshot = compute(repo, cfg(repo))
    assert report.errors == [] and snapshot.done[0]["approval"] == "off"
    line = "  - spec privacy/account-closure (2026-09-28-account-closure 2026-09-28, closed without approval)"
    assert line in render_text(snapshot).splitlines()

    # The rule is re-checked from the archive itself, whatever the configuration says later.
    write(repo, ".covener/config.yaml", config.Config().render())
    assert errors(repo) == set()
    path.write_text(record.replace("Verdict: pass with notes", "Verdict: fail"), encoding="utf-8")
    assert errors(repo) == {"change.closed-without-the-rule"}
    # And `approval: off` is only ever written by the archive, on a change in review.
    path.write_text(record.replace("status: review", "status: approved"), encoding="utf-8")
    assert "change.invalid-approval" in errors(repo)


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_close_archives_and_commits_only_the_changes_own_paths(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`change close` is `archive` plus the commits around it: the same rules, and never another file."""
    (repo / ".git").rmdir()
    _git(repo, "init", "-q")
    for key, value in (("user.email", "t@example.com"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git(repo, "config", key, value)
    spec(repo, "privacy/account-closure")
    bug(repo, "rounding")
    write(repo, "app.py", "print('closure')\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")

    def git_out(*args: str) -> list[str]:
        done = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, encoding="utf-8")
        return done.stdout.splitlines()

    # The gate is yours: nothing closes until you approved, and then one commit carries the archive.
    passing = "## Summary\nBuilt.\n\n## QA\nVerdict: pass\n\n## Review\nVerdict: pass\n"
    change(repo, "fix-rounding", items=["bug: rounding"], implementation="review", entries=passing)
    assert main(["-C", str(repo), "change", "close", "fix-rounding"]) == 2
    assert "not 'approved'" in capsys.readouterr().err and git_out("log", "--format=%s") == ["base"]
    change(repo, "fix-rounding", items=["bug: rounding"], implementation="approved", entries=passing)
    # An item file it marks done is committed whole, so an edit of someone else's there is refused first.
    bug(repo, "rounding", priority="low")
    with pytest.raises(
        change_module.ChangeError, match=r"item file it marks done differs from HEAD: bugs/rounding\.md"
    ):
        change_module.close(repo, cfg(repo), "fix-rounding", when="2026-09-28")
    _git(repo, "checkout", "--", "bugs/rounding.md")
    (repo / "changes" / "archive" / "2026-09-28-fix-rounding").mkdir(parents=True)  # archived today already
    with pytest.raises(change_module.ChangeError, match="2026-09-28-fix-rounding already exists"):
        change_module.close(repo, cfg(repo), "fix-rounding", when="2026-09-28")
    (repo / "changes" / "archive" / "2026-09-28-fix-rounding").rmdir()
    assert git_out("log", "--format=%s") == ["base"]
    write(repo, "app.py", "print('someone else is working here')\n")
    _git(repo, "add", "app.py")  # even staged, it is not this change's
    write(repo, "notes.txt", "untracked and unrelated\n")
    report = change_module.close(repo, cfg(repo), "fix-rounding", when="2026-09-28")
    assert report.action == "closed" and any(n.endswith("'fix-rounding: archive'") for n in report.notes)
    assert git_out("show", "--name-only", "--format=%s", "HEAD") == [
        "fix-rounding: archive",
        "",
        "bugs/rounding.md",
        "changes/archive/2026-09-28-fix-rounding/implementation.md",
        "changes/archive/2026-09-28-fix-rounding/tasks.md",
    ]
    assert git_out("status", "--porcelain") == ["M  app.py", "?? notes.txt"]  # left as they were, not committed

    # The gate off: archive's closing rule, the record already in review and committed, then one commit.
    closing = cfg(repo)
    closing.approvals["implementation"] = "off"
    write(repo, ".covener/config.yaml", closing.render())
    items = ["spec: privacy/account-closure"]
    change(repo, "account-closure", items=items, design="approved", implementation="in-progress", entries=passing)
    _git(repo, "commit", "-qam", "account-closure")
    with pytest.raises(change_module.ChangeError, match="implementation.md is 'in-progress', not 'review'"):
        change_module.close(repo, cfg(repo), "account-closure")
    change(repo, "account-closure", items=items, design="approved", implementation="review", entries=passing)
    _git(repo, "add", "changes")
    _git(repo, "commit", "-qm", "account-closure: review")  # the engineer's step
    change_module.close(repo, cfg(repo), "account-closure", when="2026-09-28")
    assert git_out("log", "--format=%s", "-2") == ["account-closure: archive", "account-closure: review"]
    archived = repo / "changes" / "archive" / "2026-09-28-account-closure" / "implementation.md"
    assert archived.read_text(encoding="utf-8").startswith("---\nstatus: review\napproval: off\n")
    assert "status: done" in (repo / "specs" / "privacy" / "account-closure.md").read_text(encoding="utf-8")
    assert git_out("status", "--porcelain") == ["?? notes.txt"]
    assert main(["-C", str(repo), "status", "--strict"]) == 0


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_a_change_open_in_another_worktree_is_seen_from_this_one(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Agents in parallel worktrees cannot see each other's changes/ until a merge; git knows where they are."""
    (repo / ".git").rmdir()
    _git(repo, "init", "-q", "-b", "main")
    spec(repo, "billing/refunds")
    bug(repo, "rounding")
    change(repo, "refund-flow", items=["spec: billing/refunds"], tasks="draft", body="")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    second = tmp_path_factory.mktemp("worktrees") / "second"
    _git(repo, "worktree", "add", "-q", "-b", "second", str(second))

    # The second checkout takes the bug; nothing in this one says so, and `start` still refuses it here.
    change_module.start(second, cfg(second), "fix-rounding", bugs=["rounding"])
    three_hours_ago = time.time() - 3 * 3600
    os.utime(second / "changes" / "fix-rounding" / "tasks.md", (three_hours_ago, three_hours_ago))
    with pytest.raises(
        change_module.ChangeError, match="already in the open change 'fix-rounding' in another worktree"
    ):
        change_module.start(repo, cfg(repo), "fix-rounding-too", bugs=["rounding"])

    # `status --worktrees`: each checkout, its open changes, their age, and the change open in both.
    assert compute(repo, cfg(repo))[2].worktrees is None  # only when asked
    snapshot = compute(repo, cfg(repo), worktrees=True)[2]
    here, there = snapshot.worktrees
    assert (here["branch"], here["current"], there["branch"], there["current"]) == ("main", True, "second", False)
    assert [c["name"] for c in here["changes"]] == ["refund-flow"]
    assert [(c["name"], c["state"]) for c in there["changes"]] == [
        ("fix-rounding", "not_started"),
        ("refund-flow", "not_started"),
    ]
    assert here["changes"][0]["also_in"] == [there["path"]] and there["changes"][0]["also_in"] == []
    text = render_text(snapshot).splitlines()
    assert f"  {there['path']} [second]" in text and f"  {here['path']} [main] (this checkout)" in text
    assert "    fix-rounding: not started, changed 3 h ago" in text
    assert f"    refund-flow: not started, changed just now; also open in {there['path']}" in text

    # A checkout that is merely behind does not hold the item: this one archived that change with it.
    shutil.rmtree(repo / "changes" / "refund-flow")
    change(repo, "2026-09-01-fix-rounding", items=["spec: billing/refunds"], implementation="approved", archived=True)
    with pytest.raises(change_module.ChangeError, match="archive or remove that change there"):
        change_module.start(repo, cfg(repo), "fix-rounding-too", bugs=["rounding"])  # same name, other item
    change(repo, "2026-09-01-refund-flow", items=["spec: billing/refunds"], implementation="approved", archived=True)
    there = compute(repo, cfg(repo), worktrees=True)[2].worktrees[1]
    assert [c["name"] for c in there["changes"]] == ["fix-rounding"]  # refund-flow is archived here
    change_module.start(repo, cfg(repo), "refunds-again", specs=["billing/refunds"])


def test_the_whole_cycle_from_backlog_to_archive(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    spec(repo, "privacy/account-closure", priority="high")
    task(repo, "upgrade-deps")
    items = ["spec: privacy/account-closure", "task: upgrade-deps"]
    assert (
        main(
            ["-C", str(repo), "change", "start", "account-closure"]
            + ["--spec", "privacy/account-closure", "--task", "upgrade-deps"]
        )
        == 0
    )
    assert "+ changes/account-closure/tasks.md" in capsys.readouterr().out
    assert state(repo) == "not_started"

    # The design comes first and stops: yours to read, edit and approve in its own front matter.
    change(repo, "account-closure", items=items, tasks="draft", body="", design="draft")
    _, report, snapshot = compute(repo, cfg(repo))
    assert snapshot.changes[0]["state"] == "awaiting_design" and snapshot.pending_human_review == 1
    assert (
        "Review the design of change account-closure: set status: approved in changes/account-closure/design.md"
        in report.actions
    )

    # Then the plan, approved the same way. Approving the tasks over a draft design is an error.
    plan = "## Tasks\n- [ ] a (AC1)\n- [ ] b (AC2)\n"
    change(repo, "account-closure", items=items, tasks="approved", body=plan, design="draft")
    assert "change.tasks-before-design" in errors(repo)
    change(repo, "account-closure", items=items, tasks="draft", body=plan, design="approved")
    _, report, snapshot = compute(repo, cfg(repo))
    assert snapshot.changes[0]["state"] == "awaiting_tasks" and snapshot.pending_human_review == 1
    assert any(a.startswith("Review the tasks of change account-closure") for a in report.actions)
    with pytest.raises(change_module.ChangeError, match="no implementation.md"):
        change_module.archive(repo, cfg(repo), "account-closure")

    # No code before the tasks are approved: a record that appears too early is an error, and an
    # approval written over a draft plan does not archive either.
    change(repo, "account-closure", items=items, tasks="draft", body=plan, design="approved", implementation="approved")
    assert "change.implementation-before-tasks" in errors(repo)
    with pytest.raises(change_module.ChangeError, match="tasks.md is 'draft', not 'approved'"):
        change_module.archive(repo, cfg(repo), "account-closure")

    def build(body: str, implementation: str, entries: str) -> None:
        change(
            repo,
            "account-closure",
            items=items,
            body=body,
            design="approved",
            implementation=implementation,
            entries=entries,
        )

    build(plan, "in-progress", "## Summary\nStarted.\n")
    assert state(repo) == "in_progress" and errors(repo) == set()

    # A failing verdict cannot reach you as a request for approval: it is an error, and the agents are told.
    ticked = "## Tasks\n- [x] a (AC1)\n- [x] b (AC2)\n"
    build(
        ticked, "review", "## Summary\nBuilt.\n\n## QA\nVerdict: fail\n- AC2 has no test\n\n## Review\nVerdict: pass\n"
    )
    _, report, snapshot = compute(repo, cfg(repo))
    assert {i.code for i in report.errors} == {"change.review-with-failing-verdict"}
    assert snapshot.changes[0]["verdicts"] == {"qa": "fail", "review": "pass"}
    assert snapshot.pending_human_review == 0  # nothing for you until the agents fix it
    assert not any(a.startswith("Review the implementation") for a in report.actions)
    assert any("failing verdict" in a for a in report.actions)

    # QA and review passed; the change waits for the only verdict that closes it.
    # What they found and the change does not fix is a follow-up for Product: it never blocks the close.
    passing = "## Summary\nBuilt.\n\n## QA\nVerdict: pass\n\n## Review\nVerdict: pass\n"
    passing += "\n## Follow-ups\n- bug: exports ignore the time zone — exports/csv.py (review)\n"
    build(ticked, "review", passing)
    _, report, snapshot = compute(repo, cfg(repo))
    assert snapshot.changes[0]["state"] == "in_review" and snapshot.pending_human_review == 1
    assert (
        "Review the implementation of change account-closure: set status: approved in "
        "changes/account-closure/implementation.md, or add rework tasks to changes/account-closure/tasks.md"
    ) in report.actions
    assert main(["-C", str(repo), "change", "archive", "account-closure"]) == 2
    assert "not 'approved'" in capsys.readouterr().err

    # Rework is a task you add; nothing to log, and the change is in review again once it is ticked.
    rework = ticked + "\n## Rework\n- [ ] restrict retained records to compliance\n"
    build(rework, "review", passing)
    assert state(repo) == "in_progress"
    assert any(a.startswith("Agents: rework account-closure") for a in actions(repo))
    build(rework.replace("- [ ]", "- [x]"), "review", passing + "\n## Rework\nRestricted.\n")
    assert state(repo) == "in_review"

    # Your approval is a status in implementation.md; archive still refuses while a task is open.
    build(rework, "approved", passing)
    assert state(repo) == "approved"
    with pytest.raises(change_module.ChangeError, match="1 open task"):
        change_module.archive(repo, cfg(repo), "account-closure")
    assert not any(a.startswith("Archive") for a in actions(repo))
    assert any(a.startswith("Tick or remove the 1 open task") for a in actions(repo))
    build(rework.replace("- [ ]", "- [x]"), "approved", passing)
    assert "Archive account-closure: covener change archive account-closure" in actions(repo)
    report_ = change_module.archive(repo, cfg(repo), "account-closure", when="2026-09-21")
    assert report_.moved == ["changes/account-closure -> changes/archive/2026-09-21-account-closure"]
    archived = repo / "changes" / "archive" / "2026-09-21-account-closure"
    assert (archived / "design.md").is_file() and (archived / "implementation.md").is_file()
    assert "status: done" in (repo / "specs" / "privacy" / "account-closure.md").read_text(encoding="utf-8")
    assert "status: done" in (repo / "tasks" / "upgrade-deps.md").read_text(encoding="utf-8")

    _, report, snapshot = compute(repo, cfg(repo))
    assert report.errors == [] and snapshot.changes == [] and snapshot.specs["done"] == 1
    assert [f["change"] for f in snapshot.follow_ups] == ["2026-09-21-account-closure"]  # still Product's to close
    assert [(e["kind"], e["id"], e["change"], e["closed"]) for e in snapshot.done] == [
        ("spec", "privacy/account-closure", "2026-09-21-account-closure", "2026-09-21"),
        ("task", "upgrade-deps", "2026-09-21-account-closure", "2026-09-21"),
    ]
    with pytest.raises(change_module.ChangeError, match="already archived"):
        change_module.archive(repo, cfg(repo), "account-closure")
