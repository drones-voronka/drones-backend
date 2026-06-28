from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.cache import state_cache
from app.modules.telemetry.manager import manager

router = APIRouter(tags=["telemetry"])


# Снимок состояний
async def snapshot() -> list[dict]:
    return await state_cache.list_states()


# Поток телеметрии
@router.websocket("/ws/telemetry")
async def telemetry_stream(ws: WebSocket) -> None:
    await ws.accept()
    await ws.send_json(await snapshot())
    manager.register(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.unregister(ws)
