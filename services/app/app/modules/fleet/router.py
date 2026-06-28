from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.fleet import service
from app.modules.fleet.schemas import AircraftIn, AircraftOut, AircraftStatusIn

router = APIRouter(prefix="/fleet", tags=["fleet"])
get_session = session_dependency("fleet")
get_catalog_session = session_dependency("catalog")


# Регистрация аппарата
@router.post("/aircraft", response_model=AircraftOut, summary="Зарегистрировать аппарат")
async def register_aircraft(
    payload: AircraftIn,
    session: AsyncSession = Depends(get_session),
    catalog_session: AsyncSession = Depends(get_catalog_session),
):
    try:
        return await service.register(session, catalog_session, payload)
    except service.UnsupportedModel as exc:
        raise HTTPException(422, f"модель не поддерживается: {exc}")


# Список аппаратов
@router.get("/aircraft", response_model=list[AircraftOut], summary="Список аппаратов")
async def list_aircraft(session: AsyncSession = Depends(get_session)):
    return await service.list_all(session)


# Аппарат по ID
@router.get("/aircraft/{aircraft_id}", response_model=AircraftOut, summary="Аппарат по ID")
async def get_aircraft(aircraft_id: str, session: AsyncSession = Depends(get_session)):
    aircraft = await service.get(session, aircraft_id)
    if aircraft is None:
        raise HTTPException(404, "Аппарат не найден")
    return aircraft


# Обновление статуса
@router.patch(
    "/aircraft/{aircraft_id}/status",
    response_model=AircraftOut,
    summary="Обновить статус / источник навигации",
)
async def set_status(
    aircraft_id: str,
    payload: AircraftStatusIn,
    session: AsyncSession = Depends(get_session),
):
    aircraft = await service.set_status(session, aircraft_id, payload)
    if aircraft is None:
        raise HTTPException(404, "Аппарат не найден")
    return aircraft
