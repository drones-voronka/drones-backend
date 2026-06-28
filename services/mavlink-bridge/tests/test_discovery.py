import asyncio

from discovery import BoardInfo, StaticDiscovery


# Дескриптор неизменяем
def test_board_info_fields() -> None:
    info = BoardInfo("1", "udpin://0.0.0.0:14540", 50052)
    assert info.aircraft_id == "1"
    assert info.system_address == "udpin://0.0.0.0:14540"
    assert info.server_port == 50052


# Статика отдаёт seed
def test_static_discovery_yields_seed() -> None:
    seed = [BoardInfo("1", "a", 50052), BoardInfo("2", "b", 50053)]
    disc = StaticDiscovery(seed)

    async def _collect() -> list[BoardInfo]:
        return [info async for info in disc.boards()]

    assert asyncio.run(_collect()) == seed


# Пустой seed
def test_static_discovery_empty() -> None:
    async def _collect() -> list[BoardInfo]:
        return [info async for info in StaticDiscovery([]).boards()]

    assert asyncio.run(_collect()) == []
