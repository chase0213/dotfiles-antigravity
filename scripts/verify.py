#!/usr/bin/env python3
"""Validate the tracked Antigravity plugin configuration without third-party packages."""

from pathlib import Path
import json
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugin"
ALLOWED_MANIFEST_KEYS = {
    "name",
    "displayName",
    "version",
    "description",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}
KNOWN_TOOLS = {
    "read_file",
    "edit_file",
    "write_file",
    "run_command",
    "manage_task",
    "search_web",
}
WRITE_TOOLS = {"edit_file", "write_file"}
WRITE_AGENTS = {"implementer", "test-writer"}
RESERVED_AGENT_NAMES = {"self", "browser", "research", "deepagent", "review-agent"}
MAX_RULE_BYTES = 24_000
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def parse_frontmatter(path: Path) -> tuple[dict[str, object], str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---(?:\n(.*)|\Z)", text, flags=re.DOTALL)
    if not match:
        fail(f"{path.relative_to(ROOT)}: missing or invalid YAML frontmatter")
    raw_meta = match.group(1)
    body = (match.group(2) or "").strip()

    fields: dict[str, object] = {}
    lines = raw_meta.splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip() or line.lstrip().startswith("#"):
            idx += 1
            continue
        if ":" not in line or line[0].isspace():
            fail(f"{path.relative_to(ROOT)}: malformed frontmatter line: {line!r}")
        key, raw_value = line.split(":", 1)
        key = key.strip()
        value = raw_value.strip()

        if value in {">", ">-", "|", "|-"}:
            block_lines: list[str] = []
            idx += 1
            while idx < len(lines) and (lines[idx].startswith(" ") or lines[idx] == ""):
                block_lines.append(lines[idx].strip())
                idx += 1
            joiner = " " if value.startswith(">") else "\n"
            fields[key] = joiner.join(part for part in block_lines if part).strip()
            continue

        if value == "":
            items: list[str] = []
            idx += 1
            while idx < len(lines) and re.match(r"^\s*-\s+", lines[idx]):
                items.append(re.sub(r"^\s*-\s+", "", lines[idx]).strip().strip("\"'"))
                idx += 1
            fields[key] = items
            continue

        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            fields[key] = (
                [item.strip().strip("\"'") for item in inner.split(",") if item.strip()]
                if inner
                else []
            )
        elif value in {"true", "false"}:
            fields[key] = value == "true"
        else:
            fields[key] = value.strip("\"'")
        idx += 1

    return fields, body


def validate_manifest() -> str:
    manifest_path = PLUGIN_DIR / "plugin.json"
    if not manifest_path.is_file():
        fail("plugin/plugin.json: file is missing")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"plugin/plugin.json: invalid JSON ({exc})")

    if not isinstance(manifest, dict):
        fail("plugin/plugin.json: top-level value must be an object")

    unknown = sorted(set(manifest) - ALLOWED_MANIFEST_KEYS)
    if unknown:
        fail(f"plugin/plugin.json: unsupported top-level keys: {', '.join(unknown)}")

    name = manifest.get("name")
    if not isinstance(name, str) or not KEBAB_RE.match(name):
        fail("plugin/plugin.json: name must be lowercase kebab-case")

    description = manifest.get("description")
    if not isinstance(description, str) or not description.strip():
        fail("plugin/plugin.json: non-empty description is required")

    prompts = manifest.get("suggestedPrompts")
    if prompts is not None:
        if not isinstance(prompts, list) or not all(
            isinstance(item, str) and item.strip() for item in prompts
        ):
            fail("plugin/plugin.json: suggestedPrompts must be a list of non-empty strings")
        if len(prompts) > 3:
            fail("plugin/plugin.json: suggestedPrompts supports at most 3 items")

    return name


def validate_rules() -> None:
    rules_path = PLUGIN_DIR / "rules" / "AGENTS.md"
    if not rules_path.is_file():
        fail("plugin/rules/AGENTS.md: file is missing")
    raw_bytes = rules_path.read_bytes()
    if not raw_bytes.strip():
        fail("plugin/rules/AGENTS.md: file is empty")
    if len(raw_bytes) > MAX_RULE_BYTES:
        fail(
            f"plugin/rules/AGENTS.md: size {len(raw_bytes)} exceeds Antigravity's {MAX_RULE_BYTES}-byte cap"
        )
    text = raw_bytes.decode("utf-8")
    if text.startswith("---\n"):
        fail("plugin/rules/AGENTS.md: plugin AGENTS.md must not include YAML frontmatter")


def validate_agents() -> set[str]:
    agent_paths = sorted((PLUGIN_DIR / "agents").glob("*.md"))
    if not agent_paths:
        fail("plugin/agents/: no custom agents found")

    agent_names: set[str] = set()
    for path in agent_paths:
        fields, body = parse_frontmatter(path)
        name = fields.get("name")
        description = fields.get("description")
        if not isinstance(name, str) or not KEBAB_RE.match(name):
            fail(f"{path.relative_to(ROOT)}: name must be lowercase kebab-case")
        if name != path.stem:
            fail(f"{path.relative_to(ROOT)}: name must match filename stem")
        if name in RESERVED_AGENT_NAMES:
            fail(f"{path.relative_to(ROOT)}: name collides with built-in agent {name!r}")
        if name in agent_names:
            fail(f"{path.relative_to(ROOT)}: duplicate agent name {name!r}")
        agent_names.add(name)

        if not isinstance(description, str) or not description.strip():
            fail(f"{path.relative_to(ROOT)}: non-empty description is required")

        if fields.get("subagent") is not True or fields.get("mainAgent") is not False:
            fail(f"{path.relative_to(ROOT)}: specialist agents must set subagent: true and mainAgent: false")

        if "model" in fields:
            fail(f"{path.relative_to(ROOT)}: omit model so subagents inherit the active session model")

        tools = fields.get("tools")
        if not isinstance(tools, list) or not tools:
            fail(f"{path.relative_to(ROOT)}: explicit non-empty tools list is required")
        invalid_tools = sorted(set(tools) - KNOWN_TOOLS)
        if invalid_tools:
            fail(f"{path.relative_to(ROOT)}: unknown tools: {', '.join(invalid_tools)}")

        has_write = bool(set(tools) & WRITE_TOOLS)
        if name in WRITE_AGENTS and not has_write:
            fail(f"{path.relative_to(ROOT)}: write agent must include edit_file/write_file")
        if name not in WRITE_AGENTS and has_write:
            fail(f"{path.relative_to(ROOT)}: read-only reviewer must not include edit_file/write_file")

        if not body:
            fail(f"{path.relative_to(ROOT)}: system prompt body is empty")

    return agent_names


def validate_skills() -> set[str]:
    skill_paths = sorted((PLUGIN_DIR / "skills").glob("*/SKILL.md"))
    if not skill_paths:
        fail("plugin/skills/: no skills found")

    skill_names: set[str] = set()
    for path in skill_paths:
        fields, body = parse_frontmatter(path)
        name = fields.get("name")
        description = fields.get("description")
        if not isinstance(name, str) or not KEBAB_RE.match(name):
            fail(f"{path.relative_to(ROOT)}: name must be lowercase kebab-case")
        if name != path.parent.name:
            fail(f"{path.relative_to(ROOT)}: name must match skill directory name")
        if name in skill_names:
            fail(f"{path.relative_to(ROOT)}: duplicate skill name {name!r}")
        skill_names.add(name)

        if not isinstance(description, str) or not description.strip():
            fail(f"{path.relative_to(ROOT)}: non-empty description is required")
        if not body:
            fail(f"{path.relative_to(ROOT)}: skill body is empty")

    return skill_names


def main() -> None:
    plugin_name = validate_manifest()
    validate_rules()
    agent_names = validate_agents()
    skill_names = validate_skills()
    print(
        f"Antigravity plugin '{plugin_name}' is structurally valid "
        f"({len(agent_names)} agents, {len(skill_names)} skills)."
    )


if __name__ == "__main__":
    main()
