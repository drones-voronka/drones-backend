from __future__ import annotations

import math

import numpy as np

from app.modules.simulation.scene import TileScene


class MockDrone:
    """МОК-БОРТ ПО WAYPOINTS"""

    def __init__(
        self,
        aircraft_id: str,
        scene: TileScene,
        start: tuple[float, float],
        speed: float,
        baro_alt: float,
        noise_m: float = 0.0,
        seed: int = 0,
        arrive_eps: float = 0.5,
    ) -> None:
        self.aircraft_id = aircraft_id
        self.scene = scene
        self.row, self.col = start
        self.home = (float(start[0]), float(start[1]))
        self.speed = speed
        self.baro_alt = baro_alt
        self.noise_m = noise_m
        self.arrive_eps = arrive_eps
        self.heading_imu = 0.0
        self.speed_imu = 0.0
        self._waypoints: list[tuple[float, float]] = []
        self._rng = np.random.default_rng(seed)

    # Назначить маршрут
    def set_waypoints(self, waypoints: list[tuple[float, float]]) -> None:
        self._waypoints = [(float(r), float(c)) for r, c in waypoints]

    # Вернуть домой
    def return_home(self) -> None:
        self._waypoints = [self.home]

    # Текущая позиция
    @property
    def position(self) -> tuple[float, float]:
        return (self.row, self.col)

    # Маршрут пройден
    @property
    def arrived(self) -> bool:
        return not self._waypoints

    # Шаг полёта
    def step(self, dt: float) -> None:
        if not self._waypoints:
            self.speed_imu = 0.0
            return
        target = self._waypoints[0]
        drow = target[0] - self.row
        dcol = target[1] - self.col
        dist = math.hypot(drow, dcol)
        if dist <= self.arrive_eps:
            self.row, self.col = target
            self.heading_imu = math.degrees(math.atan2(dcol, -drow)) % 360.0
            self._waypoints.pop(0)
            self.speed_imu = 0.0 if not self._waypoints else self.speed
            return
        self.heading_imu = math.degrees(math.atan2(dcol, -drow)) % 360.0
        self.speed_imu = self.speed
        cells = (self.speed * dt) / self.scene.res_m
        ratio = min(1.0, cells / dist)
        self.row += drow * ratio
        self.col += dcol * ratio

    # Радиовысотомер
    def radar_alt(self) -> float:
        clean = self.baro_alt - self.scene.height(self.row, self.col)
        if self.noise_m:
            clean += float(self._rng.normal(0.0, self.noise_m))
        return clean

    # Телеметрия борта
    def telemetry(self, ts: float, gnss_available: bool) -> dict:
        return {
            "aircraft_id": self.aircraft_id,
            "ts": ts,
            "baro_alt": self.baro_alt,
            "radar_alt": self.radar_alt(),
            "heading_imu": self.heading_imu,
            "speed_imu": self.speed_imu,
            "gnss_available": gnss_available,
            "truth": {"row": self.row, "col": self.col},
        }


# Пример использования
# drone = MockDrone("uav-1", scene, start=scene.center, speed=30.0, baro_alt=3000.0)
# drone.set_waypoints([(40.0, 200.0), (180.0, 220.0)])
# drone.step(0.2)
# msg = drone.telemetry(ts=0.2, gnss_available=False)
