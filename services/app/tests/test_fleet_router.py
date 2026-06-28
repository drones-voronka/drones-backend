import pytest

from app.main import app
from app.modules.fleet import service
from app.modules.fleet.router import get_catalog_session, get_session


@pytest.fixture
def override_sessions():
    async def _dep():
        yield object()

    app.dependency_overrides[get_session] = _dep
    app.dependency_overrides[get_catalog_session] = _dep
    yield
    app.dependency_overrides.pop(get_session, None)
    app.dependency_overrides.pop(get_catalog_session, None)


# Неподдерживаемая модель → 422
async def test_register_unsupported_model_422(client, override_sessions, monkeypatch) -> None:
    async def _unsupported(_session, _code):
        return False

    monkeypatch.setattr(service.catalog_service, "is_supported", _unsupported)
    resp = await client.post("/fleet/aircraft", json={"name": "Борт-2", "model": "mavic-3"})
    assert resp.status_code == 422
