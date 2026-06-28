import pytest
import pytest_asyncio


@pytest.fixture(autouse=True)
async def _dispose_engines():
    yield
    from app.core.db import _engines
    for engine in _engines.values():
        await engine.dispose()


# Сид демо-данных
@pytest_asyncio.fixture(autouse=True)
async def _seed_demo(postgres_up):
    from app.core.db import _sessionmakers
    from app.modules.catalog.service import seed_models
    from app.modules.org.service import seed_orgs

    async with _sessionmakers["catalog"]() as session:
        await seed_models(session)
    async with _sessionmakers["org"]() as session:
        await seed_orgs(session)
    yield


# Без ключа → 422 (нет заголовка)
@pytest.mark.asyncio
async def test_personnel_requires_key(client, postgres_up) -> None:
    resp = await client.get("/org/personnel")
    assert resp.status_code == 422


# Неизвестный ключ → 401
@pytest.mark.asyncio
async def test_unknown_key_401(client, postgres_up) -> None:
    resp = await client.get("/org/personnel", headers={"X-Access-Key": "bad-key-ascii-only"})
    assert resp.status_code == 401


# Полный орг-сценарий по демо-ключу
@pytest.mark.asyncio
async def test_org_flow(client, postgres_up) -> None:
    org_key = {"X-Access-Key": "demo-key-mchs"}

    cap = await client.post("/org/personnel", json={"name": "Иванов", "role": "captain"}, headers=org_key)
    assert cap.status_code == 200
    cap_id = cap.json()["id"]
    cap_key = {"X-Access-Key": cap.json()["access_key"]}

    op = await client.post("/org/personnel", json={"name": "Петров", "role": "operator"}, headers=org_key)
    op_id = op.json()["id"]
    op_key = {"X-Access-Key": op.json()["access_key"]}

    park = await client.post(
        "/org/parks",
        json={"name": "Север", "items": [{"model_code": "orlan-10", "quantity": 10}]},
        headers=org_key,
    )
    assert park.status_code == 200
    park_id = park.json()["id"]

    avail = await client.patch(f"/org/parks/{park_id}/availability", json={"available": True}, headers=org_key)
    assert avail.status_code == 200 and avail.json()["available"] is True

    team = await client.post(
        "/org/teams",
        json={"name": "Альфа", "captain_id": cap_id, "operator_ids": [op_id]},
        headers=org_key,
    )
    assert team.status_code == 200

    teams = await client.get("/org/teams", headers=org_key)
    assert teams.status_code == 200
    assert any(t["id"] == team.json()["id"] for t in teams.json())

    drawn = await client.post(
        "/org/teams/me/drones",
        json={"park_id": park_id, "model_code": "orlan-10", "count": 3},
        headers=cap_key,
    )
    assert drawn.status_code == 200 and len(drawn.json()) == 3

    pool = await client.get("/org/drones?scope=team", headers=op_key)
    assert pool.status_code == 200 and len(pool.json()) == 3
    drone_id = pool.json()[0]["id"]

    claimed = await client.post(f"/org/drones/{drone_id}/claim", headers=op_key)
    assert claimed.status_code == 200 and claimed.json()["operator_id"] == op_id

    grp = await client.post("/org/groups", json={"name": "Звено-1"}, headers=op_key)
    assert grp.status_code == 200
    grp_id = grp.json()["id"]

    added = await client.post(f"/org/groups/{grp_id}/drones", json={"drone_ids": [drone_id]}, headers=op_key)
    assert added.status_code == 200
    assert added.json()["drones"][0]["id"] == drone_id


# Оператор не может дёргать орг-эндпоинт → 403
@pytest.mark.asyncio
async def test_operator_forbidden_on_org(client, postgres_up) -> None:
    org_key = {"X-Access-Key": "demo-key-rosgvardia"}
    op = await client.post("/org/personnel", json={"name": "Сидоров", "role": "operator"}, headers=org_key)
    op_key = {"X-Access-Key": op.json()["access_key"]}
    resp = await client.post("/org/personnel", json={"name": "X", "role": "operator"}, headers=op_key)
    assert resp.status_code == 403
