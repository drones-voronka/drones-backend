from pydantic import BaseModel, ConfigDict, Field


class UnknownCommand(ValueError):
    """НЕИЗВЕСТНАЯ КОМАНДА ОПЕРАТОРА"""


# Пример использования
# raise UnknownCommand("explode")


class _NoParams(BaseModel):
    """КОМАНДА БЕЗ ПАРАМЕТРОВ"""

    model_config = ConfigDict(extra="forbid")


# Пример использования
# _NoParams.model_validate({})


class _Goto(BaseModel):
    """ПОЛЁТ В ТОЧКУ"""

    model_config = ConfigDict(extra="forbid")

    lat: float
    lon: float
    alt: float
    yaw: float


# Пример использования
# _Goto.model_validate({"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})


class _OffboardSetpoint(BaseModel):
    """УСТАВКА ДВИЖЕНИЯ NED"""

    model_config = ConfigDict(extra="forbid")

    north: float
    east: float
    down: float
    yaw: float


# Пример использования
# _OffboardSetpoint.model_validate({"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0})


class _Waypoint(BaseModel):
    """ТОЧКА МАРШРУТА МИССИИ"""

    model_config = ConfigDict(extra="forbid")

    lat: float
    lon: float
    alt: float
    speed: float | None = None


# Пример использования
# _Waypoint.model_validate({"lat": 61.0, "lon": 69.0, "alt": 100.0})


class _MissionUpload(BaseModel):
    """ЗАГРУЗКА МАРШРУТА БОРТУ"""

    model_config = ConfigDict(extra="forbid")

    waypoints: list[_Waypoint] = Field(min_length=1)


# Пример использования
# _MissionUpload.model_validate({"waypoints": [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]})


class _ParamSet(BaseModel):
    """ЗАПИСЬ ПАРАМЕТРА БОРТА"""

    model_config = ConfigDict(extra="forbid")

    name: str
    value: bool | int | float


# Пример использования
# _ParamSet.model_validate({"name": "MPC_XY_VEL_MAX", "value": 12.0})


class _ParamGet(BaseModel):
    """ЧТЕНИЕ ПАРАМЕТРА БОРТА"""

    model_config = ConfigDict(extra="forbid")

    name: str
    type: str | None = None


# Пример использования
# _ParamGet.model_validate({"name": "MPC_XY_VEL_MAX"})


_PARAM_MODELS: dict[str, type[BaseModel]] = {
    "arm": _NoParams,
    "disarm": _NoParams,
    "takeoff": _NoParams,
    "land": _NoParams,
    "return": _NoParams,
    "mission_start": _NoParams,
    "mission_pause": _NoParams,
    "mission_clear": _NoParams,
    "offboard_start": _NoParams,
    "offboard_stop": _NoParams,
    "param_get_all": _NoParams,
    "goto": _Goto,
    "offboard_position": _OffboardSetpoint,
    "offboard_velocity": _OffboardSetpoint,
    "mission_upload": _MissionUpload,
    "param_set": _ParamSet,
    "param_get": _ParamGet,
}


# Валидация команды
def validate_command(command: str, params: dict) -> dict:
    model = _PARAM_MODELS.get(command)
    if model is None:
        raise UnknownCommand(command)
    return model.model_validate(params).model_dump(exclude_none=True)


# Пример использования
# params = validate_command("goto", {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})
