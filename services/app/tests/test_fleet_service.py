import pytest

from app.modules.fleet import service
from app.modules.fleet.models import Aircraft
from app.modules.fleet.schemas import AircraftIn


class _FakeSession:
    def __init__(self) -> None:
        self.added: list = []
        self.committed = False

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj) -> None:
        return None


# Поддерживаемая модель → борт создан
async def test_register_supported_model(monkeypatch) -> None:
    async def _supported(_session, _code):
        return True

    monkeypatch.setattr(service.catalog_service, "is_supported", _supported)
    fleet_session = _FakeSession()
    aircraft = await service.register(
        fleet_session, object(), AircraftIn(name="Борт-1", model="orlan-10")
    )
    assert isinstance(aircraft, Aircraft)
    assert aircraft.model == "orlan-10"
    assert aircraft.name == "Борт-1"
    assert fleet_session.added == [aircraft]
    assert fleet_session.committed is True


# Неподдерживаемая модель → отказ, нет записи
async def test_register_unsupported_model(monkeypatch) -> None:
    async def _unsupported(_session, _code):
        return False

    monkeypatch.setattr(service.catalog_service, "is_supported", _unsupported)
    fleet_session = _FakeSession()
    with pytest.raises(service.UnsupportedModel):
        await service.register(fleet_session, object(), AircraftIn(name="Борт-2", model="mavic-3"))
    assert fleet_session.added == []
    assert fleet_session.committed is False
