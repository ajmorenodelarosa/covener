"""Load and validate ``.covener/config.yaml``. Deliberately small."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .roles import DEFAULT_AGENT_NAMES, ROLE_KEYS

CONFIG_VERSION = 1
CONFIG_RELATIVE_PATH = Path(".covener") / "config.yaml"
# Claude Code and Cursor both document subagent names as lowercase letters and hyphens.
AGENT_NAME_RE = re.compile(r"^[a-z]+(?:-[a-z]+)*$")
DISABLED_VALUES: frozenset[str] = frozenset({"off", "none", "disabled"})
# The gates and who may cross each. design.md and tasks.md are read by someone before code: the human
# or the reviewer, who signs. implementation.md was already read by QA and the reviewer, so its gate is
# either the human's or `off`: no one approves it, and the change closes when the closing rule holds.
GATES: tuple[str, ...] = ("design", "tasks", "implementation")
GATE_VALUES: dict[str, tuple[str, ...]] = {
    "design": ("human", "reviewer"),
    "tasks": ("human", "reviewer"),
    "implementation": ("human", "off"),
}
APPROVERS: tuple[str, ...] = ("human", "reviewer")  # who may sign `approved-by` on design.md and tasks.md
# `status` warns about a skill file over this size. 30,000 bytes is about 7,500 tokens read on every
# use, and the size past which a harness's shell tool may hand an agent only the first part of a file,
# with no error; the Agent Skills guidance for a SKILL.md is 5,000 tokens, so this marks a file that
# is too long, not one that is merely full.
DEFAULT_SKILL_BYTES = 30_000
SKILL_BYTES_KEY = "max-bytes"

# The fixed Covener layout.
PATHS: dict[str, str] = {
    "vision": "specs/vision.md",
    "specs": "specs",
    "bugs": "bugs",
    "tasks": "tasks",
    "changes": "changes",
    "skills": "skills",
    "agents": "agents",
}


class ConfigError(ValueError):
    """Raised when the configuration is missing or invalid."""


@dataclass
class Config:
    version: int = CONFIG_VERSION
    # role -> agent definition name, or None when the project disabled the role.
    agents: dict[str, str | None] = field(default_factory=lambda: dict(DEFAULT_AGENT_NAMES))
    tools: list[str] = field(default_factory=lambda: ["claude", "cursor"])
    # gate -> "human" (default) or "reviewer": who may set `status: approved` on design.md and tasks.md.
    approvals: dict[str, str] = field(default_factory=lambda: dict.fromkeys(GATES, "human"))
    skill_bytes: int = DEFAULT_SKILL_BYTES  # the byte budget of a skill file; 0 turns the warning off

    @property
    def paths(self) -> dict[str, str]:
        return dict(PATHS)

    def active_agents(self) -> dict[str, str]:
        """Roles that are enabled, mapped to their agent name."""
        return {role: name for role, name in self.agents.items() if name}

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "agents": dict(self.agents),
            "tools": list(self.tools),
            "approvals": dict(self.approvals),
            "skills": {SKILL_BYTES_KEY: self.skill_bytes},
        }

    def render(self) -> str:
        header = (
            "# Covener configuration. This configures the methodology, not your application.\n"
            "# - agents: logical role -> agent definition (agents/<name>.md).\n"
            "#   Two roles may share one agent. Set a role to `off` to disable it.\n"
            "# - tools: IDE integrations linked by `covener init` (claude, cursor)\n"
            "# - approvals: who approves each file of a change. design and tasks: `human` (default)\n"
            "#   or `reviewer`. implementation: `human` (default) or `off`, which closes a change with\n"
            "#   no approval once QA and the reviewer pass; the archive records `approval: off`.\n"
            "# - skills.max-bytes: `covener status` warns `skill.too-long` about any Markdown file of a\n"
            "#   skill (SKILL.md or a reference file) over this many bytes; 0 turns the warning off.\n"
        )
        return header + yaml.safe_dump(self.to_dict(), sort_keys=False)


def _expect_mapping(value: Any, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ConfigError(f"'{label}' must be a mapping")
    return value


def from_dict(data: dict[str, Any]) -> Config:
    config = Config()
    version = data.get("version", CONFIG_VERSION)
    if version != CONFIG_VERSION:
        raise ConfigError(f"unsupported config version {version!r}; expected {CONFIG_VERSION}")

    agents = _expect_mapping(data.get("agents"), "agents")
    for role, name in agents.items():
        if role not in ROLE_KEYS:
            raise ConfigError(f"unknown agent role {role!r}; known roles: {', '.join(ROLE_KEYS)}")
        if name is None or name is False or (isinstance(name, str) and name.lower() in DISABLED_VALUES):
            config.agents[role] = None
            continue
        if not isinstance(name, str) or not AGENT_NAME_RE.match(name):
            raise ConfigError(
                f"agent name for role {role!r} must be lowercase letters and hyphens (or `off` to disable the role)"
            )
        config.agents[role] = name

    tools = data.get("tools", config.tools)
    if not isinstance(tools, list) or not all(isinstance(tool, str) for tool in tools):
        raise ConfigError("'tools' must be a list of strings")
    config.tools = tools

    approvals = _expect_mapping(data.get("approvals"), "approvals")
    for gate, approver in approvals.items():
        if gate not in GATES:
            raise ConfigError(f"unknown approval gate {gate!r}; the gates are {', '.join(GATES)}")
        # YAML reads a bare `off` as false.
        value = "off" if approver is False else approver.strip().lower() if isinstance(approver, str) else approver
        if value not in GATE_VALUES[gate]:
            raise ConfigError(f"approvals.{gate} must be one of {', '.join(GATE_VALUES[gate])}")
        if value == "reviewer" and config.agents.get("reviewer") is None:
            raise ConfigError(f"approvals.{gate} is 'reviewer' but the reviewer role is off")
        config.approvals[gate] = value

    skills = _expect_mapping(data.get("skills"), "skills")
    if set(skills) - {SKILL_BYTES_KEY}:
        raise ConfigError(f"unknown key(s) under 'skills': {', '.join(sorted(set(skills) - {SKILL_BYTES_KEY}))}")
    budget = skills.get(SKILL_BYTES_KEY, DEFAULT_SKILL_BYTES)
    budget = 0 if budget is False else budget  # YAML reads a bare `off` as false
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 0:
        raise ConfigError(f"skills.{SKILL_BYTES_KEY} must be a number of bytes, or 0 to turn the warning off")
    config.skill_bytes = budget

    unknown = set(data) - {"version", "agents", "tools", "approvals", "skills"}
    if unknown:
        raise ConfigError(f"unknown configuration key(s): {', '.join(sorted(unknown))}")
    return config


def load(root: Path) -> Config:
    path = root / CONFIG_RELATIVE_PATH
    if not path.exists():
        raise ConfigError(f"{CONFIG_RELATIVE_PATH} not found; run `covener init` first")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{CONFIG_RELATIVE_PATH}: invalid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{CONFIG_RELATIVE_PATH}: top level must be a mapping")
    return from_dict(data)
