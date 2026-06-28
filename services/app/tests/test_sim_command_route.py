import numpy as np
import pytest
from rasterio.transform import Affine

from app.modules.simulation.manager import SimManager
from app.modules.simulation.scene import TileScene
from app.modules.simulation.drone import MockDrone
from app.modules.simulation.schemas import CommandIn, WaypointIn


# Сцена-плоскость
def _scene() -> TileScene:
    return TileScene("flat", np.zeros((40, 40)), Affine(10, 0, 0, 0, -10, 0), "", 10.0)


# Борт в менеджере
def _put_drone(manager: SimManager, drone_id: str) -> MockDrone:
    scene = _scene()
    drone = MockDrone(drone_id, scene, (5.0, 5.0), 20.0, 1000.0)
    manager._drones[drone_id] = drone
    return drone


# goto строит маршрут
async def test_command_goto_returns_route(tmp_path) -> None:
    manager = SimManager(tmp_path)
    drone = _put_drone(manager, "uav-1")
    route = await manager.command(
        "uav-1", CommandIn(type="goto", waypoints=[WaypointIn(row=30, col=30)])
    )
    assert route[0] == [5.0, 5.0]
    assert route[-1] == [30.0, 30.0]
    assert drone._waypoints[-1] == (30.0, 30.0)


# rtl ведёт домой
async def test_command_rtl_routes_home(tmp_path) -> None:
    manager = SimManager(tmp_path)
    drone = _put_drone(manager, "uav-1")
    drone.row, drone.col = 30.0, 30.0
    route = await manager.command("uav-1", CommandIn(type="rtl"))
    assert route[-1] == [5.0, 5.0]


# stop без маршрута
async def test_command_stop_empty(tmp_path) -> None:
    manager = SimManager(tmp_path)
    _put_drone(manager, "uav-1")
    assert await manager.command("uav-1", CommandIn(type="stop")) == []


# неизвестный борт
async def test_command_unknown_drone(tmp_path) -> None:
    manager = SimManager(tmp_path)
    assert await manager.command("nope", CommandIn(type="goto", waypoints=[WaypointIn(row=1, col=1)])) == []
