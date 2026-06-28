from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from licensing.config import settings


class Base(DeclarativeBase):
    """БАЗОВЫЙ КЛАСС МОДЕЛЕЙ"""


# Пример использования
# class License(Base): ...


engine = create_async_engine(settings.database_url)
Sessionmaker = async_sessionmaker(engine, expire_on_commit=False)


# Зависимость сессии
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with Sessionmaker() as session:
        yield session


# Создание таблиц
async def init_db() -> None:
    from licensing import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
