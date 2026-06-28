import math
from datetime import datetime, timezone

import httpx

from app.core.config import settings
from app.core.metrics import weather_upstream_errors
from app.modules.weather.schemas import WeatherOut

_TIMEOUT = 5.0


class WeatherUnavailableError(Exception):
    """ПОГОДА ВРЕМЕННО НЕДОСТУПНА"""


# Пример использования
# raise WeatherUnavailableError("OWM 500")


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
