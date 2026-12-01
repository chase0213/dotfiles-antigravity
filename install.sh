#!/bin/sh
set -eu

usage() {
  printf '%s\n' "Usage: $0 [--force]"
  printf '%s\n' "  --force  back up a conflicting plugin destination before replacing it"
}

force=false
case "$#" in
  0) ;;
  1)
    case "$1" in
      --force) force=true ;;
      -h|--help) usage; exit 0 ;;
      *) usage >&2; exit 2 ;;
    esac
    ;;
  *) usage >&2; exit 2 ;;
esac

repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
plugin_name="dev-workflow"
plugin_source="$repo_dir/plugin"
gemini_dir="$HOME/.gemini"
config_dir="$gemini_dir/config"
plugins_dir="$config_dir/plugins"
plugin_destination="$plugins_dir/$plugin_name"
backup_suffix=".bak.$(date '+%Y%m%d-%H%M%S').$$"
conflicts=0

path_exists() {
  [ -e "$1" ] || [ -L "$1" ]
}

is_current_link() {
  [ -L "$2" ] && [ "$(readlink "$2")" = "$1" ]
}

require_file() {
  if [ ! -f "$1" ] || [ ! -r "$1" ]; then
    printf '%s\n' "Missing or unreadable source file: $1" >&2
    conflicts=$((conflicts + 1))
  fi
}

require_directory() {
  if [ ! -d "$1" ] || [ ! -r "$1" ]; then
    printf '%s\n' "Missing or unreadable source directory: $1" >&2
    conflicts=$((conflicts + 1))
  fi
}

preflight_parent() {
  if path_exists "$1" && [ ! -d "$1" ]; then
    printf '%s\n' "Required parent is not a directory: $1" >&2
    conflicts=$((conflicts + 1))
  fi
}

preflight_parent "$gemini_dir"
preflight_parent "$config_dir"
preflight_parent "$plugins_dir"

require_directory "$plugin_source"
require_file "$plugin_source/plugin.json"
require_file "$plugin_source/rules/AGENTS.md"

agent_count=0
for source_path in "$plugin_source"/agents/*.md; do
  [ -f "$source_path" ] || continue
  agent_count=$((agent_count + 1))
  require_file "$source_path"
done
if [ "$agent_count" -eq 0 ]; then
  printf '%s\n' "No agent definitions found in $plugin_source/agents" >&2
  conflicts=$((conflicts + 1))
fi

skill_count=0
for source_path in "$plugin_source"/skills/*/SKILL.md; do
  [ -f "$source_path" ] || continue
  skill_count=$((skill_count + 1))
  require_file "$source_path"
done
if [ "$skill_count" -eq 0 ]; then
  printf '%s\n' "No skills found in $plugin_source/skills" >&2
  conflicts=$((conflicts + 1))
fi

if ! is_current_link "$plugin_source" "$plugin_destination"; then
  if path_exists "$plugin_destination"; then
    if [ "$force" = false ]; then
      printf '%s\n' "Conflict: $plugin_destination" >&2
      conflicts=$((conflicts + 1))
    elif path_exists "${plugin_destination}${backup_suffix}"; then
      printf '%s\n' "Backup destination already exists: ${plugin_destination}${backup_suffix}" >&2
      conflicts=$((conflicts + 1))
    fi
  fi
fi

if [ "$conflicts" -gt 0 ]; then
  printf '%s\n' "Nothing was changed. Resolve the reported problems; use --force only to back up a conflicting plugin destination." >&2
  exit 1
fi

mkdir -p "$plugins_dir"

if is_current_link "$plugin_source" "$plugin_destination"; then
  printf '%s\n' "Already linked $plugin_destination -> $plugin_source"
else
  backup_path=""
  if path_exists "$plugin_destination"; then
    backup_path="${plugin_destination}${backup_suffix}"
    mv "$plugin_destination" "$backup_path"
    printf '%s\n' "Backed up $plugin_destination -> $backup_path"
  fi

  if ! ln -s "$plugin_source" "$plugin_destination"; then
    if [ -n "$backup_path" ]; then
      mv "$backup_path" "$plugin_destination"
    fi
    exit 1
  fi
  printf '%s\n' "Linked $plugin_destination -> $plugin_source"
fi

printf '%s\n' "Installed Antigravity plugin '$plugin_name' from $repo_dir"
