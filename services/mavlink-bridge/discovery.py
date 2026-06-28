from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class BoardInfo:
    """ДЕСКРИПТОР БОРТА РОЯ"""

    aircraft_id: str
    system_address: str
    server_port: int


# Пример использования
# info = BoardInfo("1", "udpin://0.0.0.0:14540", 50052)


class Discovery(Protocol):
    """ИСТОЧНИК СОСТАВА РОЯ"""

    # Перебор бортов
    def boards(self) -> AsyncIterator[BoardInfo]: ...


# Пример использования
# async for info in discovery.boards():
#     ...


class StaticDiscovery:
    """СТАТИЧЕСКИЙ СОСТАВ РОЯ"""

    # Инициализация
    def __init__(self, boards: list[BoardInfo]) -> None:
        self._boards = boards

    # Перебор бортов
    async def boards(self) -> AsyncIterator[BoardInfo]:
        for info in self._boards:
            yield info


# Пример использования
# disc = StaticDiscovery([BoardInfo("1", "udpin://0.0.0.0:14540", 50052)])
