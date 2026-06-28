from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.audit import service as audit_service
from app.modules.org import service
from app.modules.org.deps import Actor, require_captain, require_operator, require_org
from app.modules.org.schemas import (
    DrawIn,
    DroneOut,
    GroupDronesIn,
    GroupIn,
    GroupOut,
    ParkAvailabilityIn,
    ParkIn,
    ParkOut,
    PersonnelIn,
    PersonnelOut,
    TeamIn,
    TeamOut,
)

router = APIRouter(prefix="/org", tags=["org"])
get_session = session_dependency("org")
get_catalog_session = session_dependency("catalog")


# Создание персонала
@router.post("/personnel", response_model=PersonnelOut, summary="Создать персонал")
async def create_personnel(
    payload: PersonnelIn,
    actor: Actor = Depends(require_org),
    session: AsyncSession = Depends(get_session),
):
    return await service.create_personnel(session, actor.org_id, payload)


# Список персонала
@router.get("/personnel", response_model=list[PersonnelOut], summary="Список персонала")
async def list_personnel(
    role: str | None = None,
    available: bool | None = None,
    actor: Actor = Depends(require_org),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_personnel(session, actor.org_id, role, available)


# Создание парка
@router.post("/parks", response_model=ParkOut, summary="Создать парк")
async def create_park(
    payload: ParkIn,
    actor: Actor = Depends(require_org),
    session: AsyncSession = Depends(get_session),
    catalog_session: AsyncSession = Depends(get_catalog_session),
):
    try:
        return await service.create_park(session, catalog_session, actor.org_id, payload)
    except service.UnsupportedModel as exc:
        raise HTTPException(422, f"модель не поддерживается: {exc}")


# Список парков
@router.get("/parks", response_model=list[ParkOut], summary="Список парков")
async def list_parks(
    available: bool | None = None,
    actor: Actor = Depends(require_org),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_parks(session, actor.org_id, available)


# Доступность парка
@router.patch("/parks/{park_id}/availability", response_model=ParkOut, summary="Пометить парк доступным")
async def set_park_availability(
    park_id: str,
    payload: ParkAvailabilityIn,
    actor: Actor = Depends(require_org),
    session: AsyncSession = Depends(get_session),
):
    park = await service.set_park_availability(session, actor.org_id, park_id, payload.available)
    if park is None:
        raise HTTPException(404, "Парк не найден")
    return park


# Создание команды
@router.post("/teams", response_model=TeamOut, summary="Создать команду")
async def create_team(
    payload: TeamIn,
    actor: Actor = Depends(require_org),
    session: AsyncSession = Depends(get_session),
):
    return await service.create_team(session, actor.org_id, payload)


# Список команд
@router.get("/teams", response_model=list[TeamOut], summary="Список команд")
async def list_teams(
    actor: Actor = Depends(require_org),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_teams(session, actor.org_id)


# Забор дронов в команду
@router.post("/teams/me/drones", response_model=list[DroneOut], summary="Взять дроны в команду")
async def draw_drones(
    payload: DrawIn,
    actor: Actor = Depends(require_captain),
    session: AsyncSession = Depends(get_session),
):
    try:
        drones = await service.draw_drones(session, actor, payload)
    except service.ParkUnavailable:
        raise HTTPException(404, "Парк недоступен")
    except service.InsufficientStock:
        raise HTTPException(409, "Недостаточно дронов в парке")
    await audit_service.record(
        actor, "team.draw_drones", "team", actor.team_id or "",
        {"model_code": payload.model_code, "count": payload.count},
    )
    return drones


# Пул дронов команды
@router.get("/teams/me/drones", response_model=list[DroneOut], summary="Пул дронов команды")
async def list_team_drones(
    actor: Actor = Depends(require_captain),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_team_drones(session, actor.team_id)


# Список дронов оператора
@router.get("/drones", response_model=list[DroneOut], summary="Дроны оператора")
async def list_drones(
    scope: str = "team",
    actor: Actor = Depends(require_operator),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_drones(session, actor, scope)


# Закрепление дрона
@router.post("/drones/{drone_id}/claim", response_model=DroneOut, summary="Закрепить дрон за собой")
async def claim_drone(
    drone_id: str,
    actor: Actor = Depends(require_operator),
    session: AsyncSession = Depends(get_session),
):
    drone = await service.claim_drone(session, actor, drone_id)
    if drone is None:
        raise HTTPException(404, "Дрон недоступен")
    await audit_service.record(actor, "drone.claim", "drone", drone.id)
    return drone


# Создание группы
@router.post("/groups", response_model=GroupOut, summary="Создать группу")
async def create_group(
    payload: GroupIn,
    actor: Actor = Depends(require_operator),
    session: AsyncSession = Depends(get_session),
):
    group = await service.create_group(session, actor, payload)
    await audit_service.record(actor, "group.create", "group", group.id, {"name": group.name})
    return group


# Дроны в группу
@router.post("/groups/{group_id}/drones", response_model=GroupOut, summary="Добавить дроны в группу")
async def add_group_drones(
    group_id: str,
    payload: GroupDronesIn,
    actor: Actor = Depends(require_operator),
    session: AsyncSession = Depends(get_session),
):
    group = await service.add_group_drones(session, actor, group_id, payload.drone_ids)
    if group is None:
        raise HTTPException(404, "Группа не найдена")
    await audit_service.record(actor, "group.add_drones", "group", group_id, {"drone_ids": payload.drone_ids})
    return group


# Список групп
@router.get("/groups", response_model=list[GroupOut], summary="Группы оператора")
async def list_groups(
    actor: Actor = Depends(require_operator),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_groups(session, actor)
