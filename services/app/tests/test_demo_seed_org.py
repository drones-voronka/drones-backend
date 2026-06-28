from sqlalchemy.dialects import postgresql

from app.modules.org import service


# Запись statements без БД
class _FakeSession:
    def __init__(self) -> None:
        self.executed: list = []
        self.committed = False

    async def execute(self, stmt) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.committed = True


# Сид вставляет все сущности
async def test_seed_demo_inserts() -> None:
    session = _FakeSession()
    await service.seed_demo(session)
    # 1 орг + 4 чел + 1 команда + 3 членства + 1 парк + 3 позиции + 3 группы + 12 дронов = 28
    assert len(session.executed) == 28
    assert session.committed is True


# Сид идемпотентен (upsert)
async def test_seed_demo_idempotent() -> None:
    session = _FakeSession()
    await service.seed_demo(session)
    compiled = str(session.executed[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled
