#!/usr/bin/env bash
# Авто-подгрузка ближайшего модульного CLAUDE.md в контекст.
# Срабатывает как PreToolUse на Edit|Write|Read: находит ближайший CLAUDE.md
# вверх по дереву от файла (кроме корневого, он и так всегда загружен) и
# отдаёт его содержимое модели через hookSpecificOutput.additionalContext.
# Дедуп в рамках сессии: каждый модульный CLAUDE.md вливается не больше раза.
set -euo pipefail

input=$(cat)

file_path=$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty')
[ -n "$file_path" ] || exit 0

session_id=$(printf '%s' "$input" | jq -r '.session_id // "nosession"')
root="${CLAUDE_PROJECT_DIR:-$PWD}"
root_md="$root/CLAUDE.md"

case "$file_path" in
  /*) ;;
  *) file_path="$root/$file_path" ;;
esac

# Поиск вверх
dir=$(dirname "$file_path")
prev=""
found=""
while [ -n "$dir" ] && [ "$dir" != "/" ] && [ "$dir" != "$prev" ]; do
  if [ -f "$dir/CLAUDE.md" ] && [ "$dir/CLAUDE.md" != "$root_md" ]; then
    found="$dir/CLAUDE.md"
    break
  fi
  [ "$dir" = "$root" ] && break
  prev="$dir"
  dir=$(dirname "$dir")
done
[ -n "$found" ] || exit 0

# Дедуп сессии
safe_sid=${session_id//[^a-zA-Z0-9_-]/_}
marker="${TMPDIR:-/tmp}/claude-md-injected-${safe_sid}"
if grep -qxF "$found" "$marker" 2>/dev/null; then
  exit 0
fi
printf '%s\n' "$found" >>"$marker"

content=$(cat "$found")
jq -n --arg path "$found" --arg body "$content" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",additionalContext:("Модульный контекст (" + $path + "), автоподгружено хуком — учитывай при работе с этим модулем:\n\n" + $body)}}'
