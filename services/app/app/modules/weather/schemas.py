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
