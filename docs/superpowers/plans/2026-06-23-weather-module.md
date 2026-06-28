# Weather Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Добавить stateless-модуль `weather`, отдающий текущую погоду по координатам через OpenWeatherMap, с кэшем в Redis и демо-режимом при отсутствии API-ключа.

**Architecture:** Модуль повторяет разбивку `navigation`: внешняя интеграция (OWM) вынесена в `client.py` (`OpenWeatherClient`, как `terrain.py`), `service.py` — тонкая оркестрация «кэш → клиент → кэш». Кэш — отдельный класс `WeatherCache` в `core/cache.py` (Redis, префикс `weather:`). БД и Postgres-роль не используются.

**Tech Stack:** Python 3.11, FastAPI 0.115, Pydantic 2.10, httpx 0.28 (переносится в runtime), redis.asyncio, prometheus-client, pytest + pytest-asyncio.

## Global Constraints

- Python 3.11, type hints обязательны; стиль PEP 8 + ruff.
- **Стиль комментариев (строгий, корневой `CLAUDE.md`):** над каждой функцией/методом — комментарий 1–3 слова по-русски; в каждом классе — один UPPERCASE-докстринг 3–5 слов по-русски; в конце каждого класса — пример использования. Других комментариев нет.
- **Изоляция по ролям БД:** модуль stateless, в `MODULE_DB` и `init.sql` не добавляется.
- Единицы измерения — метрические (`units=metric`), язык описания — `lang=ru`.
- Все имена/типы из блоков **Interfaces** копировать дословно.
- **Каталог не под git** — шаги «Чекпоинт» заменяют коммиты: прогон всего набора тестов должен быть зелёным. Если git появится — коммить после каждой задачи.
- Запуск тестов: из `services/app` командой `uv run pytest <путь> -v`.

---

### Task 1: Схема ответа `WeatherOut`

**Files:**
- Create: `services/app/app/modules/weather/__init__.py` (пустой)
- Create: `services/app/app/modules/weather/schemas.py`
- Test: `services/app/tests/test_weather.py`

**Interfaces:**
- Consumes: ничего.
- Produces: `WeatherOut(BaseModel)` с полями `lat: float`, `lon: float`, `observed_at: datetime`, `temp_c: float`, `feels_like_c: float`, `wind_speed_ms: float`, `wind_gust_ms: float | None`, `wind_deg: int`, `visibility_m: int`, `pressure_hpa: int`, `humidity_pct: int`, `clouds_pct: int`, `precipitation_mm: float`, `condition: str`, `source: str`.

- [ ] **Step 1: Написать падающий тест**

Создать `services/app/tests/test_weather.py`:

```python
from datetime import datetime, timezone

from app.modules.weather.schemas import WeatherOut


# Сборка схемы
def test_weather_out_builds() -> None:
    out = WeatherOut(
        lat=55.75,
        lon=37.62,
        observed_at=datetime(2026, 6, 23, tzinfo=timezone.utc),
        temp_c=18.4,
        feels_like_c=17.1,
        wind_speed_ms=3.2,
        wind_gust_ms=5.0,
        wind_deg=210,
        visibility_m=10000,
        pressure_hpa=1013,
        humidity_pct=56,
        clouds_pct=20,
        precipitation_mm=0.0,
        condition="ясно",
        source="demo",
    )
    assert out.wind_speed_ms == 3.2
    assert out.source == "demo"


# Порывы необязательны
def test_weather_out_gust_optional() -> None:
    out = WeatherOut(
        lat=0.0,
        lon=0.0,
        observed_at=datetime(2026, 6, 23, tzinfo=timezone.utc),
        temp_c=10.0,
        feels_like_c=9.0,
        wind_speed_ms=1.0,
        wind_gust_ms=None,
        wind_deg=0,
        visibility_m=8000,
        pressure_hpa=1000,
        humidity_pct=40,
        clouds_pct=0,
        precipitation_mm=0.0,
        condition="облачно",
        source="owm",
    )
    assert out.wind_gust_ms is None
```

- [ ] **Step 2: Прогнать — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: FAIL — `ModuleNotFoundError: app.modules.weather.schemas`.

- [ ] **Step 3: Создать модуль и схему**

Создать `services/app/app/modules/weather/__init__.py` (пустой файл).

Создать `services/app/app/modules/weather/schemas.py`:

```python
from datetime import datetime

from pydantic import BaseModel


class WeatherOut(BaseModel):
    """ВЫХОД: ТЕКУЩАЯ ПОГОДА"""

    lat: float
    lon: float
    observed_at: datetime
    temp_c: float
    feels_like_c: float
    wind_speed_ms: float
    wind_gust_ms: float | None
    wind_deg: int
    visibility_m: int
    pressure_hpa: int
    humidity_pct: int
    clouds_pct: int
    precipitation_mm: float
    condition: str
    source: str


# Пример использования
# out = WeatherOut(lat=55.75, lon=37.62, observed_at=datetime.now(), temp_c=18.4, ...)
```

- [ ] **Step 4: Прогнать — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Чекпоинт** — `cd services/app && uv run pytest -q` зелёный.

---

### Task 2: Клиент OpenWeatherMap (демо + маппинг + ошибка)

**Files:**
- Create: `services/app/app/modules/weather/client.py`
- Modify: `services/app/app/core/config.py` (новые поля `Settings`)
- Modify: `services/app/app/core/metrics.py` (счётчик ошибок upstream)
- Test: `services/app/tests/test_weather.py` (дописать)

**Interfaces:**
- Consumes: `WeatherOut` (Task 1); `settings` из `app.core.config`.
- Produces:
  - `class WeatherUnavailableError(Exception)` в `client.py`.
  - `class OpenWeatherClient` с `__init__(self, transport: httpx.AsyncBaseTransport | None = None)` и `async def fetch(self, lat: float, lon: float) -> WeatherOut`. При пустом `settings.openweather_api_key` возвращает демо-`WeatherOut` (`source="demo"`); иначе ходит в OWM и возвращает `source="owm"`; при сетевой ошибке/не-2xx инкрементит `weather_upstream_errors` и поднимает `WeatherUnavailableError`.
  - В `app.core.config.Settings`: `openweather_api_key: str = ""`, `openweather_url: str = "https://api.openweathermap.org/data/2.5/weather"`, `weather_units: str = "metric"`, `weather_lang: str = "ru"`, `weather_cache_ttl: int = 600`.
  - В `app.core.metrics`: `weather_upstream_errors: Counter` (`weather_upstream_errors_total`).

- [ ] **Step 1: Добавить поля конфигурации**

Modify `services/app/app/core/config.py` — добавить поля в класс `Settings` (после блока `qdrant_url`):

```python
    openweather_api_key: str = ""
    openweather_url: str = "https://api.openweathermap.org/data/2.5/weather"
    weather_units: str = "metric"
    weather_lang: str = "ru"
    weather_cache_ttl: int = 600
```

- [ ] **Step 2: Добавить метрику ошибок upstream**

Modify `services/app/app/core/metrics.py` — добавить в конец файла:

```python
weather_upstream_errors = Counter(
    "weather_upstream_errors_total",
    "Ошибки обращения к OpenWeatherMap",
)
```

- [ ] **Step 3: Написать падающие тесты клиента**

Дописать в `services/app/tests/test_weather.py`:

```python
import httpx
import pytest

from app.core.config import settings
from app.modules.weather.client import OpenWeatherClient, WeatherUnavailableError

_OWM_BODY = {
    "dt": 1750000000,
    "visibility": 9000,
    "weather": [{"description": "небольшая облачность"}],
    "main": {"temp": 18.4, "feels_like": 17.1, "pressure": 1013, "humidity": 56},
    "wind": {"speed": 3.2, "deg": 210, "gust": 5.0},
    "clouds": {"all": 20},
    "rain": {"1h": 0.5},
}


# Демо без ключа
@pytest.mark.asyncio
async def test_client_demo_without_key(monkeypatch) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "")
    out = await OpenWeatherClient().fetch(55.75, 37.62)
    assert out.source == "demo"
    assert out.lat == 55.75 and out.lon == 37.62


# Маппинг ответа OWM
@pytest.mark.asyncio
async def test_client_maps_owm(monkeypatch) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "KEY")
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=_OWM_BODY))
    out = await OpenWeatherClient(transport=transport).fetch(55.75, 37.62)
    assert out.source == "owm"
    assert out.temp_c == 18.4
    assert out.wind_speed_ms == 3.2
    assert out.wind_gust_ms == 5.0
    assert out.visibility_m == 9000
    assert out.precipitation_mm == 0.5
    assert out.condition == "небольшая облачность"


# Ошибка upstream
@pytest.mark.asyncio
async def test_client_upstream_error(monkeypatch) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "KEY")
    transport = httpx.MockTransport(lambda req: httpx.Response(500))
    with pytest.raises(WeatherUnavailableError):
        await OpenWeatherClient(transport=transport).fetch(55.75, 37.62)
```

- [ ] **Step 4: Прогнать — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: FAIL — `ModuleNotFoundError: app.modules.weather.client`.

- [ ] **Step 5: Реализовать клиент**

Создать `services/app/app/modules/weather/client.py`:

```python
import math
from datetime import datetime, timezone

import httpx

from app.core.config import settings
from app.core.metrics import weather_upstream_errors
from app.modules.weather.schemas import WeatherOut

_TIMEOUT = 5.0


class WeatherUnavailableError(Exception):
    """ПОГОДА ВРЕМЕННО НЕДОСТУПНА"""


class OpenWeatherClient:
    """КЛИЕНТ ПОГОДЫ OPENWEATHERMAP"""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    # Текущая погода
    async def fetch(self, lat: float, lon: float) -> WeatherOut:
        if not settings.openweather_api_key:
            return self._demo(lat, lon)
        params = {
            "lat": lat,
            "lon": lon,
            "appid": settings.openweather_api_key,
            "units": settings.weather_units,
            "lang": settings.weather_lang,
        }
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=_TIMEOUT
            ) as http:
                resp = await http.get(settings.openweather_url, params=params)
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPError as exc:
            weather_upstream_errors.inc()
            raise WeatherUnavailableError(str(exc)) from exc
        return self._map(lat, lon, body)

    # Маппинг ответа
    def _map(self, lat: float, lon: float, body: dict) -> WeatherOut:
        wind = body.get("wind", {})
        rain = body.get("rain", {}).get("1h", 0.0)
        snow = body.get("snow", {}).get("1h", 0.0)
        main = body.get("main", {})
        weather = body.get("weather", [{}])
        return WeatherOut(
            lat=lat,
            lon=lon,
            observed_at=datetime.fromtimestamp(body["dt"], tz=timezone.utc),
            temp_c=main["temp"],
            feels_like_c=main["feels_like"],
            wind_speed_ms=wind.get("speed", 0.0),
            wind_gust_ms=wind.get("gust"),
            wind_deg=int(wind.get("deg", 0)),
            visibility_m=int(body.get("visibility", 0)),
            pressure_hpa=int(main["pressure"]),
            humidity_pct=int(main["humidity"]),
            clouds_pct=int(body.get("clouds", {}).get("all", 0)),
            precipitation_mm=float(rain or snow),
            condition=weather[0].get("description", ""),
            source="owm",
        )

    # Демо-данные
    def _demo(self, lat: float, lon: float) -> WeatherOut:
        temp = round(15.0 + 10.0 * math.sin(math.radians(lat)), 1)
        wind = round(2.0 + (int(abs(lon)) % 8), 1)
        return WeatherOut(
            lat=lat,
            lon=lon,
            observed_at=datetime.now(timezone.utc),
            temp_c=temp,
            feels_like_c=round(temp - 1.0, 1),
            wind_speed_ms=wind,
            wind_gust_ms=round(wind + 2.0, 1),
            wind_deg=int(abs(lon) * 2) % 360,
            visibility_m=10000,
            pressure_hpa=1013,
            humidity_pct=50,
            clouds_pct=int(abs(lat)) % 100,
            precipitation_mm=0.0,
            condition="демо-данные",
            source="demo",
        )


# Пример использования
# client = OpenWeatherClient()
# weather = await client.fetch(55.75, 37.62)
```

- [ ] **Step 6: Прогнать — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: PASS (5 passed).

- [ ] **Step 7: Чекпоинт** — `cd services/app && uv run pytest -q` зелёный.

---

### Task 3: Кэш `WeatherCache` в Redis

**Files:**
- Modify: `services/app/app/core/cache.py` (новый класс `WeatherCache` + глобальный `weather_cache`)
- Modify: `services/app/tests/conftest.py` (сброс `weather_cache._client` в autouse-фикстуре)
- Test: `services/app/tests/test_weather.py` (дописать)

**Interfaces:**
- Consumes: `settings.weather_cache_ttl` (Task 2).
- Produces:
  - `class WeatherCache` с методами `async def connect(self) -> None`, `async def get(self, key: str) -> dict | None`, `async def set(self, key: str, value: dict) -> None`, `async def close(self) -> None`. Ключи в Redis — `weather:{key}`, TTL — `settings.weather_cache_ttl`.
  - Глобальный `weather_cache = WeatherCache()`.

- [ ] **Step 1: Написать падающий тест (под redis_up)**

Дописать в `services/app/tests/test_weather.py`:

```python
from app.core.cache import WeatherCache


# Кэш: запись и чтение
@pytest.mark.asyncio
async def test_weather_cache_roundtrip(redis_up: None) -> None:
    cache = WeatherCache()
    key = "1.0:2.0"
    try:
        assert await cache.get(key) is None
        await cache.set(key, {"temp_c": 7.0, "source": "owm"})
        stored = await cache.get(key)
        assert stored is not None
        assert stored["temp_c"] == 7.0
    finally:
        await cache._redis().delete(f"weather:{key}")
        await cache.close()
```

- [ ] **Step 2: Прогнать — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_weather.py::test_weather_cache_roundtrip -v`
Expected: FAIL — `ImportError: cannot import name 'WeatherCache'` (или SKIP, если redis недоступен — тогда поднять redis по `docs/runbook.md`).

- [ ] **Step 3: Реализовать `WeatherCache`**

Modify `services/app/app/core/cache.py` — добавить под существующий `_TTL_SECONDS`:

```python
_WEATHER_PREFIX = "weather:"
```

и в конец файла (после `state_cache = StateCache()`):

```python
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
```

- [ ] **Step 4: Сбрасывать глобальный кэш в тестах**

Modify `services/app/tests/conftest.py` — в autouse-фикстуре `_reset_async_globals` добавить импорт и сброс:

```python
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
```

- [ ] **Step 5: Прогнать — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_weather.py::test_weather_cache_roundtrip -v`
Expected: PASS (или SKIP, если redis недоступен).

- [ ] **Step 6: Чекпоинт** — `cd services/app && uv run pytest -q` зелёный.

---

### Task 4: Сервис-оркестрация (кэш → клиент → кэш)

**Files:**
- Create: `services/app/app/modules/weather/service.py`
- Modify: `services/app/app/core/metrics.py` (счётчик запросов по источнику)
- Test: `services/app/tests/test_weather.py` (дописать)

**Interfaces:**
- Consumes: `weather_cache` (Task 3), `OpenWeatherClient`/`WeatherUnavailableError` (Task 2), `WeatherOut` (Task 1).
- Produces:
  - В `app.core.metrics`: `weather_requests: Counter` (`weather_requests_total`, label `source`).
  - В `service.py`: модульный `_client = OpenWeatherClient()` и `async def get_weather(lat: float, lon: float) -> WeatherOut`. Ключ кэша — `f"{round(lat, 2)}:{round(lon, 2)}"`. При попадании в кэш — `source="cache"`; при промахе зовёт `_client.fetch`, и только при `source == "owm"` пишет результат в кэш. Инкрементит `weather_requests.labels(source=...)`.

- [ ] **Step 1: Добавить метрику запросов**

Modify `services/app/app/core/metrics.py` — добавить в конец файла:

```python
weather_requests = Counter(
    "weather_requests_total",
    "Запросов погоды по источнику",
    ["source"],
)
```

- [ ] **Step 2: Написать падающие тесты сервиса**

Дописать в `services/app/tests/test_weather.py`:

```python
from app.modules.weather import service as weather_service


# Промах кэша → демо, без сети
@pytest.mark.asyncio
async def test_service_demo_on_miss(monkeypatch, redis_up: None) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "")
    out = await weather_service.get_weather(10.0, 20.0)
    assert out.source == "demo"


# Второй запрос — из кэша
@pytest.mark.asyncio
async def test_service_cache_hit(monkeypatch, redis_up: None) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "KEY")

    async def fake_fetch(lat: float, lon: float):
        return WeatherOut(
            lat=lat,
            lon=lon,
            observed_at=datetime(2026, 6, 23, tzinfo=timezone.utc),
            temp_c=12.0,
            feels_like_c=11.0,
            wind_speed_ms=2.0,
            wind_gust_ms=None,
            wind_deg=90,
            visibility_m=10000,
            pressure_hpa=1010,
            humidity_pct=44,
            clouds_pct=10,
            precipitation_mm=0.0,
            condition="ясно",
            source="owm",
        )

    monkeypatch.setattr(weather_service._client, "fetch", fake_fetch)
    key = "33.0:44.0"
    first = await weather_service.get_weather(33.0, 44.0)
    assert first.source == "owm"
    second = await weather_service.get_weather(33.0, 44.0)
    assert second.source == "cache"
    from app.core.cache import weather_cache

    await weather_cache._redis().delete(f"weather:{key}")
```

- [ ] **Step 3: Прогнать — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: FAIL — `ModuleNotFoundError: app.modules.weather.service`.

- [ ] **Step 4: Реализовать сервис**

Создать `services/app/app/modules/weather/service.py`:

```python
from app.core.cache import weather_cache
from app.core.metrics import weather_requests
from app.modules.weather.client import OpenWeatherClient
from app.modules.weather.schemas import WeatherOut

_client = OpenWeatherClient()


# Погода с кэшем
async def get_weather(lat: float, lon: float) -> WeatherOut:
    key = f"{round(lat, 2)}:{round(lon, 2)}"
    cached = await weather_cache.get(key)
    if cached is not None:
        weather_requests.labels(source="cache").inc()
        return WeatherOut.model_validate({**cached, "source": "cache"})
    weather = await _client.fetch(lat, lon)
    weather_requests.labels(source=weather.source).inc()
    if weather.source == "owm":
        await weather_cache.set(key, weather.model_dump(mode="json"))
    return weather
```

- [ ] **Step 5: Прогнать — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: PASS (все тесты файла, сервис-тесты зелёные или SKIP без redis).

- [ ] **Step 6: Чекпоинт** — `cd services/app && uv run pytest -q` зелёный.

---

### Task 5: Роутер, подключение к приложению, зависимости, документация

**Files:**
- Create: `services/app/app/modules/weather/router.py`
- Create: `services/app/app/modules/weather/CLAUDE.md`
- Modify: `services/app/app/main.py` (роутер, тег, lifespan-хуки кэша)
- Modify: `services/app/pyproject.toml` (перенос `httpx` в runtime)
- Test: `services/app/tests/test_weather.py` (дописать)

**Interfaces:**
- Consumes: `service.get_weather` (Task 4), `WeatherUnavailableError` (Task 2), `weather_cache` (Task 3).
- Produces: `router = APIRouter(prefix="/weather", tags=["weather"])` с `GET /weather?lat=&lon=` → `WeatherOut`; `502` на `WeatherUnavailableError`; `422` на координаты вне диапазона.

- [ ] **Step 1: Написать падающие тесты эндпоинта**

Дописать в `services/app/tests/test_weather.py`:

```python
from httpx import AsyncClient


# Невалидные координаты → 422
@pytest.mark.asyncio
async def test_endpoint_invalid_coords(client: AsyncClient) -> None:
    resp = await client.get("/weather", params={"lat": 200, "lon": 0})
    assert resp.status_code == 422


# Демо-погода через эндпоинт
@pytest.mark.asyncio
async def test_endpoint_demo(client: AsyncClient, monkeypatch, redis_up: None) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "")
    resp = await client.get("/weather", params={"lat": 55.75, "lon": 37.62})
    assert resp.status_code == 200
    assert resp.json()["source"] == "demo"


# Сбой upstream → 502
@pytest.mark.asyncio
async def test_endpoint_upstream_502(client: AsyncClient, monkeypatch, redis_up: None) -> None:
    async def boom(lat: float, lon: float):
        raise WeatherUnavailableError("down")

    monkeypatch.setattr(weather_service, "get_weather", boom)
    resp = await client.get("/weather", params={"lat": 1.0, "lon": 1.0})
    assert resp.status_code == 502
```

- [ ] **Step 2: Прогнать — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: FAIL — роут `/weather` не найден (404 вместо 422/200/502) либо `ModuleNotFoundError: app.modules.weather.router`.

- [ ] **Step 3: Реализовать роутер**

Создать `services/app/app/modules/weather/router.py`:

```python
from fastapi import APIRouter, HTTPException, Query

from app.modules.weather import service
from app.modules.weather.client import WeatherUnavailableError
from app.modules.weather.schemas import WeatherOut

router = APIRouter(prefix="/weather", tags=["weather"])


# Текущая погода
@router.get("", response_model=WeatherOut, summary="Текущая погода по координатам")
async def current_weather(
    lat: float = Query(..., ge=-90, le=90, description="Широта"),
    lon: float = Query(..., ge=-180, le=180, description="Долгота"),
) -> WeatherOut:
    try:
        return await service.get_weather(lat, lon)
    except WeatherUnavailableError:
        raise HTTPException(502, "Погода недоступна")
```

- [ ] **Step 4: Подключить модуль в приложении**

Modify `services/app/app/main.py`:

1. В блоке импортов кэша заменить строку импорта на:

```python
from app.core.cache import state_cache, weather_cache
```

2. Добавить импорт роутера рядом с остальными:

```python
from app.modules.weather.router import router as weather_router
```

3. В `tags_metadata` добавить элемент:

```python
    {"name": "weather", "description": "Текущая погода по координатам (OpenWeatherMap)."},
```

4. В `lifespan` после `await state_cache.connect()` добавить:

```python
    await weather_cache.connect()
```

   и перед `await state_cache.close()` добавить:

```python
    await weather_cache.close()
```

5. После `app.include_router(telemetry_router)` добавить:

```python
app.include_router(weather_router)
```

- [ ] **Step 5: Перенести httpx в runtime-зависимости**

Modify `services/app/pyproject.toml`:

1. В `[project].dependencies` добавить строкой:

```toml
    "httpx==0.28.1",
```

2. Из `[dependency-groups].dev` удалить строку `"httpx==0.28.1",`.

3. Пересобрать окружение: `cd services/app && uv sync`.

- [ ] **Step 6: Прогнать — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_weather.py -v`
Expected: PASS (тесты эндпоинта зелёные; redis-зависимые могут SKIP без redis, `test_endpoint_invalid_coords` проходит всегда).

- [ ] **Step 7: Написать `CLAUDE.md` модуля**

Создать `services/app/app/modules/weather/CLAUDE.md`:

```markdown
# CLAUDE.md — модуль weather

**Назначение.** Текущая погода по координатам через OpenWeatherMap для оценки условий полёта БПЛА (ветер, видимость, осадки, температура, давление).

**Расположение.** `services/app/app/modules/weather/`

**БД.** Не использует — stateless. В `MODULE_DB` и `init.sql` не добавляется.

**Эндпоинты.**
- `GET /weather?lat=&lon=` — текущая погода. Валидация `lat ∈ [-90,90]`, `lon ∈ [-180,180]` (иначе 422) → `WeatherOut`. `502`, если OWM недоступен.

**Конфиг (`core/config.py`).** `openweather_api_key` (пустой → демо-режим), `openweather_url`, `weather_units` (`metric`), `weather_lang` (`ru`), `weather_cache_ttl` (с, 600).

**Кэш.** `WeatherCache` в `core/cache.py` (Redis, ключ `weather:{lat}:{lon}`, TTL `weather_cache_ttl`). Демо-ответы не кэшируются.

**Метрики.** `weather_requests_total{source=owm|cache|demo}`, `weather_upstream_errors_total`.

**Демо-режим.** При пустом `openweather_api_key` клиент отдаёт детерминированные демо-данные (`source="demo"`), сеть не трогается. При сетевом сбое демо НЕ подставляется — эндпоинт отвечает 502.

**Файлы.** `schemas.py` (`WeatherOut`), `client.py` (`OpenWeatherClient` + `WeatherUnavailableError`), `service.py` (кэш-оркестрация), `router.py` (эндпоинт).
```

- [ ] **Step 8: Чекпоинт** — `cd services/app && uv run pytest -q` зелёный; вручную проверить демо: `cd services/app && uv run uvicorn app.main:app` → `GET http://localhost:8000/weather?lat=55.75&lon=37.62` отдаёт `source` (`demo` без ключа / `owm` с ключом, при поднятом redis).

---

## Заметки по реализации

- **Не кэшировать демо:** в `service.get_weather` запись в кэш только при `weather.source == "owm"` — иначе при появлении ключа из кэша будут лезть старые демо-данные.
- **Сериализация datetime:** в кэш кладём `weather.model_dump(mode="json")` (ISO-строка), читаем через `WeatherOut.model_validate` — иначе `json.dumps` упадёт на `datetime`.
- **Изоляция httpx:** `service.py` не импортирует `httpx`; вся сеть и обработка `httpx.HTTPError` — внутри `OpenWeatherClient`, наружу выходит только `WeatherUnavailableError`.
