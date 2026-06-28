import asyncio

from commands import Command
from config import Config
from discovery import BoardInfo
from pool import MavsdkPool


def _cfg(backoff_base: float = 0.5, backoff_max: float = 30.0) -> Config:
    return Config(
        system_address="udpin://0.0.0.0:14540",
        ingestion_ws_url="ws://x/ws",
        rabbitmq_url="amqp://x",
        commands_queue="commands.mavlink",
        gnss_min_fix=3,
        gnss_min_satellites=6,
        egress_buffer_size=1000,
        egress_backoff_base=backoff_base,
        egress_backoff_max=backoff_max,
        boards=[],
        mavsdk_server_base_port=50051,
        metrics_port=9100,
    )


class FakeEgress:
    def __init__(self) -> None:
        self.sent: list = []

    async def send(self, payload) -> None:
        self.sent.append(payload)


class FakeMetrics:
    def __init__(self) -> None:
        self.events: list = []
        self.misses = 0

    def set_connected(self, aircraft_id: str, connected: bool) -> None:
        self.events.append((aircraft_id, connected))

    def routing_miss(self) -> None:
        self.misses += 1


class FakeClient:
    def __init__(self) -> None:
        self.calls: list = []

    async def arm(self) -> None:
        self.calls.append(("arm",))


class StreamingClient:
    def __init__(self, frames: list) -> None:
        self._frames = frames

    async def telemetry(self, cfg):
        for frame in self._frames:
            yield frame


class StoppingClient:
    def __init__(self, frames: list, pool: "MavsdkPool") -> None:
        self._frames = frames
        self._pool = pool

    async def telemetry(self, cfg):
        for frame in self._frames:
            yield frame
        self._pool.stop()


# Команда уходит подключённому борту
def test_route_hits_connected_board() -> None:
    pool = MavsdkPool(None, FakeEgress(), FakeMetrics(), _cfg())
    slot = pool.add_board(BoardInfo("2", "addr", 50053))
    client = FakeClient()
    slot.client = client
    slot.connected = True
    ok = asyncio.run(pool.route(Command("2", "arm", {})))
    assert ok is True
    assert client.calls == [("arm",)]


# Неизвестный id — промах
def test_route_miss_unknown_id() -> None:
    metrics = FakeMetrics()
    pool = MavsdkPool(None, FakeEgress(), metrics, _cfg())
    ok = asyncio.run(pool.route(Command("99", "arm", {})))
    assert ok is False
    assert metrics.misses == 1


# Борт не подключён — промах
def test_route_miss_disconnected_board() -> None:
    metrics = FakeMetrics()
    pool = MavsdkPool(None, FakeEgress(), metrics, _cfg())
    pool.add_board(BoardInfo("2", "addr", 50053))
    ok = asyncio.run(pool.route(Command("2", "arm", {})))
    assert ok is False
    assert metrics.misses == 1


# Телеметрия льётся в egress
def test_serve_once_streams_to_egress() -> None:
    egress = FakeEgress()
    metrics = FakeMetrics()

    async def factory(info):
        return StreamingClient(["f1", "f2"])

    pool = MavsdkPool(factory, egress, metrics, _cfg())
    slot = pool.add_board(BoardInfo("1", "addr", 50052))
    asyncio.run(pool._serve_once(slot))
    assert egress.sent == ["f1", "f2"]
    assert metrics.events[0] == ("1", True)
    assert metrics.events[-1] == ("1", False)
    assert slot.connected is False


# Сбой коннекта не роняет
def test_serve_once_connect_failure() -> None:
    egress = FakeEgress()
    metrics = FakeMetrics()

    async def factory(info):
        raise OSError("борт выключен")

    pool = MavsdkPool(factory, egress, metrics, _cfg())
    slot = pool.add_board(BoardInfo("1", "addr", 50052))
    asyncio.run(pool._serve_once(slot))
    assert egress.sent == []
    assert slot.connected is False
    assert metrics.events[-1] == ("1", False)


# Hot-join: падение → ретрай → подключение
def test_serve_board_retries_until_connected() -> None:
    egress = FakeEgress()
    metrics = FakeMetrics()
    holder: dict = {}
    attempts = {"n": 0}

    async def factory(info):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise OSError("борт выключен")
        return StoppingClient(["f1"], holder["pool"])

    pool = MavsdkPool(factory, egress, metrics, _cfg(backoff_base=0.0, backoff_max=0.0))
    holder["pool"] = pool
    slot = pool.add_board(BoardInfo("1", "addr", 50052))
    asyncio.run(pool._serve_board(slot))
    assert attempts["n"] == 2
    assert egress.sent == ["f1"]
    assert ("1", True) in metrics.events
