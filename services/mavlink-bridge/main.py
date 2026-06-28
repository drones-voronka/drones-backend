import asyncio

import aio_pika

import commands
from config import Config
from discovery import BoardInfo, StaticDiscovery
from egress import Egress
from mavsdk_client import MavsdkClient
from metrics import BridgeMetrics, start_metrics_server
from pool import MavsdkPool


# Декод и маршрут
async def handle_message(pool: MavsdkPool, body: bytes) -> None:
    cmd = commands.decode_command(body)
    if cmd is not None:
        await pool.route(cmd)


# Петля команд
async def run_commands(pool: MavsdkPool, cfg: Config) -> None:
    connection = await aio_pika.connect_robust(cfg.rabbitmq_url)
    channel = await connection.channel()
    queue = await channel.declare_queue(cfg.commands_queue, durable=True)
    async with queue.iterator() as it:
        async for message in it:
            async with message.process():
                await handle_message(pool, message.body)


# Запуск моста
async def main() -> None:
    cfg = Config.from_env()
    metrics = BridgeMetrics()
    start_metrics_server(cfg.metrics_port)
    egress = Egress(
        cfg.ingestion_ws_url,
        buffer_size=cfg.egress_buffer_size,
        backoff_base=cfg.egress_backoff_base,
        backoff_max=cfg.egress_backoff_max,
    )
    await egress.connect()

    # Фабрика клиента
    async def _connect(info: BoardInfo) -> MavsdkClient:
        return await MavsdkClient.connect(cfg, info.aircraft_id, info.system_address, info.server_port)

    pool = MavsdkPool(_connect, egress, metrics, cfg)
    print("[mavlink-bridge] пул запущен", flush=True)
    await asyncio.gather(pool.run(StaticDiscovery(cfg.boards)), run_commands(pool, cfg))


if __name__ == "__main__":
    asyncio.run(main())
