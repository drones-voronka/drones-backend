import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app import demo_data
from app.core.metrics import aircraft_online
from app.modules.catalog import service as catalog_service
from app.modules.fleet.models import Aircraft
from app.modules.fleet.schemas import AircraftIn, AircraftStatusIn


class UnsupportedModel(Exception):
    """МОДЕЛЬ НЕ ПОДДЕРЖИВАЕТСЯ"""


# Пример использования
# raise UnsupportedModel("mavic-3")


# Регистрация аппарата
async def register(
    session: AsyncSession, catalog_session: AsyncSession, payload: AircraftIn
) -> Aircraft:
    if not await catalog_service.is_supported(catalog_session, payload.model):
        raise UnsupportedModel(payload.model)
    aircraft = Aircraft(id=f"uav-{uuid.uuid4().hex[:6]}", name=payload.name, model=payload.model)
    session.add(aircraft)
    await session.commit()
    await session.refresh(aircraft)
    return aircraft


# Список аппаратов
async def list_all(session: AsyncSession) -> list[Aircraft]:
    result = await session.execute(select(Aircraft))
    items = list(result.scalars().all())
    aircraft_online.set(len(items))
    return items


# Аппарат по ID
async def get(session: AsyncSession, aircraft_id: str) -> Aircraft | None:
    return await session.get(Aircraft, aircraft_id)


# Смена статуса
async def set_status(
    session: AsyncSession, aircraft_id: str, payload: AircraftStatusIn
) -> Aircraft | None:
    aircraft = await session.get(Aircraft, aircraft_id)
    if aircraft is None:
        return None
    aircraft.status = payload.status
    if payload.nav_source is not None:
        aircraft.nav_source = payload.nav_source
    await session.commit()
    await session.refresh(aircraft)
    return aircraft


# Засев демо-бортов
async def seed_demo_aircraft(session: AsyncSession) -> None:
    for idx, drone in enumerate(demo_data.DRONES):
        nav = "TRN" if idx % 2 else "GNSS"
        await session.execute(
            insert(Aircraft)
            .values(id=drone["id"], name=f"Борт {idx + 1}", model=drone["model"],
                    status="active", nav_source=nav)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    await session.commit()
