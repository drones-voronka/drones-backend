import asyncio
import contextlib

import numpy as np
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.modules.simulation.manager import SimManager
from app.modules.simulation.schemas import (
    CommandIn,
    FlightAck,
    FlightCommandAck,
    FlightStartIn,
    SwarmAck,
    SwarmStartIn,
    TileOut,
)

router = APIRouter(prefix="/simulation", tags=["simulation"])
sim_manager = SimManager(settings.dem_tiles_dir)


# Список тайлов
@router.get("/tiles", response_model=list[TileOut], summary="Доступные DEM-тайлы для демо")
async def tiles() -> list[dict]:
    return sim_manager.list_tiles()


# Высоты тайла
@router.get("/tiles/{name}/heights", summary="Сетка высот тайла для фона карты")
async def tile_heights(name: str) -> dict:
    try:
        scene = sim_manager._scene(name)
    except FileNotFoundError as exc:
        raise HTTPException(404, "тайл не найден") from exc
    heights = scene.heights
    rows, cols = heights.shape
    step = max(1, (max(rows, cols) + 255) // 256)
    grid = heights[::step, ::step]
    finite = grid[np.isfinite(grid)]
    z_min = float(finite.min()) if finite.size else 0.0
    z_max = float(finite.max()) if finite.size else 0.0
    values = np.where(np.isfinite(grid), grid, None).tolist()
    out_rows, out_cols = grid.shape
    return {
        "name": name,
        "rows": int(out_rows),
        "cols": int(out_cols),
        "src_rows": int(rows),
        "src_cols": int(cols),
        "z_min": z_min,
        "z_max": z_max,
        "heights": values,
    }


# Старт полёта
@router.post("/flights", response_model=FlightAck, summary="Запустить мок-полёт по waypoints")
async def start_flight(params: FlightStartIn) -> dict:
    await sim_manager.start_flight(params)
    return {"status": "started", "drone_id": params.drone_id}


# Команда борту
@router.post(
    "/flights/{drone_id}/command",
    response_model=FlightCommandAck,
    summary="Команда: goto/rtl/stop",
)
async def command(drone_id: str, cmd: CommandIn) -> dict:
    route = await sim_manager.command(drone_id, cmd)
    return {"status": "ok", "drone_id": drone_id, "route": route}


# Поток телеметрии
@router.websocket("/ws/{drone_id}")
async def stream(websocket: WebSocket, drone_id: str) -> None:
    await websocket.accept()
    queue = sim_manager.queue_for(drone_id)
    receiver = asyncio.create_task(websocket.receive_text())
    try:
        while True:
            getter = asyncio.create_task(queue.get())
            done, _ = await asyncio.wait({getter, receiver}, return_when=asyncio.FIRST_COMPLETED)
            if receiver in done:
                getter.cancel()
                break
            await websocket.send_json(getter.result())
    except WebSocketDisconnect:
        pass
    finally:
        receiver.cancel()
        with contextlib.suppress(Exception):
            await receiver


# Старт роя
@router.post("/swarm", response_model=SwarmAck, summary="Запустить рой звеньями")
async def start_swarm(params: SwarmStartIn) -> dict:
    return await sim_manager.start_swarm(params)


# Поток роя
@router.websocket("/swarm/ws")
async def swarm_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    sim_manager.register_swarm(websocket)
    try:
        while True:
            msg = await websocket.receive_json()
            if isinstance(msg, dict) and "focus" in msg:
                sim_manager.set_focus(msg["focus"])
    except WebSocketDisconnect:
        pass
    finally:
        sim_manager.unregister_swarm(websocket)


# Пример использования
# app.include_router(router)
# POST /simulation/flights {drone_id, tile, waypoints, gnss_loss}
# WS  /simulation/ws/{drone_id}
# POST /simulation/swarm {groups: [...]}
# WS  /simulation/swarm/ws
