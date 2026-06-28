from app.modules.catalog import service
from app.modules.catalog.models import DroneModel


class _FakeSession:
    def __init__(self, rows: list | None = None) -> None:
        self._rows = rows or []

    async def execute(self, _stmt):
        rows = self._rows

        class _Result:
            def scalars(self_inner):
                class _Scalars:
                    def all(self_s):
                        return rows

                return _Scalars()

        return _Result()

    async def get(self, _model, code):
        for row in self._rows:
            if row.code == code:
                return row
        return None


# Список моделей
async def test_list_models() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=True)])
    out = await service.list_models(session)
    assert len(out) == 1
    assert out[0].code == "orlan-10"


# Модель по коду
async def test_get_model() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=True)])
    assert (await service.get_model(session, "orlan-10")).code == "orlan-10"
    assert await service.get_model(session, "mavic-3") is None


# Поддерживается активная
async def test_is_supported_active() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=True)])
    assert await service.is_supported(session, "orlan-10") is True


# Неизвестная не поддерживается
async def test_is_supported_unknown() -> None:
    session = _FakeSession(rows=[])
    assert await service.is_supported(session, "mavic-3") is False


# Неактивная не поддерживается
async def test_is_supported_inactive() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=False)])
    assert await service.is_supported(session, "orlan-10") is False
