from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from licensing import service
from licensing.db import get_session
from licensing.deps import require_admin
from licensing.schemas import ActivateIn, ActivateOut, LicenseCreate, LicenseOut

admin_router = APIRouter(prefix="/admin/licenses", tags=["admin"], dependencies=[Depends(require_admin)])
public_router = APIRouter(tags=["public"])


# Создать лицензию
@admin_router.post("", response_model=LicenseOut, summary="Создать лицензию")
async def create_license(payload: LicenseCreate, session: AsyncSession = Depends(get_session)):
    return await service.create_license(session, payload.org_id, payload.org_name)


# Список лицензий
@admin_router.get("", response_model=list[LicenseOut], summary="Список лицензий")
async def list_licenses(session: AsyncSession = Depends(get_session)):
    return await service.list_licenses(session)


# Отозвать лицензию
@admin_router.post("/{key}/revoke", response_model=LicenseOut, summary="Отозвать лицензию")
async def revoke_license(key: str, session: AsyncSession = Depends(get_session)):
    lic = await service.revoke_license(session, key)
    if lic is None:
        raise HTTPException(404, "ключ не найден")
    return lic


# Активация лицензии
@public_router.post("/activate", response_model=ActivateOut, summary="Активировать лицензию")
async def activate(payload: ActivateIn, session: AsyncSession = Depends(get_session)):
    try:
        token = await service.activate(session, payload.key)
    except service.Unknown:
        raise HTTPException(404, "ключ не найден")
    except service.Revoked:
        raise HTTPException(403, "ключ отозван")
    return ActivateOut(license=token)
