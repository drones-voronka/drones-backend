from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """КОНФИГУРАЦИЯ ЛИЦЕНЗИОННОГО СЕРВЕРА"""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./licensing.db"
    admin_token: str = "change-me"
    grace_ttl: int = 259200
    private_key_path: str = "keys/private.pem"

    # Приватный ключ
    @property
    def private_key(self) -> str:
        return Path(self.private_key_path).read_text()


# Пример использования
settings = Settings()
