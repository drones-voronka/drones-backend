import pytest_asyncio

from licensing.db import Base, Sessionmaker, engine
from licensing.models import License


# Чистая БД на тест
@pytest_asyncio.fixture(autouse=True)
async def _db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


# Запись и чтение лицензии
async def test_license_persist() -> None:
    async with Sessionmaker() as session:
        session.add(License(key="k1", org_id="org-1", org_name="Орг", status="active"))
        await session.commit()
    async with Sessionmaker() as session:
        lic = await session.get(License, "k1")
        assert lic is not None
        assert lic.org_id == "org-1"
        assert lic.status == "active"
        assert lic.revoked_at is None
