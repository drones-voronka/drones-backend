import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# Клиент с гардом
@pytest_asyncio.fixture
async def gated_client():
    from app.core.licensing_client import license_guard
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http, license_guard


# Блок: защищённый путь
async def test_blocked_denies_protected(gated_client) -> None:
    http, guard = gated_client
    guard._enabled = True
    guard._exp = None
    try:
        resp = await http.get("/org/teams", headers={"X-Access-Key": "x"})
        assert resp.status_code == 403
    finally:
        guard._enabled = False


# Блок: health открыт
async def test_blocked_allows_health(gated_client) -> None:
    http, guard = gated_client
    guard._enabled = True
    guard._exp = None
    try:
        resp = await http.get("/health")
        assert resp.status_code == 200
    finally:
        guard._enabled = False


# Лицензия не мешает
async def test_disabled_passes(gated_client) -> None:
    http, guard = gated_client
    assert guard.status() == "valid"
    resp = await http.get("/health")
    assert resp.status_code == 200
