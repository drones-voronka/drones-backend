import asyncio
import json

from commands import Command, decode_command, dispatch


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def arm(self) -> None:
        self.calls.append(("arm",))

    async def goto(self, lat: float, lon: float, alt: float, yaw: float) -> None:
        self.calls.append(("goto", lat, lon, alt, yaw))


# Валидное тело
def test_decode_valid() -> None:
    body = json.dumps({"aircraft_id": "1", "command": "arm", "params": {}}).encode()
    cmd = decode_command(body)
    assert cmd == Command("1", "arm", {})


# Битый JSON
def test_decode_bad_json() -> None:
    assert decode_command(b"not-json") is None


# Нет обязательных полей
def test_decode_missing_fields() -> None:
    assert decode_command(b'{"command": "arm"}') is None


# arm роутится в клиент
def test_dispatch_arm() -> None:
    client = FakeClient()
    ok = asyncio.run(dispatch(client, Command("1", "arm", {})))
    assert ok is True
    assert client.calls == [("arm",)]


# goto прокидывает параметры
def test_dispatch_goto() -> None:
    client = FakeClient()
    params = {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}
    ok = asyncio.run(dispatch(client, Command("1", "goto", params)))
    assert ok is True
    assert client.calls == [("goto", 61.0, 69.0, 100.0, 0.0)]


# Неизвестная команда
def test_dispatch_unknown() -> None:
    client = FakeClient()
    ok = asyncio.run(dispatch(client, Command("1", "explode", {})))
    assert ok is False
    assert client.calls == []


# Битые параметры — drop
def test_dispatch_goto_missing_params_dropped() -> None:
    client = FakeClient()
    ok = asyncio.run(dispatch(client, Command("1", "goto", {})))
    assert ok is False
    assert client.calls == []


class SeamClient:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def mission_upload(self, waypoints: list[dict]) -> None:
        self.calls.append(("mission_upload", waypoints))

    async def mission_start(self) -> None:
        self.calls.append(("mission_start",))

    async def offboard_start(self) -> None:
        self.calls.append(("offboard_start",))

    async def offboard_velocity(self, north, east, down, yaw) -> None:
        self.calls.append(("offboard_velocity", north, east, down, yaw))

    async def offboard_position(self, north, east, down, yaw) -> None:
        self.calls.append(("offboard_position", north, east, down, yaw))

    async def param_set(self, name, value) -> None:
        self.calls.append(("param_set", name, value))

    async def param_get_all(self) -> None:
        self.calls.append(("param_get_all",))


# Загрузка миссии роутится
def test_dispatch_mission_upload() -> None:
    client = SeamClient()
    wps = [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]
    ok = asyncio.run(dispatch(client, Command("1", "mission_upload", {"waypoints": wps})))
    assert ok is True
    assert client.calls == [("mission_upload", wps)]


# Старт миссии
def test_dispatch_mission_start() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "mission_start", {})))
    assert ok is True
    assert client.calls == [("mission_start",)]


# offboard_velocity прокидывает поля
def test_dispatch_offboard_velocity() -> None:
    client = SeamClient()
    params = {"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0}
    ok = asyncio.run(dispatch(client, Command("1", "offboard_velocity", params)))
    assert ok is True
    assert client.calls == [("offboard_velocity", 2.0, 0.0, 0.0, 30.0)]


# Старт offboard
def test_dispatch_offboard_start() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "offboard_start", {})))
    assert ok is True
    assert client.calls == [("offboard_start",)]


# Запись параметра
def test_dispatch_param_set() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "param_set", {"name": "MPC_XY_VEL_MAX", "value": 12.0})))
    assert ok is True
    assert client.calls == [("param_set", "MPC_XY_VEL_MAX", 12.0)]


# Все параметры
def test_dispatch_param_get_all() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "param_get_all", {})))
    assert ok is True
    assert client.calls == [("param_get_all",)]


# Битый setpoint
def test_dispatch_offboard_velocity_missing_field() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "offboard_velocity", {"north": 1.0})))
    assert ok is False
