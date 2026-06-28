from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    """БАЗОВЫЙ КЛАСС МОДЕЛЕЙ"""


# Пример использования
# class Aircraft(Base): ...


MODULE_DB: dict[str, tuple[str, str, str]] = {
    "fleet": ("fleet_role", "fleet", "fleet"),
    "routes": ("routes_role", "routes", "routes"),
    "commands": ("commands_role", "commands", "commands"),
    "catalog": ("catalog_role", "catalog", "catalog"),
    "org": ("org_role", "org", "org"),
    "audit": ("audit_role", "audit", "audit"),
    "media": ("media_role", "media", "media"),
}


# Строка подключения
def _dsn(role: str, password: str) -> str:
    return (
        f"postgresql+asyncpg://{role}:{password}"
        f"@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
    )


_engines: dict[str, AsyncEngine] = {}
_sessionmakers: dict[str, async_sessionmaker[AsyncSession]] = {}

for _module, (_role, _password, _schema) in MODULE_DB.items():
    _engines[_module] = create_async_engine(_dsn(_role, _password), pool_pre_ping=True)
    _sessionmakers[_module] = async_sessionmaker(_engines[_module], expire_on_commit=False)


# Зависимость сессии
def session_dependency(module: str):
    maker = _sessionmakers[module]

    # Получение сессии
    async def _get_session() -> AsyncGenerator[AsyncSession, None]:
        async with maker() as session:
            yield session

    return _get_session


# Внутренняя сессия
@asynccontextmanager
async def session_scope(module: str) -> AsyncIterator[AsyncSession]:
    async with _sessionmakers[module]() as session:
        yield session


# Стартовый сид
async def init_db() -> None:
    from app.modules.catalog.service import seed_models
    from app.modules.fleet.service import seed_demo_aircraft
    from app.modules.org.service import seed_demo, seed_orgs

    async with _sessionmakers["catalog"]() as session:
        await seed_models(session)
    async with _sessionmakers["org"]() as session:
        await seed_orgs(session)
        await seed_demo(session)
    async with _sessionmakers["fleet"]() as session:
        await seed_demo_aircraft(session)


# Закрытие пулов
async def dispose_db() -> None:
    for engine in _engines.values():
        await engine.dispose()
