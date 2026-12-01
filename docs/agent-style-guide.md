# Antigravity Custom Agent Style Guide

Conventions for writing specialist subagents and orchestrator skills inside `plugin/` for Antigravity.

## Layout

| Kind | Path |
| --- | --- |
| Plugin manifest | `plugin/plugin.json` |
| Always-on plugin rule | `plugin/rules/AGENTS.md` |
| Specialist subagent | `plugin/agents/<name>.md` |
| On-demand workflow skill | `plugin/skills/<name>/SKILL.md` |

## Agent frontmatter

Every file in `plugin/agents/<name>.md` must include YAML frontmatter:

- `name`: kebab-case identifier matching the filename stem. Avoid collisions with built-in agents (`self`, `browser`, `research`, `deepagent`, `review-agent`) and other installed plugins.
- `description`: concise scope statement plus what the agent does NOT cover. The parent agent uses this to decide when to delegate.
- `subagent: true` and `mainAgent: false`: keeps specialist reviewers and subtask workers scoped as subagents without cluttering the primary agent picker.
- `tools`: always specify explicitly (omitting `tools` falls back to a small read-only default set).
  - Read-only reviewers: `[read_file, run_command, manage_task]` (plus `search_web` only when external lookup such as CVE verification is genuinely part of the lane). Never grant `edit_file` or `write_file`.
  - Implementation / test workers: `[read_file, edit_file, write_file, run_command, manage_task]`.
- `model`: omit by default so the subagent inherits the active session model.

## Reviewer body guidelines

- Keep each reviewer focused on a single lane and under ~60 lines.
- Include explicit **In scope**, **Out of scope**, **Method / Quality bar**, and a concise **Output** template capped at 8 severity-sorted findings (`critical`, `high`, `medium`, `low`).
- Explicitly state `Do not edit files.` because `run_command` is needed for `git diff` / `git status`.
- Reviewers must be parallel-safe and self-contained: do not invoke other reviewers from inside a reviewer.
- For optional reviewers whose trigger did not match the diff, return `PASS` with a one-line `Notes` note; synthesis must treat that as a coverage note rather than proof that the area was reviewed.

## Rule and skill constraints

- `plugin/rules/AGENTS.md` is plain Markdown with **no YAML frontmatter** and must stay well below Antigravity's 24 KB per-file cap (and 20,000-token aggregate rules budget).
- `plugin/skills/<name>/SKILL.md` requires YAML frontmatter with `name` matching the directory name and a clear `description` stating both what the skill does and when to trigger it.
- Keep `plugin/plugin.json` strictly within Antigravity's supported top-level manifest keys (`name`, `displayName`, `version`, `description`, `logo`, `suggestedPrompts`, `author`, `homepage`, `repository`, `disabled`). Unknown keys are silently ignored.
