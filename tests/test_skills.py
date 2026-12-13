"""Skills: the Agent Skills open standard, one folder per skill, linked where each harness reads it."""

from __future__ import annotations

from pathlib import Path

import yaml

from conftest import links_to, write
from covener import config
from covener.init import STARTER_SKILLS, initialize
from covener.status import compute, render_text
from covener.validate import PLACEHOLDER_MARKERS

RESOURCES = Path(__file__).resolve().parents[1] / "src" / "covener" / "resources"


def front_matter(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8").split("---")[1])


def test_the_packaged_agents_and_skills_are_valid_for_every_harness() -> None:
    """A colon in a description silently breaks the YAML and the harness ignores the file."""
    files = sorted(RESOURCES.glob("agents/*.md")) + sorted(RESOURCES.glob("skills/*/SKILL.md"))
    assert [path.stem if path.name != "SKILL.md" else path.parent.name for path in files] == [
        "engineer",
        "planner",
        "product",
        "qa",
        "reviewer",
        "architecture",
        "backend",
        "frontend",
        "verification",
    ]
    for path in files:
        meta = front_matter(path)
        assert meta.get("name") and meta.get("description"), path
        assert len(meta["description"]) <= 1024, path
        assert meta["name"] == meta["name"].lower().replace(" ", "-"), path
        if path.name == "SKILL.md":
            assert meta["name"] == path.parent.name, path
    # The engineer and QA check their work by running it, as the project's verification skill says.
    for role in ("engineer", "qa"):
        assert "verification" in front_matter(RESOURCES / "agents" / f"{role}.md")["skills"]


def test_skills_are_linked_where_each_harness_reads_them(repo: Path) -> None:
    for name in STARTER_SKILLS:
        assert (repo / "skills" / name / "SKILL.md").is_file()
    # Claude Code reads .claude/skills; Cursor, Codex and Copilot read the portable .agents/skills.
    for directory in (".claude/skills", ".agents/skills"):
        assert (repo / directory).is_dir() and not (repo / directory).is_symlink(), directory
        for name in STARTER_SKILLS:
            assert links_to(repo / directory / name, repo / "skills" / name), f"{directory}/{name}"
    assert not (repo / ".cursor" / "skills").exists()  # Cursor reads .agents/skills natively
    # One copy to edit: the change is visible through every link. A new skill is linked on the next run.
    write(repo, "skills/frontend/SKILL.md", "---\nname: frontend\ndescription: ours\n---\nUse tokens.\n")
    assert "Use tokens." in (repo / ".claude" / "skills" / "frontend" / "SKILL.md").read_text(encoding="utf-8")
    write(repo, "skills/api-design/SKILL.md", "---\nname: api-design\ndescription: ours\n---\nREST.\n")
    report = initialize(repo)
    assert ".agents/skills/api-design" in report.created
    assert (repo / ".claude" / "skills" / "api-design" / "SKILL.md").is_file()
    # A skill the team deleted stays deleted unless it is asked for again.
    (repo / "skills" / "backend" / "SKILL.md").unlink()
    (repo / "skills" / "backend").rmdir()
    assert any("skills/backend/SKILL.md is missing" in note for note in initialize(repo).notes)
    assert "skills/backend/SKILL.md" in initialize(repo, install_agents=True).created


def test_status_flags_the_template_and_the_broken_skills(repo: Path) -> None:
    _, report, snapshot = compute(repo, config.load(repo))
    assert snapshot.skills == [{"name": name, "template": True} for name in sorted(STARTER_SKILLS)]
    assert (
        "Skills: architecture (template), backend (template), frontend (template), verification (template)"
        in render_text(snapshot).splitlines()
    )
    assert "Fill in skills/frontend/SKILL.md with this project's conventions" in report.actions
    # Filled in: no warning, no action left.
    for name in STARTER_SKILLS:
        write(repo, f"skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: ours\n---\nOur rules.\n")
    _, report, snapshot = compute(repo, config.load(repo))
    assert snapshot.skills == [{"name": name, "template": False} for name in sorted(STARTER_SKILLS)]
    assert not [issue for issue in report.issues if issue.code.startswith("skill")]
    # What the standard requires: a name matching the folder, lowercase, with a description and a file.
    write(repo, "skills/frontend/SKILL.md", "---\nname: front-end\ndescription: ours\n---\nx\n")
    write(repo, "skills/backend/SKILL.md", "---\nname: backend\n---\nno description\n")
    write(repo, "skills/shouty/SKILL.md", "---\nname: Shouty\ndescription: ours\n---\nx\n")
    (repo / "skills" / "empty").mkdir()
    _, report, _ = compute(repo, config.load(repo))
    codes = {issue.code for issue in report.issues}
    assert {"skill.name-mismatch", "skill.incomplete", "skill.no-file", "skill.invalid-name"} <= codes
    # A skill file past the byte budget is one an agent may read only in part: a warning, with a budget you set.
    assert "skill.too-long" not in codes
    # Bytes, not text: written as text on Windows, every line would gain a carriage return.
    (repo / "skills/architecture/reference").mkdir(parents=True, exist_ok=True)
    (repo / "skills/architecture/reference/decisions.md").write_bytes(b"- a decision\n" * 2500)
    long = [issue for issue in compute(repo, config.load(repo))[1].warnings if issue.code == "skill.too-long"]
    assert [issue.path for issue in long] == ["skills/architecture/reference/decisions.md"]
    assert "32,500 bytes, over the budget of 30,000" in long[0].message and "split the file" in long[0].message
    budget = config.Config()
    for limit, flagged in ((40_000, set()), (0, set()), (100, {"skills/architecture/reference/decisions.md"})):
        budget.skill_bytes = limit
        write(repo, ".covener/config.yaml", budget.render())
        found = {i.path for i in compute(repo, config.load(repo))[1].warnings if i.code == "skill.too-long"}
        assert found == flagged, limit


def test_a_skill_that_documents_a_template_language_is_not_a_template() -> None:
    """`{{ variable }}` is Django, Jinja and Handlebars; only our own markers mean 'fill me in'."""
    assert "{{" not in PLACEHOLDER_MARKERS and "<!-- TODO" in PLACEHOLDER_MARKERS
