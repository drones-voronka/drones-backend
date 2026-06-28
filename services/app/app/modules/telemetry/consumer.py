import json

from app.core.messaging import consumer
from app.modules.telemetry.manager import manager


# Рассылка решения
async def broadcast_solved(body: bytes) -> None:
    try:
        solution = json.loads(body)
    except (ValueError, TypeError):
        return
    await manager.broadcast(solution)


# Потребление решений
async def consume_solved() -> None:
    await consumer.connect()
    await consumer.consume("telemetry.solved", broadcast_solved)
