import asyncio

import commands
from config import Config
from discovery import BoardInfo, Discovery
from egress import Egress, backoff_delay


class BoardSlot:
    """СЛОТ БОРТА В ПУЛЕ"""

    # Инициализация
    def __init__(self, info: BoardInfo) -> None:
        self.info = info
        self.client: object | None = None
        self.connected = False
        self.task: asyncio.Task[None] | None = None


# Пример использования
# slot = BoardSlot(BoardInfo("1", "udpin://0.0.0.0:14540", 50052))


class MavsdkPool:
    """ПУЛ ДРОНОВ ПО AIRCRAFT_ID"""

    # Инициализация
    def __init__(self, connect_factory, egress: Egress, metrics, cfg: Config) -> None:
        self._connect = connect_factory
        self._egress = egress
        self._metrics = metrics
        self._cfg = cfg
        self._boards: dict[str, BoardSlot] = {}
        self._running = True

    # Регистрация борта
    def add_board(self, info: BoardInfo) -> BoardSlot:
        slot = self._boards.get(info.aircraft_id)
        if slot is None:
            slot = BoardSlot(info)
            self._boards[info.aircraft_id] = slot
        return slot

    # Один цикл обслуживания
    async def _serve_once(self, slot: BoardSlot) -> None:
        try:
            slot.client = await self._connect(slot.info)
            slot.connected = True
            self._metrics.set_connected(slot.info.aircraft_id, True)
            print(f"[mavlink-bridge] борт {slot.info.aircraft_id} подключён", flush=True)
            async for frame in slot.client.telemetry(self._cfg):
                await self._egress.send(frame)
        except Exception as exc:
            print(f"[mavlink-bridge] борт {slot.info.aircraft_id} ошибка: {exc}", flush=True)
        finally:
            slot.connected = False
            self._metrics.set_connected(slot.info.aircraft_id, False)
            print(f"[mavlink-bridge] борт {slot.info.aircraft_id} отключён", flush=True)

    # Обслуживание борта
    async def _serve_board(self, slot: BoardSlot) -> None:
        attempt = 0
        while self._running:
            await self._serve_once(slot)
            if not self._running:
                break
            await asyncio.sleep(
                backoff_delay(attempt, self._cfg.egress_backoff_base, self._cfg.egress_backoff_max)
            )
            attempt += 1

    # Запуск пула
    async def run(self, discovery: Discovery) -> None:
        async for info in discovery.boards():
            slot = self.add_board(info)
            if slot.task is None:
                slot.task = asyncio.create_task(self._serve_board(slot))
        await asyncio.gather(*(s.task for s in self._boards.values() if s.task is not None))

    # Остановка
    def stop(self) -> None:
        self._running = False

    # Маршрутизация команды
    async def route(self, cmd: commands.Command) -> bool:
        slot = self._boards.get(cmd.aircraft_id)
        if slot is None or not slot.connected:
            print(f"[mavlink-bridge] нет борта {cmd.aircraft_id} для {cmd.name!r}", flush=True)
            self._metrics.routing_miss()
            return False
        return await commands.dispatch(slot.client, cmd)


# Пример использования
# pool = MavsdkPool(connect_factory, egress, metrics, cfg)
# await pool.run(StaticDiscovery(cfg.boards))
