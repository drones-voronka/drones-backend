from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AircraftIn(BaseModel):
    """ВХОД: РЕГИСТРАЦИЯ АППАРАТА"""

    name: str
    model: str


# Пример использования
# data = AircraftIn(name="Борт-1", model="orlan-10")


class AircraftStatusIn(BaseModel):
    """ВХОД: СМЕНА СТАТУСА"""

    status: str
    nav_source: str | None = None


# Пример использования
# data = AircraftStatusIn(status="flying", nav_source="TRN")


class AircraftOut(BaseModel):
    """ВЫХОД: ДАННЫЕ АППАРАТА"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    model: str
    status: str
    nav_source: str
    last_seen: datetime


# Пример использования
# out = AircraftOut.model_validate(aircraft)
