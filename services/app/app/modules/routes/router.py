from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.routes import service
from app.modules.routes.schemas import RouteIn, RouteOut

router = APIRouter(prefix="/routes", tags=["routes"])
get_session = session_dependency("routes")


# Запись маршрута
@router.post("", response_model=RouteOut, summary="Записать маршрут / миссию")
async def create_route(payload: RouteIn, session: AsyncSession = Depends(get_session)):
    return await service.create(session, payload)


# Список маршрутов
@router.get("", response_model=list[RouteOut], summary="Список маршрутов")
async def list_routes(session: AsyncSession = Depends(get_session)):
    return await service.list_all(session)


# Реплей маршрута
@router.get("/{route_id}/replay", response_model=RouteOut, summary="Реплей маршрута")
async def replay_route(route_id: str, session: AsyncSession = Depends(get_session)):
    route = await service.get(session, route_id)
    if route is None:
        raise HTTPException(404, "Маршрут не найден")
    return route
