from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.org import service
from app.modules.org.models import Organization
from app.modules.auth.schemas import AuthResult, LoginIn, OrgBrief

router = APIRouter(prefix="/auth", tags=["auth"])

_org_session = session_dependency("org")


# Вход по ключу
@router.post("/login", response_model=AuthResult)
async def login(payload: LoginIn, session: AsyncSession = Depends(_org_session)) -> AuthResult:
    actor = await service.resolve_actor(session, payload.key)
    if actor is None:
        raise HTTPException(401, "неизвестный ключ доступа")
    org = (
        await session.execute(select(Organization).where(Organization.id == actor.org_id))
    ).scalar_one_or_none()
    name = org.name if org is not None else actor.org_id
    return AuthResult(
        token=payload.key,
        org=OrgBrief(id=actor.org_id, name=name),
        role=actor.role,
    )
