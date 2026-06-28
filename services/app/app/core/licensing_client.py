import asyncio
import time

import httpx
import jwt

from app.core.config import settings


class LicenseGuard:
    """ОНЛАЙН-ПРОВЕРКА ЛИЦЕНЗИИ ДЕПЛОЯ"""

    def __init__(
        self,
        *,
        enabled: bool,
        server_url: str,
        key: str,
        public_key: str,
        refresh_interval: int,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._enabled = enabled
        self._server_url = server_url
        self._key = key
        self._public_key = public_key
        self._refresh_interval = refresh_interval
        self._transport = transport
        self._exp: float | None = None

    # Текущий статус
    def status(self) -> str:
        if not self._enabled:
            return "valid"
        if self._exp is not None and self._exp > time.time():
            return "valid"
        return "blocked"

    # Запрос лицензии
    async def activate(self) -> None:
        try:
            async with httpx.AsyncClient(
                transport=self._transport, base_url=self._server_url, timeout=5
            ) as http:
                resp = await http.post("/activate", json={"key": self._key})
            if resp.status_code != 200:
                return
            claims = jwt.decode(resp.json()["license"], self._public_key, algorithms=["EdDSA"])
            self._exp = float(claims["exp"])
        except (httpx.HTTPError, jwt.InvalidTokenError, KeyError, ValueError):
            return

    # Цикл обновления
    async def run(self) -> None:
        while True:
            await self.activate()
            await asyncio.sleep(self._refresh_interval)


# Пример использования
# await license_guard.activate()
# assert license_guard.status() in ("valid", "blocked")


license_guard = LicenseGuard(
    enabled=settings.license_enabled,
    server_url=settings.license_server_url,
    key=settings.license_key,
    public_key=settings.license_public_key,
    refresh_interval=settings.license_refresh_interval,
)
