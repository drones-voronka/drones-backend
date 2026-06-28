import pytest

from app.main import app
from app.modules.catalog import service
from app.modules.catalog.router import get_session


@pytest.fixture
def override_session():
    async def _dep():
        yield object()

    app.dependency_overrides[get_session] = _dep
    yield
    app.dependency_overrides.pop(get_session, None)


# Список моделей
async def test_list_models(client, override_session, monkeypatch) -> None:
    class _Row:
        code = "orlan-10"
        name = "Орлан-10"
        active = True
        description = None
        modules = []
        manufacturer = None
        range_km = None
        payload_kg = None

    async def _fake_list(_session):
        return [_Row()]

    monkeypatch.setattr(service, "list_models", _fake_list)
    resp = await client.get("/catalog/models")
    assert resp.status_code == 200
    data = resp.json()
    assert data == [{"code": "orlan-10", "name": "Орлан-10", "active": True, "description": None, "modules": [], "manufacturer": None, "range_km": None, "payload_kg": None}]


# Модель найдена
async def test_get_model_ok(client, override_session, monkeypatch) -> None:
    class _Row:
        code = "orlan-10"
        name = "Орлан-10"
        active = True
        description = None
        modules = []
        manufacturer = None
        range_km = None
        payload_kg = None

    async def _fake_get(_session, _code):
        return _Row()

    monkeypatch.setattr(service, "get_model", _fake_get)
    resp = await client.get("/catalog/models/orlan-10")
    assert resp.status_code == 200
    assert resp.json()["code"] == "orlan-10"


# Модель отсутствует → 404
async def test_get_model_missing(client, override_session, monkeypatch) -> None:
    async def _fake_get(_session, _code):
        return None

    monkeypatch.setattr(service, "get_model", _fake_get)
    resp = await client.get("/catalog/models/mavic-3")
    assert resp.status_code == 404
