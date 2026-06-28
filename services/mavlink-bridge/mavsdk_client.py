import asyncio
import time
from collections.abc import AsyncIterator

from mavsdk import System
from mavsdk.offboard import PositionNedYaw, VelocityNedYaw
from mavsdk.mission import MissionPlan
from mavsdk.param import AllParams

import mapper
from config import Config


class MavsdkClient:
    """КЛИЕНТ MAVSDK ДЛЯ БОРТА"""

    def __init__(self, system: System, aircraft_id: str, cfg: Config) -> None:
        self._system = system
        self._aircraft_id = aircraft_id
        self._cfg = cfg
        self._latest = {
            "baro_alt": 0.0,
            "radar_alt": 0.0,
            "heading_imu": 0.0,
            "speed_imu": 0.0,
            "fix_type": 0,
            "num_satellites": 0,
        }

    # Подключение к серверу
    @classmethod
    async def connect(
        cls,
        cfg: Config,
        aircraft_id: str = "1",
        system_address: str | None = None,
        server_port: int = 50051,
    ) -> "MavsdkClient":
        address = system_address if system_address else cfg.system_address
        system = System(port=server_port)
        await system.connect(system_address=address)
        async for state in system.core.connection_state():
            if state.is_connected:
                break
        return cls(system, aircraft_id, cfg)

    # Завести моторы
    async def arm(self) -> None:
        await self._system.action.arm()

    # Снять моторы
    async def disarm(self) -> None:
        await self._system.action.disarm()

    # Взлёт
    async def takeoff(self) -> None:
        await self._system.action.takeoff()

    # Посадка
    async def land(self) -> None:
        await self._system.action.land()

    # Возврат домой
    async def return_to_launch(self) -> None:
        await self._system.action.return_to_launch()

    # Лететь в точку
    async def goto(self, lat: float, lon: float, alt: float, yaw: float) -> None:
        await self._system.action.goto_location(lat, lon, alt, yaw)

    # Загрузка миссии
    async def mission_upload(self, waypoints: list[dict]) -> None:
        items = mapper.build_mission_items(waypoints)
        await self._system.mission.upload_mission(MissionPlan(items))

    # Старт миссии
    async def mission_start(self) -> None:
        await self._system.mission.start_mission()

    # Пауза миссии
    async def mission_pause(self) -> None:
        await self._system.mission.pause_mission()

    # Очистка миссии
    async def mission_clear(self) -> None:
        await self._system.mission.clear_mission()

    # Старт offboard
    async def offboard_start(self) -> None:
        await self._system.offboard.set_position_ned(PositionNedYaw(0.0, 0.0, 0.0, 0.0))
        await self._system.offboard.start()

    # Стоп offboard
    async def offboard_stop(self) -> None:
        await self._system.offboard.stop()

    # Позиционный setpoint
    async def offboard_position(self, north: float, east: float, down: float, yaw: float) -> None:
        await self._system.offboard.set_position_ned(PositionNedYaw(north, east, down, yaw))

    # Скоростной setpoint
    async def offboard_velocity(self, north: float, east: float, down: float, yaw: float) -> None:
        await self._system.offboard.set_velocity_ned(VelocityNedYaw(north, east, down, yaw))

    # Запись параметра
    async def param_set(self, name: str, value: bool | int | float) -> None:
        if isinstance(value, bool) or isinstance(value, int):
            await self._system.param.set_param_int(name, int(value))
        else:
            await self._system.param.set_param_float(name, float(value))

    # Чтение параметра
    async def param_get(self, name: str, kind: str = "float") -> int | float:
        if kind == "int":
            return await self._system.param.get_param_int(name)
        return await self._system.param.get_param_float(name)

    # Все параметры
    async def param_get_all(self) -> AllParams:
        return await self._system.param.get_all_params()

    # Фоновое обновление
    async def _track_extras(self) -> None:
        async def _heading() -> None:
            try:
                async for h in self._system.telemetry.heading():
                    self._latest["heading_imu"] = h.heading_deg
            except Exception as exc:
                print(f"[mavlink-bridge] heading stream error: {exc}", flush=True)

        async def _velocity() -> None:
            try:
                async for v in self._system.telemetry.velocity_ned():
                    self._latest["speed_imu"] = (v.north_m_s ** 2 + v.east_m_s ** 2) ** 0.5
            except Exception as exc:
                print(f"[mavlink-bridge] velocity stream error: {exc}", flush=True)

        async def _gps() -> None:
            try:
                async for g in self._system.telemetry.gps_info():
                    self._latest["fix_type"] = int(g.fix_type.value)
                    self._latest["num_satellites"] = g.num_satellites
            except Exception as exc:
                print(f"[mavlink-bridge] gps stream error: {exc}", flush=True)

        await asyncio.gather(_heading(), _velocity(), _gps(), return_exceptions=True)

    # Поток телеметрии
    async def telemetry(self, cfg: Config) -> AsyncIterator[dict]:
        tracker = asyncio.create_task(self._track_extras())
        try:
            async for pos in self._system.telemetry.position():
                self._latest["baro_alt"] = pos.absolute_altitude_m
                self._latest["radar_alt"] = pos.relative_altitude_m
                available, gnss = mapper.gnss_state(
                    self._latest["fix_type"],
                    self._latest["num_satellites"],
                    pos.latitude_deg,
                    pos.longitude_deg,
                    min_fix=cfg.gnss_min_fix,
                    min_satellites=cfg.gnss_min_satellites,
                )
                yield mapper.build_telemetry(
                    aircraft_id=self._aircraft_id,
                    ts=time.time(),
                    baro_alt=self._latest["baro_alt"],
                    radar_alt=self._latest["radar_alt"],
                    heading_imu=self._latest["heading_imu"],
                    speed_imu=self._latest["speed_imu"],
                    gnss_available=available,
                    gnss=gnss,
                )
        finally:
            tracker.cancel()
            await asyncio.gather(tracker, return_exceptions=True)


# Пример использования
# cfg = Config.from_env()
# client = await MavsdkClient.connect(cfg, aircraft_id="1", system_address="udpin://0.0.0.0:14540", server_port=50051)
# async for frame in client.telemetry(cfg):
#     ...
