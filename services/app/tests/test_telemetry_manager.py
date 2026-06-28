import pytest

from app.modules.telemetry.manager import ConnectionManager


class _FakeWS:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list = []

    async def send_json(self, payload: object) -> None:
        if self.fail:
            raise RuntimeError("сокет закрыт")
        self.sent.append(payload)


@pytest.mark.asyncio
async def test_broadcast_reaches_all() -> None:
    manager = ConnectionManager()
    a, b = _FakeWS(), _FakeWS()
    manager.register(a)
    manager.register(b)
    await manager.broadcast({"x": 1})
    assert a.sent == [{"x": 1}]
    assert b.sent == [{"x": 1}]


@pytest.mark.asyncio
async def test_dead_socket_dropped() -> None:
    manager = ConnectionManager()
    good, dead = _FakeWS(), _FakeWS(fail=True)
    manager.register(good)
    manager.register(dead)
    await manager.broadcast({"x": 1})
    assert manager.count == 1
    assert good.sent == [{"x": 1}]
