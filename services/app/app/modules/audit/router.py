from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.audit import service
from app.modules.audit.deps import require_viewer
from app.modules.audit.schemas import AuditEventOut
from app.modules.org.deps import Actor

router = APIRouter(prefix="/audit", tags=["audit"])
get_session = session_dependency("audit")


# Журнал действий
@router.get("", response_model=list[AuditEventOut], summary="Журнал действий")
async def list_audit(
    actor_id: str | None = None,
    action: str | None = None,
    target_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    actor: Actor = Depends(require_viewer),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_events(
        session,
        actor,
        actor_id=actor_id,
        action=action,
        target_id=target_id,
        since=since,
        until=until,
        limit=limit,
        offset=offset,
    )


# Событие по ID
@router.get("/{event_id}", response_model=AuditEventOut, summary="Событие по ID")
async def get_audit(
    event_id: str,
    actor: Actor = Depends(require_viewer),
    session: AsyncSession = Depends(get_session),
):
    event = await service.get_event(session, actor, event_id)
    if event is None:
        raise HTTPException(404, "Событие не найдено")
    return event
