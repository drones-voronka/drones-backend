#!/usr/bin/env bash
# Напоминание об обновлении базы знаний при рассинхроне код ↔ доки.
# Stop: если менялся код, а docs/ и CLAUDE.md — нет, один раз за сессию нудит.
set -euo pipefail

input=$(cat)
sid=$(printf '%s' "$input" | jq -r '.session_id // "nosession"')
safe=${sid//[^a-zA-Z0-9_-]/_}
d=${TMPDIR:-/tmp}
code="$d/cm-code-$safe"
kb="$d/cm-kb-$safe"
seen="$d/cm-reminded-$safe"

# Молчим: кода не трогали / базу знаний уже обновляли / уже напоминали
if [ ! -f "$code" ] || [ -f "$kb" ] || [ -f "$seen" ]; then
  exit 0
fi
touch "$seen"

root="${CLAUDE_PROJECT_DIR:-$PWD}"
mods=$(while IFS= read -r f; do
  dir=$(dirname "$f")
  while [ "$dir" != "/" ] && [ "$dir" != "$root" ]; do
    if [ -f "$dir/CLAUDE.md" ]; then basename "$dir"; break; fi
    dir=$(dirname "$dir")
  done
done <"$code" | sort -u | paste -sd', ' -)

n=$(sort -u "$code" | wc -l | tr -d ' ')
msg="📝 За сессию менялся код ($n файл(ов)"
[ -n "$mods" ] && msg="$msg: $mods"
msg="$msg), но docs/ и модульные CLAUDE.md не обновлялись. Проверь, не нужно ли освежить базу знаний — docs/ и CLAUDE.md затронутых модулей."
jq -n --arg m "$msg" '{systemMessage:$m}'
