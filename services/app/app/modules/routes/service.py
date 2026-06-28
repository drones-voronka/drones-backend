import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.routes.models import Route
from app.modules.routes.schemas import RouteIn


# Запись маршрута
async def create(session: AsyncSession, payload: RouteIn) -> Route:
    route = Route(
        id=f"route-{uuid.uuid4().hex[:6]}",
        aircraft_id=payload.aircraft_id,
        name=payload.name,
        waypoints=payload.waypoints,
    )
    session.add(route)
    await session.commit()
    await session.refresh(route)
    return route


# Список маршрутов
async def list_all(session: AsyncSession) -> list[Route]:
    result = await session.execute(select(Route))
    return list(result.scalars().all())


# Маршрут по ID
async def get(session: AsyncSession, route_id: str) -> Route | None:
    return await session.get(Route, route_id)
