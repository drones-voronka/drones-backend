import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func as sa_func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.metrics import media_active_streams, media_recordings_total, media_snapshots_total
from app.core.s3 import presigned_get_url, put_bytes
from app.modules.media import mediamtx
from app.modules.media.models import MediaRecording, MediaSnapshot, MediaStream
from app.modules.media.schemas import LiveUrlsOut, RecordingOut, RecordingRegisterIn, SnapshotOut, StreamOut, StreamStateIn
from app.modules.org.deps import Actor


# Фильтр по скоупу
def _scope(
    stmt: Select[Any], actor: Actor, model: type[MediaRecording] | type[MediaSnapshot]
) -> Select[Any]:
    if actor.role == "org":
        return stmt.where(model.org_id == actor.org_id)
    return stmt.where(model.org_id == actor.org_id, model.team_id == actor.team_id)


# Список записей
async def list_recordings(
    session: AsyncSession,
    actor: Actor,
    *,
    aircraft_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[RecordingOut]:
    if actor.role != "org" and actor.team_id is None:
        return []
    stmt = _scope(select(MediaRecording), actor, MediaRecording)
    if aircraft_id is not None:
        stmt = stmt.where(MediaRecording.aircraft_id == aircraft_id)
    if since is not None:
        stmt = stmt.where(MediaRecording.started_at >= since)
    if until is not None:
        stmt = stmt.where(MediaRecording.started_at <= until)
    stmt = stmt.order_by(MediaRecording.started_at.desc()).limit(limit).offset(offset)
    rows = (await session.execute(stmt)).scalars().all()
    return [_with_url(RecordingOut.model_validate(r), r.bucket, r.s3_key) for r in rows]


# Запись по ID
async def get_recording(session: AsyncSession, actor: Actor, recording_id: str) -> RecordingOut | None:
    row = await session.get(MediaRecording, recording_id)
    if row is None:
        return None
    if actor.role != "org":
        if actor.team_id is None or row.org_id != actor.org_id or row.team_id != actor.team_id:
            return None
    elif row.org_id != actor.org_id:
        return None
    return _with_url(RecordingOut.model_validate(row), row.bucket, row.s3_key)


# Список снапшотов
async def list_snapshots(
    session: AsyncSession,
    actor: Actor,
    *,
    aircraft_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[SnapshotOut]:
    if actor.role != "org" and actor.team_id is None:
        return []
    stmt = _scope(select(MediaSnapshot), actor, MediaSnapshot)
    if aircraft_id is not None:
        stmt = stmt.where(MediaSnapshot.aircraft_id == aircraft_id)
    stmt = stmt.order_by(MediaSnapshot.taken_at.desc()).limit(limit).offset(offset)
    rows = (await session.execute(stmt)).scalars().all()
    return [_with_url(SnapshotOut.model_validate(r), r.bucket, r.s3_key) for r in rows]


# Подстановка ссылки
def _with_url(
    out: RecordingOut | SnapshotOut, bucket: str, key: str
) -> RecordingOut | SnapshotOut:
    out.url = presigned_get_url(bucket, key)
    return out


# Регистрация записи
async def register_recording(session: AsyncSession, payload: RecordingRegisterIn) -> RecordingOut:
    values = payload.model_dump()
    values["id"] = f"rec-{uuid.uuid4().hex[:8]}"
    stmt = (
        pg_insert(MediaRecording)
        .values(**values)
        .on_conflict_do_update(
            index_elements=[MediaRecording.s3_key],
            set_={"ended_at": payload.ended_at, "duration_s": payload.duration_s, "size_bytes": payload.size_bytes},
        )
        .returning(MediaRecording)
    )
    row = (await session.execute(stmt)).scalar_one()
    await session.commit()
    media_recordings_total.labels(aircraft=payload.aircraft_id).inc()
    return _with_url(RecordingOut.model_validate(row), row.bucket, row.s3_key)


# Снимок кадра
async def take_snapshot(session: AsyncSession, actor: Actor, aircraft_id: str) -> SnapshotOut | None:
    if actor.role != "org" and actor.team_id is None:
        return None
    stream = await session.get(MediaStream, aircraft_id)
    if stream is None:
        return None
    if actor.role == "org":
        if stream.org_id != actor.org_id:
            return None
    elif stream.org_id != actor.org_id or stream.team_id != actor.team_id:
        return None
    frame = await mediamtx.snapshot_jpeg(aircraft_id)
    if frame is None:
        return None
    snap_id = f"snp-{uuid.uuid4().hex[:8]}"
    key = f"{aircraft_id}/{snap_id}.jpg"
    await put_bytes(settings.media_bucket_snapshots, key, frame, "image/jpeg")
    row = MediaSnapshot(
        id=snap_id,
        aircraft_id=aircraft_id,
        org_id=actor.org_id,
        team_id=actor.team_id,
        bucket=settings.media_bucket_snapshots,
        s3_key=key,
        width=0,
        height=0,
        taken_by=actor.personnel_id,
    )
    session.add(row)
    await session.commit()
    media_snapshots_total.labels(aircraft=aircraft_id).inc()
    return _with_url(SnapshotOut.model_validate(row), row.bucket, row.s3_key)


# Состояние потока
async def set_stream_state(session: AsyncSession, payload: StreamStateIn) -> None:
    values = payload.model_dump()
    values["aircraft_id"] = payload.aircraft_id.rstrip("/").split("/")[-1]
    stmt = (
        pg_insert(MediaStream)
        .values(**values, last_seen_at=sa_func.now())
        .on_conflict_do_update(
            index_elements=[MediaStream.aircraft_id],
            set_={
                "path": payload.path,
                "org_id": payload.org_id,
                "team_id": payload.team_id,
                "state": payload.state,
                "last_seen_at": sa_func.now(),
            },
        )
    )
    await session.execute(stmt)
    await session.commit()
    count = (
        await session.execute(
            select(sa_func.count()).select_from(MediaStream).where(MediaStream.state == "active")
        )
    ).scalar_one()
    media_active_streams.set(count)


# Ссылки живого потока
async def live_urls(session: AsyncSession, actor: Actor, aircraft_id: str) -> LiveUrlsOut | None:
    if actor.role != "org" and actor.team_id is None:
        return None
    row = await session.get(MediaStream, aircraft_id)
    if row is None or row.state != "active":
        return None
    if actor.role == "org":
        if row.org_id != actor.org_id:
            return None
    elif row.org_id != actor.org_id or row.team_id != actor.team_id:
        return None
    whep, hls = await mediamtx.live_urls(aircraft_id)
    return LiveUrlsOut(aircraft_id=aircraft_id, whep_url=whep, hls_url=hls)


# Активные потоки
async def list_streams(session: AsyncSession, actor: Actor) -> list[StreamOut]:
    if actor.role != "org" and actor.team_id is None:
        return []
    stmt = select(MediaStream).where(MediaStream.state == "active")
    if actor.role == "org":
        stmt = stmt.where(MediaStream.org_id == actor.org_id)
    else:
        stmt = stmt.where(MediaStream.org_id == actor.org_id, MediaStream.team_id == actor.team_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [StreamOut.model_validate(r) for r in rows]
