import pytest

from app.modules.org import service
from app.modules.org.models import Park, Personnel
from app.modules.org.schemas import ParkIn, ParkItemIn, PersonnelIn


class _FakeSession:
    def __init__(self) -> None:
        self.added: list = []
        self.committed = False

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj, _attrs=None) -> None:
        return None


# Персонал получает ключ и id
async def test_create_personnel_assigns_key() -> None:
    session = _FakeSession()
    person = await service.create_personnel(
        session, "org-mchs", PersonnelIn(name="Иванов", role="captain")
    )
    assert isinstance(person, Personnel)
    assert person.org_id == "org-mchs"
    assert person.role == "captain"
    assert person.id and person.access_key
    assert session.committed is True


# Парк с неизвестной моделью → отказ
async def test_create_park_unsupported_model(monkeypatch) -> None:
    async def _unsupported(_session, _code):
        return False

    monkeypatch.setattr(service.catalog_service, "is_supported", _unsupported)
    session = _FakeSession()
    with pytest.raises(service.UnsupportedModel):
        await service.create_park(
            session,
            object(),
            "org-mchs",
            ParkIn(name="Север", items=[ParkItemIn(model_code="mavic-3", quantity=10)]),
        )
    assert session.committed is False


# Парк с поддержанными моделями: available_qty = quantity
async def test_create_park_sets_available_qty(monkeypatch) -> None:
    async def _supported(_session, _code):
        return True

    monkeypatch.setattr(service.catalog_service, "is_supported", _supported)
    session = _FakeSession()
    park = await service.create_park(
        session,
        object(),
        "org-mchs",
        ParkIn(name="Север", items=[ParkItemIn(model_code="orlan-10", quantity=50)]),
    )
    assert isinstance(park, Park)
    assert park.available is False
    assert park.items[0].available_qty == 50
    assert park.items[0].quantity == 50
