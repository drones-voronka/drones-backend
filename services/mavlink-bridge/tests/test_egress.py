import asyncio
import json

from egress import Egress, backoff_delay, encode


# Сериализация
def test_encode_roundtrip() -> None:
    payload = {"aircraft_id": "1", "gnss": None}
    assert json.loads(encode(payload)) == payload


# Backoff растёт и упирается в потолок
def test_backoff_delay_sequence() -> None:
    assert backoff_delay(0, 0.5, 30.0) == 0.5
    assert backoff_delay(1, 0.5, 30.0) == 1.0
    assert backoff_delay(3, 0.5, 30.0) == 4.0
    assert backoff_delay(20, 0.5, 30.0) == 30.0


class FakeConn:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, data: str) -> None:
        self.sent.append(data)


class BrokenConn:
    async def send(self, data: str) -> None:
        raise OSError("broken pipe")


# Отправка при живом соединении
def test_send_forwards_to_conn() -> None:
    eg = Egress("ws://ingestion:8080/ws")
    eg._conn = FakeConn()
    asyncio.run(eg.send({"aircraft_id": "1"}))
    assert json.loads(eg._conn.sent[0]) == {"aircraft_id": "1"}
    assert len(eg._buffer) == 0


# Разрыв при отправке → кадр буферится, не теряется
def test_send_buffers_on_failure() -> None:
    eg = Egress("ws://ingestion:8080/ws")
    eg._conn = BrokenConn()
    async def _run() -> None:
        await eg.send({"aircraft_id": "1"})
        await eg.close()
    asyncio.run(_run())
    assert list(eg._buffer) == [{"aircraft_id": "1"}]
    assert eg._conn is None


# Флаш отдаёт буфер по порядку
def test_flush_drains_in_order() -> None:
    eg = Egress("ws://ingestion:8080/ws")
    eg._buffer.append({"n": 1})
    eg._buffer.append({"n": 2})
    eg._conn = FakeConn()
    asyncio.run(eg._flush())
    assert [json.loads(s) for s in eg._conn.sent] == [{"n": 1}, {"n": 2}]
    assert len(eg._buffer) == 0


# Overflow роняет старейший
def test_buffer_drops_oldest_on_overflow() -> None:
    eg = Egress("ws://ingestion:8080/ws", buffer_size=2)
    eg._conn = None
    for i in range(3):
        eg._buffer.append({"n": i})
    assert list(eg._buffer) == [{"n": 1}, {"n": 2}]


# Реконнект переживает сбой
def test_reconnect_survives_unexpected_error() -> None:
    eg = Egress("ws://ingestion:8080/ws", backoff_base=0.0, backoff_max=0.0)
    eg._buffer.append({"n": 1})
    attempts = {"n": 0}

    async def fake_connect() -> None:
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("boom")
        eg._conn = FakeConn()

    eg.connect = fake_connect  # type: ignore[method-assign]

    async def _run() -> None:
        await eg._reconnect()

    asyncio.run(_run())
    assert attempts["n"] == 2
    assert isinstance(eg._conn, FakeConn)
    assert [json.loads(s) for s in eg._conn.sent] == [{"n": 1}]
    assert len(eg._buffer) == 0
