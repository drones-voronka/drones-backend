from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.catalog import service
from app.modules.catalog.schemas import DroneModelOut

router = APIRouter(prefix="/catalog", tags=["catalog"])
get_session = session_dependency("catalog")


# Список моделей
@router.get("/models", response_model=list[DroneModelOut], summary="Поддерживаемые модели")
async def list_models(session: AsyncSession = Depends(get_session)):
    return await service.list_models(session)


# Модель по коду
@router.get("/models/{code}", response_model=DroneModelOut, summary="Модель по коду")
async def get_model(code: str, session: AsyncSession = Depends(get_session)):
    model = await service.get_model(session, code)
    if model is None:
        raise HTTPException(404, "Модель не найдена")
    return model
