import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_licensing.db")
os.environ.setdefault("ADMIN_TOKEN", "test-admin")
os.environ.setdefault("PRIVATE_KEY_PATH", "keys/test_private.pem")
os.environ.setdefault("GRACE_TTL", "3600")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from licensing.keygen import generate


# Тестовые ключи
def _ensure_keys() -> None:
    priv_path = Path(os.environ["PRIVATE_KEY_PATH"])
    if not priv_path.exists():
        priv_path.parent.mkdir(parents=True, exist_ok=True)
        priv_pem, pub_pem = generate()
        priv_path.write_text(priv_pem)
        Path("keys/test_public.pem").write_text(pub_pem)


_ensure_keys()

from licensing.db import Base, engine  # noqa: E402
from licensing import models  # noqa: E402,F401


# Чистая БД
@pytest_asyncio.fixture(autouse=True)
async def _db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


# HTTP-клиент сервера
@pytest_asyncio.fixture
async def client() -> AsyncClient:
    from licensing.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http
