import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    """КОМАНДА ОПЕРАТОРА БОРТУ"""

    aircraft_id: str
    name: str
    params: dict


# Команда → вызов
async def _arm(client, _params: dict) -> None:
    await client.arm()


async def _disarm(client, _params: dict) -> None:
    await client.disarm()


async def _takeoff(client, _params: dict) -> None:
    await client.takeoff()


async def _land(client, _params: dict) -> None:
    await client.land()


async def _return(client, _params: dict) -> None:
    await client.return_to_launch()


async def _goto(client, params: dict) -> None:
    await client.goto(params["lat"], params["lon"], params["alt"], params["yaw"])


# Загрузка миссии
async def _mission_upload(client, params: dict) -> None:
    await client.mission_upload(params["waypoints"])


# Старт миссии
async def _mission_start(client, _params: dict) -> None:
    await client.mission_start()


# Пауза миссии
async def _mission_pause(client, _params: dict) -> None:
    await client.mission_pause()


# Очистка миссии
async def _mission_clear(client, _params: dict) -> None:
    await client.mission_clear()


# Старт режима offboard
async def _offboard_start(client, _params: dict) -> None:
    await client.offboard_start()


# Стоп режима offboard
async def _offboard_stop(client, _params: dict) -> None:
    await client.offboard_stop()


# Позиция в offboard
async def _offboard_position(client, params: dict) -> None:
    await client.offboard_position(params["north"], params["east"], params["down"], params["yaw"])


# Скорость в offboard
async def _offboard_velocity(client, params: dict) -> None:
    await client.offboard_velocity(params["north"], params["east"], params["down"], params["yaw"])


# Установка параметра
async def _param_set(client, params: dict) -> None:
    await client.param_set(params["name"], params["value"])


# Получение параметра
async def _param_get(client, params: dict) -> None:
    await client.param_get(params["name"], params.get("type", "float"))


# Все параметры
async def _param_get_all(client, _params: dict) -> None:
    await client.param_get_all()


_HANDLERS = {
    "arm": _arm,
    "disarm": _disarm,
    "takeoff": _takeoff,
    "land": _land,
    "return": _return,
    "goto": _goto,
    "mission_upload": _mission_upload,
    "mission_start": _mission_start,
    "mission_pause": _mission_pause,
    "mission_clear": _mission_clear,
    "offboard_start": _offboard_start,
    "offboard_stop": _offboard_stop,
    "offboard_position": _offboard_position,
    "offboard_velocity": _offboard_velocity,
    "param_set": _param_set,
    "param_get": _param_get,
    "param_get_all": _param_get_all,
}


# Декод тела
def decode_command(body: bytes) -> Command | None:
    try:
        raw = json.loads(body)
    except (ValueError, TypeError):
        return None
    if not isinstance(raw, dict) or "aircraft_id" not in raw or "command" not in raw:
        return None
    return Command(str(raw["aircraft_id"]), str(raw["command"]), raw.get("params") or {})


# Исполнение
async def dispatch(client, cmd: Command) -> bool:
    handler = _HANDLERS.get(cmd.name)
    if handler is None:
        return False
    try:
        await handler(client, cmd.params)
    except Exception as exc:
        print(f"[mavlink-bridge] команда {cmd.name!r} отклонена: {exc}", flush=True)
        return False
    return True


# Пример использования
example = Command("uav-1", "arm", {})
