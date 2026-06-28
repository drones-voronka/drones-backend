import pytest
from httpx import AsyncClient


# Живость
@pytest.mark.asyncio
async def test_health(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# Список аппаратов
@pytest.mark.asyncio
async def test_fleet_list(client: AsyncClient, postgres_up: None) -> None:
    resp = await client.get("/fleet/aircraft")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# Список маршрутов
@pytest.mark.asyncio
async def test_routes_list(client: AsyncClient, postgres_up: None) -> None:
    resp = await client.get("/routes")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
