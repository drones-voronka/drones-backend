from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.media import service
from app.modules.media.deps import require_internal
from app.modules.media.schemas import LiveUrlsOut, RecordingOut, RecordingRegisterIn, SnapshotOut, StreamOut, StreamStateIn
from app.modules.org.deps import Actor, current_actor

router = APIRouter(prefix="/media", tags=["media"])
get_session = session_dependency("media")


# Список записей
@router.get("/recordings", response_model=list[RecordingOut], summary="Записи видео")
async def list_recordings(
    aircraft_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_recordings(
        session, actor, aircraft_id=aircraft_id, since=since, until=until, limit=limit, offset=offset
    )


# Запись по ID
@router.get("/recordings/{recording_id}", response_model=RecordingOut, summary="Запись по ID")
async def get_recording(
    recording_id: str,
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    rec = await service.get_recording(session, actor, recording_id)
    if rec is None:
        raise HTTPException(404, "Запись не найдена")
    return rec


# Список снапшотов
@router.get("/snapshots", response_model=list[SnapshotOut], summary="Снапшоты")
async def list_snapshots(
    aircraft_id: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_snapshots(session, actor, aircraft_id=aircraft_id, limit=limit, offset=offset)


# Снять снапшот
@router.post("/snapshot/{aircraft_id}", response_model=SnapshotOut, summary="Снять снапшот")
async def take_snapshot(
    aircraft_id: str,
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    snap = await service.take_snapshot(session, actor, aircraft_id)
    if snap is None:
        raise HTTPException(409, "поток борта недоступен")
    return snap


# Активные потоки
@router.get("/live", response_model=list[StreamOut], summary="Активные потоки")
async def list_streams(
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_streams(session, actor)


# Живой поток борта
@router.get("/live/{aircraft_id}", response_model=LiveUrlsOut, summary="Живой поток борта")
async def live_for_aircraft(
    aircraft_id: str,
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    urls = await service.live_urls(session, actor, aircraft_id)
    if urls is None:
        raise HTTPException(404, "поток недоступен")
    return urls


internal_router = APIRouter(prefix="/internal/media", tags=["media"], include_in_schema=False)


# Регистрация залитой записи
@internal_router.post("/recordings", response_model=RecordingOut, dependencies=[Depends(require_internal)])
async def register_recording(
    payload: RecordingRegisterIn,
    session: AsyncSession = Depends(get_session),
):
    return await service.register_recording(session, payload)


# Состояние потока
@internal_router.post("/streams", status_code=204, dependencies=[Depends(require_internal)])
async def set_stream_state(
    payload: StreamStateIn,
    session: AsyncSession = Depends(get_session),
):
    await service.set_stream_state(session, payload)
