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
