#!/usr/bin/env bash
set -euo pipefail

modules="fleet routes commands catalog org audit media"

echo "[entrypoint] накат миграций по модулям"
for m in $modules; do
  applied=0
  for attempt in $(seq 1 30); do
    if uv run alembic -n "$m" upgrade head; then
      echo "[entrypoint] $m: миграции применены"
      applied=1
      break
    fi
    echo "[entrypoint] $m: попытка $attempt не удалась, повтор через 2с"
    sleep 2
  done
  if [ "$applied" -ne 1 ]; then
    echo "[entrypoint] $m: миграции не применились" >&2
    exit 1
  fi
done

echo "[entrypoint] старт приложения: $*"
exec "$@"
