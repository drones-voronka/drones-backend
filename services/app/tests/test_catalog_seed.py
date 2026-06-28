from sqlalchemy.dialects import postgresql

from app.modules.catalog import service


class _FakeSession:
    def __init__(self) -> None:
        self.executed: list = []
        self.committed = False

    async def execute(self, stmt) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.committed = True


# Сид всех моделей
async def test_seed_models_inserts_all() -> None:
    session = _FakeSession()
    await service.seed_models(session)
    assert len(session.executed) == len(service.SEED_MODELS)
    assert session.committed is True


# Стартовые модели заданы
def test_seed_models_content() -> None:
    codes = {m["code"] for m in service.SEED_MODELS}
    assert codes == {"orlan-10", "zala-421", "supercam-350"}


# Справочные поля заданы
def test_seed_models_have_details() -> None:
    by_code = {m["code"]: m for m in service.SEED_MODELS}
    for code in ("orlan-10", "zala-421", "supercam-350"):
        model = by_code[code]
        assert model["description"]
        assert isinstance(model["modules"], list) and model["modules"]
        assert model["manufacturer"]


# Сид использует upsert
async def test_seed_models_uses_upsert() -> None:
    session = _FakeSession()
    await service.seed_models(session)
    compiled = str(session.executed[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled
    assert "DO UPDATE" in compiled
