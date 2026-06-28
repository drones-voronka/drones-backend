import logging
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_scope
from app.core.metrics import audit_emit_failures_total, audit_events_total
from app.modules.audit.models import AuditEvent
from app.modules.audit.schemas import AuditEventOut
from app.modules.org.deps import Actor

logger = logging.getLogger("audit")


# Запись события
async def record(
    actor: Actor,
    action: str,
    target_type: str,
    target_id: str,
    meta: dict | None = None,
) -> None:
    try:
        async with session_scope("audit") as session:
            session.add(
                AuditEvent(
                    id=f"evt-{uuid.uuid4().hex[:8]}",
                    org_id=actor.org_id,
                    team_id=actor.team_id,
                    actor_role=actor.role,
                    actor_id=actor.personnel_id or "",
                    actor_name=actor.actor_name or "",
                    action=action,
                    target_type=target_type,
                    target_id=target_id,
                    meta=meta or {},
                )
            )
            await session.commit()
        audit_events_total.labels(action=action, actor_role=actor.role).inc()
    except Exception:
        logger.exception("сбой записи аудита: %s %s", action, target_id)
        audit_emit_failures_total.inc()


# Журнал по скоупу
async def list_events(
    session: AsyncSession,
    actor: Actor,
    *,
    actor_id: str | None = None,
    action: str | None = None,
    target_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditEventOut]:
    if actor.role != "org" and actor.team_id is None:
        return []
    stmt = select(AuditEvent)
    if actor.role == "org":
        stmt = stmt.where(AuditEvent.org_id == actor.org_id)
    else:
        stmt = stmt.where(
            AuditEvent.org_id == actor.org_id,
            AuditEvent.team_id == actor.team_id,
            AuditEvent.actor_role == "operator",
        )
    if actor_id is not None:
        stmt = stmt.where(AuditEvent.actor_id == actor_id)
    if action is not None:
        stmt = stmt.where(AuditEvent.action == action)
    if target_id is not None:
        stmt = stmt.where(AuditEvent.target_id == target_id)
    if since is not None:
        stmt = stmt.where(AuditEvent.created_at >= since)
    if until is not None:
        stmt = stmt.where(AuditEvent.created_at <= until)
    stmt = stmt.order_by(AuditEvent.created_at.desc()).limit(limit).offset(offset)
    rows = (await session.execute(stmt)).scalars().all()
    return [AuditEventOut.model_validate(row) for row in rows]


# Событие по ID
async def get_event(session: AsyncSession, actor: Actor, event_id: str) -> AuditEventOut | None:
    event = await session.get(AuditEvent, event_id)
    if event is None:
        return None
    if actor.role == "org":
        if event.org_id != actor.org_id:
            return None
    else:
        if actor.team_id is None:
            return None
        if event.org_id != actor.org_id or event.team_id != actor.team_id or event.actor_role != "operator":
            return None
    return AuditEventOut.model_validate(event)
