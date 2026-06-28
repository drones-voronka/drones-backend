import asyncio
import contextlib
import json
from collections import deque

import websockets


# Сериализация кадра
def encode(payload: dict) -> str:
    return json.dumps(payload)


# Задержка бэкоффа
def backoff_delay(attempt: int, base: float, cap: float) -> float:
    return min(cap, base * 2 ** attempt)


class Egress:
    """ОТПРАВКА ТЕЛЕМЕТРИИ В INGESTION"""

    def __init__(
        self,
        url: str,
        *,
        buffer_size: int = 1000,
        backoff_base: float = 0.5,
        backoff_max: float = 30.0,
    ) -> None:
        self._url = url
        self._conn: object | None = None
        self._buffer: deque[dict] = deque(maxlen=buffer_size)
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._reconnecting: asyncio.Task[None] | None = None

    # Подключение
    async def connect(self) -> None:
        self._conn = await websockets.connect(self._url)

    # Отправка кадра
    async def send(self, payload: dict) -> None:
        self._buffer.append(payload)
        if self._conn is not None:
            await self._flush()
        else:
            self._ensure_reconnect()

    # Слив буфера
    async def _flush(self) -> None:
        while self._buffer and self._conn is not None:
            frame = self._buffer[0]
            try:
                await self._conn.send(encode(frame))
            except (websockets.ConnectionClosed, OSError):
                self._conn = None
                self._ensure_reconnect()
                return
            self._buffer.popleft()

    # Запуск реконнекта
    def _ensure_reconnect(self) -> None:
        if self._reconnecting is None or self._reconnecting.done():
            self._reconnecting = asyncio.create_task(self._reconnect())

    # Цикл реконнекта
    async def _reconnect(self) -> None:
        attempt = 0
        while self._conn is None:
            try:
                await self.connect()
                await self._flush()
            except Exception as exc:
                self._conn = None
                print(f"[mavlink-bridge] reconnect error: {exc}", flush=True)
                await asyncio.sleep(backoff_delay(attempt, self._backoff_base, self._backoff_max))
                attempt += 1

    # Закрытие
    async def close(self) -> None:
        if self._reconnecting is not None:
            self._reconnecting.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reconnecting
            self._reconnecting = None
        if self._conn is not None:
            await self._conn.close()
            self._conn = None


# Пример использования
# eg = Egress("ws://ingestion:8080/ws", buffer_size=1000)
# await eg.connect()
# await eg.send({"aircraft_id": "1"})
