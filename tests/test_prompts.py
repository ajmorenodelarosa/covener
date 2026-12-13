"""The shipped prompts keep their load-bearing rules, however much they are pruned.

Each phrase below is a behaviour whose absence would let an agent do something irreversible or get
past a gate. Rewording a prompt is free; dropping one of these is a decision: move the phrase with
the rule, or delete it here on purpose.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RESOURCES = Path(__file__).resolve().parents[1] / "src" / "covener" / "resources"

INVARIANTS: dict[str, tuple[str, ...]] = {
    "framework/instructions.md": (
        "agents never set `status: approved` on any file",
        "except the reviewer on a gate delegated to it, signed `approved-by: reviewer`",
        "the human approves the spec",
        "no code before it is approved",
        "the human approves `implementation.md`",
        "escalates to the human only when",
        "in parallel, independent of each other",
        "`verdict: pass / pass with notes / fail`",
        "`fail` is exactly four things",
        "a defect that predates the change",
        "never blocks",
        "the engineer runs the suite once, over the change's final state",
        "never by a matrix of runs",
        "reread the file right before writing",
        "no secrets",
        "on the items it lists and nothing else",
        "a spec that is approved, in a change or done is not edited",
        "one commit per change at review, one per rework, one for the archive",
        "without evidence from `knowledge/`",
        "never skips one",
        "a `## qa` and a `## review` entry",
        "`implementation.md` to `status: review`",
        "under `## decisions` in `implementation.md`",
    ),
    "agents/engineer.md": (
        "no code until it is approved",
        "the regression test that reproduces it comes first",
        "run the suite once over the final state",
        "for their entries, in parallel",
        "never set `status: approved` or write `approval: off`",
    ),
    "agents/qa.md": (
        "it must fail there and pass with the fix",
        "*evidence runs once*",
        "append a `## qa` entry",
        "you never change application code",
        "never set `status: approved`",
    ),
    "agents/reviewer.md": (
        "no code, no diff, nothing to run",
        "`approved-by: reviewer`",
        "never on a spec or `implementation.md`",
        "you never edit code or tests",
        "never repeat what others ran",
        "append a `## review` entry",
        "you never edit it",
        "without approving",
    ),
    "agents/planner.md": (
        "you never skip one",
        "only the human changes the order",
        "never set `status: approved`",
    ),
    "agents/product.md": (
        "human approval required before modifying specs",
        "as `status: draft`",
        "`status: open` from the start",
        "you never set `status: approved` on a spec",
        "with no evidence, say",
        "`-> bugs/<id>`, `-> tasks/<id>` or `-> dropped: <reason>`",
    ),
}


def normalised(relative: str) -> str:
    return re.sub(r"\s+", " ", (RESOURCES / relative).read_text(encoding="utf-8")).lower()


@pytest.mark.parametrize("relative", sorted(INVARIANTS))
def test_each_prompt_still_states_its_load_bearing_rules(relative: str) -> None:
    text = normalised(relative)
    missing = [phrase for phrase in INVARIANTS[relative] if phrase not in text]
    assert not missing, f"{relative} no longer states: {missing}"


def test_every_shipped_prompt_is_guarded() -> None:
    shipped = {path.relative_to(RESOURCES).as_posix() for path in RESOURCES.glob("agents/*.md")}
    assert shipped | {"framework/instructions.md"} == set(INVARIANTS)
