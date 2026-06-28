import subprocess
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent
MODULES = ["fleet", "routes", "commands", "catalog", "org", "audit", "media"]


# Запуск alembic
def _alembic(module: str, *cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", "alembic", "-n", module, *cmd],
        cwd=APP_DIR,
        capture_output=True,
        text=True,
    )


# Схема равна модели
@pytest.mark.parametrize("module", MODULES)
def test_migration_matches_model(module: str, postgres_up: None) -> None:
    up = _alembic(module, "upgrade", "head")
    assert up.returncode == 0, up.stdout + up.stderr
    check = _alembic(module, "check")
    assert check.returncode == 0, check.stdout + check.stderr


# Обратимость миграции
@pytest.mark.parametrize("module", MODULES)
def test_migration_round_trip(module: str, postgres_up: None) -> None:
    down = _alembic(module, "downgrade", "base")
    assert down.returncode == 0, down.stdout + down.stderr
    up = _alembic(module, "upgrade", "head")
    assert up.returncode == 0, up.stdout + up.stderr
