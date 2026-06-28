from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency

_org_session = session_dependency("org")


@dataclass
class Actor:
    """ТЕКУЩИЙ АКТОР ПО КЛЮЧУ"""

    role: str
    org_id: str
    personnel_id: str | None = None
    team_id: str | None = None
    actor_name: str | None = None


# Пример использования
# actor = Actor(role="org", org_id="org-mchs")


# Текущий актор
async def current_actor(
    x_access_key: str = Header(..., alias="X-Access-Key"),
    session: AsyncSession = Depends(_org_session),
) -> Actor:
    from app.modules.org import service

    actor = await service.resolve_actor(session, x_access_key)
    if actor is None:
        raise HTTPException(401, "неизвестный ключ доступа")
    return actor


# Гейт организации
def require_org(actor: Actor = Depends(current_actor)) -> Actor:
    if actor.role != "org":
        raise HTTPException(403, "требуется ключ организации")
    return actor


# Гейт капитана
def require_captain(actor: Actor = Depends(current_actor)) -> Actor:
    if actor.role != "captain":
        raise HTTPException(403, "требуется ключ капитана")
    return actor


# Гейт оператора
def require_operator(actor: Actor = Depends(current_actor)) -> Actor:
    if actor.role != "operator":
        raise HTTPException(403, "требуется ключ оператора")
    return actor
