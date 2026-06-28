#!/usr/bin/env bash
# Учёт правок за сессию: код vs база знаний (docs/ и CLAUDE.md).
# PostToolUse(Write|Edit): помечает, что менялось, в marker-файлы сессии.
set -euo pipefail

input=$(cat)
fp=$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty')
[ -n "$fp" ] || exit 0
sid=$(printf '%s' "$input" | jq -r '.session_id // "nosession"')

root="${CLAUDE_PROJECT_DIR:-$PWD}"
case "$fp" in /*) ;; *) fp="$root/$fp" ;; esac
safe=${sid//[^a-zA-Z0-9_-]/_}
d=${TMPDIR:-/tmp}
base=$(basename "$fp")

# Классификация
kind=""
case "$fp" in
  "$root"/docs/*) kind=kb ;;
esac
[ "$base" = "CLAUDE.md" ] && kind=kb
if [ -z "$kind" ]; then
  case "$fp" in
    "$root"/services/*|"$root"/infra/*|"$root"/docker-compose.yml) kind=code ;;
  esac
fi
[ -n "$kind" ] || exit 0

printf '%s\n' "$fp" >>"$d/cm-$kind-$safe"
exit 0
