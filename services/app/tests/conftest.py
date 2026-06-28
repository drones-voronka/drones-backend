import os

os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6379/0")
os.environ.setdefault("QDRANT_URL", "http://127.0.0.1:6333")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_PORT", "5433")

import socket
from urllib.parse import urlparse

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# Доступность порта
def _reachable(url: str, default_port: int) -> bool:
    parsed = urlparse(url)
    sock = socket.socket()
    sock.settimeout(1)
    try:
        sock.connect((parsed.hostname or "localhost", parsed.port or default_port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


# Гард redis
@pytest.fixture
def redis_up() -> None:
    if not _reachable(os.environ["REDIS_URL"], 6379):
        pytest.skip("redis недоступен")


# Гард qdrant
@pytest.fixture
def qdrant_up() -> None:
    if not _reachable(os.environ["QDRANT_URL"], 6333):
        pytest.skip("qdrant недоступен")


# Гард postgres
@pytest.fixture
def postgres_up() -> None:
    url = f"tcp://{os.environ['POSTGRES_HOST']}:{os.environ['POSTGRES_PORT']}"
    if not _reachable(url, 5432):
        pytest.skip("postgres недоступен")


# Освобождение движков БД
@pytest.fixture(autouse=True)
async def _dispose_engines():
    yield
    from app.core.db import _engines
    for engine in _engines.values():
        await engine.dispose()


# Сброс глобальных клиентов
@pytest.fixture(autouse=True)
def _reset_async_globals() -> None:
    from app.core.cache import state_cache, weather_cache
    from app.modules.navigation.terrain import terrain_index

    state_cache._client = None
    weather_cache._client = None
    terrain_index._client = None
    yield
    state_cache._client = None
    weather_cache._client = None
    terrain_index._client = None


# HTTP-клиент приложения
@pytest_asyncio.fixture
async def client() -> AsyncClient:
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http
