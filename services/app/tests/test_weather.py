from datetime import datetime, timezone

import httpx
import pytest
from httpx import AsyncClient

from app.core.cache import WeatherCache, weather_cache
from app.core.config import settings
from app.modules.weather import service as weather_service
from app.modules.weather.client import OpenWeatherClient, WeatherUnavailableError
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
    assert out.feels_like_c == 17.1
    assert out.wind_deg == 210
    assert out.pressure_hpa == 1013
    assert out.humidity_pct == 56
    assert out.clouds_pct == 20
    assert out.observed_at == datetime.fromtimestamp(1750000000, tz=timezone.utc)


# Маппинг осадков (снег)
@pytest.mark.asyncio
async def test_client_maps_snow(monkeypatch) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "KEY")
    body = {
        "dt": 1750000000,
        "visibility": 5000,
        "weather": [{"description": "снег"}],
        "main": {"temp": -2.0, "feels_like": -5.0, "pressure": 1005, "humidity": 85},
        "wind": {"speed": 4.0, "deg": 90, "gust": 7.0},
        "clouds": {"all": 90},
        "snow": {"1h": 0.7},
    }
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=body))
    out = await OpenWeatherClient(transport=transport).fetch(55.75, 37.62)
    assert out.precipitation_mm == 0.7
    assert out.source == "owm"


# Ошибка upstream
@pytest.mark.asyncio
async def test_client_upstream_error(monkeypatch) -> None:
    monkeypatch.setattr(settings, "openweather_api_key", "KEY")
    transport = httpx.MockTransport(lambda req: httpx.Response(500))
    with pytest.raises(WeatherUnavailableError):
        await OpenWeatherClient(transport=transport).fetch(55.75, 37.62)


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
    try:
        first = await weather_service.get_weather(33.0, 44.0)
        assert first.source == "owm"
        second = await weather_service.get_weather(33.0, 44.0)
        assert second.source == "cache"
    finally:
        await weather_cache._redis().delete(f"weather:{key}")
