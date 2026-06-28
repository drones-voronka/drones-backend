from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RouteIn(BaseModel):
    """ВХОД: ЗАПИСЬ МАРШРУТА"""

    aircraft_id: str
    name: str
    waypoints: list[list[float]] = Field(
        default_factory=list, description="Список точек [lat, lon, alt]"
    )


# Пример использования
# data = RouteIn(aircraft_id="uav-1", name="Доставка", waypoints=[[61.0, 69.0, 1200]])


class RouteOut(BaseModel):
    """ВЫХОД: ДАННЫЕ МАРШРУТА"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    aircraft_id: str
    name: str
    waypoints: list[list[float]]
    created_at: datetime


# Пример использования
# out = RouteOut.model_validate(route)
