import asyncio
import json

from commands import Command
from main import handle_message


class FakePool:
    def __init__(self) -> None:
        self.routed: list = []

    async def route(self, cmd: Command) -> bool:
        self.routed.append(cmd)
        return True


# Валидная команда маршрутизируется
def test_handle_message_routes() -> None:
    pool = FakePool()
    body = json.dumps({"aircraft_id": "2", "command": "arm", "params": {}}).encode()
    asyncio.run(handle_message(pool, body))
    assert pool.routed == [Command("2", "arm", {})]


# Мусор игнорируется без падения
def test_handle_message_ignores_garbage() -> None:
    pool = FakePool()
    asyncio.run(handle_message(pool, b"not-json"))
    assert pool.routed == []
