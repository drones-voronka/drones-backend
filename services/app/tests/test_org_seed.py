from sqlalchemy.dialects import postgresql

from app.modules.org import service


class _FakeSession:
    def __init__(self) -> None:
        self.executed: list = []
        self.committed = False

    async def execute(self, stmt) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.committed = True


# Шесть демо-организаций
def test_seed_orgs_count() -> None:
    assert len(service.SEED_ORGS) == 6
    keys = {o["license_key"] for o in service.SEED_ORGS}
    assert len(keys) == 6


# Сид вставляет все
async def test_seed_orgs_inserts_all() -> None:
    session = _FakeSession()
    await service.seed_orgs(session)
    assert len(session.executed) == len(service.SEED_ORGS)
    assert session.committed is True


# Сид использует upsert
async def test_seed_orgs_uses_upsert() -> None:
    session = _FakeSession()
    await service.seed_orgs(session)
    compiled = str(session.executed[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled
    assert "DO UPDATE" in compiled
