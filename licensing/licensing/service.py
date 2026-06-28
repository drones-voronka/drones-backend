import secrets
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from licensing.models import License
from licensing.signing import sign_license


class Unknown(Exception):
    """НЕИЗВЕСТНЫЙ КЛЮЧ ЛИЦЕНЗИИ"""


class Revoked(Exception):
    """ОТОЗВАННЫЙ КЛЮЧ ЛИЦЕНЗИИ"""


# Создание лицензии
async def create_license(session: AsyncSession, org_id: str, org_name: str) -> License:
    lic = License(key=secrets.token_urlsafe(24), org_id=org_id, org_name=org_name, status="active")
    session.add(lic)
    await session.commit()
    await session.refresh(lic)
    return lic


# Список лицензий
async def list_licenses(session: AsyncSession) -> list[License]:
    rows = await session.execute(select(License))
    return list(rows.scalars())


# Отзыв лицензии
async def revoke_license(session: AsyncSession, key: str) -> License | None:
    lic = await session.get(License, key)
    if lic is None:
        return None
    lic.status = "revoked"
    lic.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(lic)
    return lic


# Активация лицензии
async def activate(session: AsyncSession, key: str) -> str:
    lic = await session.get(License, key)
    if lic is None:
        raise Unknown
    if lic.status != "active":
        raise Revoked
    return sign_license(lic.org_id, lic.org_name)
