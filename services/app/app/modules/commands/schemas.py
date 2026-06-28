from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CommandIn(BaseModel):
    """ВХОД: КОМАНДА АППАРАТУ"""

    aircraft_id: str
    command: str
    params: dict[str, Any] = Field(default_factory=dict)


# Пример использования
# data = CommandIn(aircraft_id="uav-1", command="goto", params={"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})


class CommandAck(BaseModel):
    """ВЫХОД: ПОДТВЕРЖДЕНИЕ КОМАНДЫ"""

    command_id: str
    aircraft_id: str
    command: str
    accepted: bool


# Пример использования
# ack = CommandAck(command_id="cmd-1", aircraft_id="uav-1", command="goto", accepted=True)


class CommandRecord(BaseModel):
    """АУДИТ ЗАПИСЬ КОМАНДЫ"""

    model_config = ConfigDict(from_attributes=True)

    command_id: str
    aircraft_id: str
    command: str
    params: dict[str, Any]
    status: str
    created_at: datetime


# Пример использования
# rec = CommandRecord.model_validate(command_log_row)
