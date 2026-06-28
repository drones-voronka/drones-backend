import json

import redis.asyncio as aioredis

from app.core.config import settings

_STATE_PREFIX = "nav:state:"
_TTL_SECONDS = 30
_WEATHER_PREFIX = "weather:"


class StateCache:
    """КЭШ ГОРЯЧЕГО NAV-СОСТОЯНИЯ"""

    def __init__(self) -> None:
        self._client: aioredis.Redis | None = None

    # Клиент
    def _redis(self) -> aioredis.Redis:
        if self._client is None:
            self._client = aioredis.from_url(settings.redis_url, decode_responses=True)
        return self._client

    # Подключение
    async def connect(self) -> None:
        self._redis()

    # Запись состояния
    async def set_state(self, aircraft_id: str, solution: dict) -> None:
        await self._redis().set(
            f"{_STATE_PREFIX}{aircraft_id}", json.dumps(solution), ex=_TTL_SECONDS
        )

    # Чтение состояния
    async def get_state(self, aircraft_id: str) -> dict | None:
        raw = await self._redis().get(f"{_STATE_PREFIX}{aircraft_id}")
        return json.loads(raw) if raw else None

    # Все состояния
    async def list_states(self) -> list[dict]:
        client = self._redis()
        states: list[dict] = []
        async for key in client.scan_iter(match=f"{_STATE_PREFIX}*"):
            raw = await client.get(key)
            if raw is not None:
                states.append(json.loads(raw))
        return states

    # Удаление состояния
    async def delete_state(self, aircraft_id: str) -> None:
        await self._redis().delete(f"{_STATE_PREFIX}{aircraft_id}")

    # Закрытие
    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


# Пример использования
state_cache = StateCache()


class WeatherCache:
    """КЭШ ПОГОДЫ ПО КООРДИНАТАМ"""

    def __init__(self) -> None:
        self._client: aioredis.Redis | None = None

    # Клиент
    def _redis(self) -> aioredis.Redis:
        if self._client is None:
            self._client = aioredis.from_url(settings.redis_url, decode_responses=True)
        return self._client

    # Подключение
    async def connect(self) -> None:
        self._redis()

    # Чтение погоды
    async def get(self, key: str) -> dict | None:
        raw = await self._redis().get(f"{_WEATHER_PREFIX}{key}")
        return json.loads(raw) if raw else None

    # Запись погоды
    async def set(self, key: str, value: dict) -> None:
        await self._redis().set(
            f"{_WEATHER_PREFIX}{key}", json.dumps(value), ex=settings.weather_cache_ttl
        )

    # Закрытие
    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


# Пример использования
weather_cache = WeatherCache()
