import json

import pytest

from app.modules.telemetry.consumer import broadcast_solved
from app.modules.telemetry.manager import manager


class _FakeWS:
    def __init__(self) -> None:
        self.sent: list = []

    async def send_json(self, payload: object) -> None:
        self.sent.append(payload)


@pytest.mark.asyncio
async def test_broadcast_solved_pushes_to_clients() -> None:
    ws = _FakeWS()
    manager.register(ws)
    try:
        await broadcast_solved(json.dumps({"aircraft_id": "uav-1"}).encode())
        assert ws.sent == [{"aircraft_id": "uav-1"}]
    finally:
        manager.unregister(ws)


@pytest.mark.asyncio
async def test_broadcast_solved_ignores_bad_json() -> None:
    ws = _FakeWS()
    manager.register(ws)
    try:
        await broadcast_solved(b"nope")
        assert ws.sent == []
    finally:
        manager.unregister(ws)
