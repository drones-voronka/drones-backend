import asyncio
import json
import os

import aio_pika
import redis.asyncio as aioredis
from prometheus_client import start_http_server

from navcore import NavCore
from pipeline import process_message

RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://bespilotki:bespilotki@rabbitmq:5672/")
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9100"))
RAW_QUEUE = "telemetry.raw"
SOLVED_QUEUE = "telemetry.solved"
_STATE_PREFIX = "nav:state:"
_TTL_SECONDS = 30


# Публикация решения
async def _publish_solution(
    channel: aio_pika.abc.AbstractChannel,
    redis_client: aioredis.Redis,
    solved: dict,
) -> None:
    body = json.dumps(solved)
    await redis_client.set(f"{_STATE_PREFIX}{solved['aircraft_id']}", body, ex=_TTL_SECONDS)
    await channel.default_exchange.publish(
        aio_pika.Message(
            body.encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        ),
        routing_key=SOLVED_QUEUE,
    )


# Цикл обработки
async def main() -> None:
    start_http_server(METRICS_PORT)
    navcore = NavCore()
    redis_client = aioredis.from_url(REDIS_URL, decode_responses=True)

    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    channel = await connection.channel()
    raw_queue = await channel.declare_queue(RAW_QUEUE, durable=True)
    await channel.declare_queue(SOLVED_QUEUE, durable=True)

    print(f"[worker] слушаю '{RAW_QUEUE}', метрики на :{METRICS_PORT}", flush=True)

    async with raw_queue.iterator() as it:
        async for message in it:
            async with message.process():
                solved = process_message(navcore, message.body)
                if solved is not None:
                    await _publish_solution(channel, redis_client, solved)


if __name__ == "__main__":
    asyncio.run(main())
