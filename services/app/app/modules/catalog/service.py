from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import DroneModel


# Список моделей
async def list_models(session: AsyncSession) -> list[DroneModel]:
    result = await session.execute(select(DroneModel))
    return list(result.scalars().all())


# Модель по коду
async def get_model(session: AsyncSession, code: str) -> DroneModel | None:
    return await session.get(DroneModel, code)


# Поддержка модели
async def is_supported(session: AsyncSession, code: str) -> bool:
    model = await session.get(DroneModel, code)
    return model is not None and model.active


SEED_MODELS: list[dict] = [
    {
        "code": "orlan-10",
        "name": "Орлан-10",
        "description": "Российский разведывательный БПЛА средней дальности.",
        "modules": ["GNSS", "камера EO/IR", "ретранслятор"],
        "manufacturer": "СТЦ",
        "range_km": 120,
        "payload_kg": 5.0,
    },
    {
        "code": "zala-421",
        "name": "ZALA 421",
        "description": "Беспилотник вертикального обзора для разведки и мониторинга.",
        "modules": ["GNSS", "фотокамера", "видеокамера"],
        "manufacturer": "ZALA AERO",
        "range_km": 50,
        "payload_kg": 3.0,
    },
    {
        "code": "supercam-350",
        "name": "Суперкам-350",
        "description": "Беспилотный комплекс аэрофотосъёмки и наблюдения.",
        "modules": ["GNSS", "фотокамера", "тепловизор"],
        "manufacturer": "Финко",
        "range_km": 240,
        "payload_kg": 4.0,
    },
]


# Засев каталога
async def seed_models(session: AsyncSession) -> None:
    for model in SEED_MODELS:
        stmt = insert(DroneModel).values(active=True, **model)
        stmt = stmt.on_conflict_do_update(
            index_elements=["code"],
            set_={
                "name": stmt.excluded.name,
                "active": stmt.excluded.active,
                "description": stmt.excluded.description,
                "modules": stmt.excluded.modules,
                "manufacturer": stmt.excluded.manufacturer,
                "range_km": stmt.excluded.range_km,
                "payload_kg": stmt.excluded.payload_kg,
            },
        )
        await session.execute(stmt)
    await session.commit()
