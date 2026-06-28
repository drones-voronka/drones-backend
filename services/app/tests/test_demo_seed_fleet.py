from sqlalchemy.dialects import postgresql

from app.modules.fleet import service


# Запись statements без БД
class _FakeSession:
    def __init__(self) -> None:
        self.executed: list = []
        self.committed = False

    async def execute(self, stmt) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.committed = True


# 12 бортов вставлены
async def test_seed_aircraft_count() -> None:
    session = _FakeSession()
    await service.seed_demo_aircraft(session)
    assert len(session.executed) == 12
    assert session.committed is True
    compiled = str(session.executed[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled
