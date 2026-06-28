from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from app import demo_data
from app.modules.simulation.planner import TerrainPlanner
from app.modules.simulation.scene import TileScene
from app.modules.simulation.schemas import GnssLoss

if TYPE_CHECKING:
    from app.modules.simulation.manager import SimManager

logger = logging.getLogger(__name__)

DEMO_GNSS_LOSS: GnssLoss = GnssLoss(from_s=30.0, to_s=90.0)


# Якоря патруля
def patrol_anchors(scene: TileScene) -> list[tuple[float, float]]:
    rows, cols = scene.shape
    pts = [
        (0.25 * rows, 0.25 * cols),
        (0.25 * rows, 0.75 * cols),
        (0.75 * rows, 0.75 * cols),
        (0.75 * rows, 0.25 * cols),
    ]
    return [*pts, pts[0]]


# Бутстрап демо-парка
async def bootstrap_demo(
    manager: SimManager, *, planner_cls: type[TerrainPlanner] = TerrainPlanner
) -> dict[str, list]:
    patrol_routes: dict[str, list] = {}
    for drone in demo_data.DRONES:
        tile = demo_data.OPERATOR_TILES[drone["operator"]]
        try:
            scene = manager.scene_for(tile)
        except FileNotFoundError:
            logger.warning("демо: тайл не найден %s", tile)
            continue
        start = scene.center
        if drone["mode"] == "patrol":
            planner = planner_cls(scene)
            route = await asyncio.to_thread(planner.plan_route, start, patrol_anchors(scene))
            await manager.start_named_flight(
                drone["id"], tile, route, group=drone["operator"],
                gnss_loss=DEMO_GNSS_LOSS, start=start, speed=40.0, noise_m=0.6,
            )
            patrol_routes[drone["id"]] = route
        else:
            await manager.start_named_flight(
                drone["id"], tile, [], group=drone["operator"], start=start,
                speed=40.0, noise_m=0.6,
            )
    return patrol_routes


# Цикл стенда
async def run_demo(
    manager: SimManager, *, planner_cls: type[TerrainPlanner] = TerrainPlanner, interval: float = 2.0
) -> None:
    routes = await bootstrap_demo(manager, planner_cls=planner_cls)
    while True:
        await asyncio.sleep(interval)
        for drone_id, route in routes.items():
            manager.rearm(drone_id, list(route))
