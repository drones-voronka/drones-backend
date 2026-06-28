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
