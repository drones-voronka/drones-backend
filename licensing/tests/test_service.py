import jwt
import pytest
import pytest_asyncio
from pathlib import Path

from licensing import service
from licensing.db import Base, Sessionmaker, engine


# Чистая БД
@pytest_asyncio.fixture(autouse=True)
async def _db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


# Создание лицензии
async def test_create_license() -> None:
    async with Sessionmaker() as session:
        lic = await service.create_license(session, "org-1", "Орг")
        assert lic.key
        assert lic.status == "active"


# Активация ключа
async def test_activate_active() -> None:
    async with Sessionmaker() as session:
        lic = await service.create_license(session, "org-1", "Орг")
        token = await service.activate(session, lic.key)
    pub = Path("keys/test_public.pem").read_text()
    claims = jwt.decode(token, pub, algorithms=["EdDSA"])
    assert claims["sub"] == "org-1"


# Неизвестный ключ
async def test_activate_unknown() -> None:
    async with Sessionmaker() as session:
        with pytest.raises(service.Unknown):
            await service.activate(session, "нет-такого")


# Отзыв и активация
async def test_activate_revoked() -> None:
    async with Sessionmaker() as session:
        lic = await service.create_license(session, "org-1", "Орг")
        revoked = await service.revoke_license(session, lic.key)
        assert revoked.status == "revoked"
        assert revoked.revoked_at is not None
        with pytest.raises(service.Revoked):
            await service.activate(session, lic.key)


# Отзыв несуществующего
async def test_revoke_missing() -> None:
    async with Sessionmaker() as session:
        assert await service.revoke_license(session, "нет") is None
