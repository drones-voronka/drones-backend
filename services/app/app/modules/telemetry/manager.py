from fastapi import WebSocket


class ConnectionManager:
    """РЕЕСТР WS-ПОДКЛЮЧЕНИЙ ОПЕРАТОРОВ"""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    # Регистрация сокета
    def register(self, ws: WebSocket) -> None:
        self._connections.add(ws)

    # Снятие сокета
    def unregister(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    # Число подключений
    @property
    def count(self) -> int:
        return len(self._connections)

    # Рассылка всем
    async def broadcast(self, payload: object) -> None:
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception:
                self.unregister(ws)


# Пример использования
manager = ConnectionManager()
# manager.register(ws); await manager.broadcast({"aircraft_id": "uav-1"})
