from pathlib import Path

from fastapi import APIRouter

from app.core.config import settings
from app.modules.navigation import service
from app.modules.navigation.dem import DEM, demo_dem
from app.modules.navigation.schemas import (
    Candidate,
    DEMGrid,
    NavSolution,
    RelocalizeIn,
    TelemetryIn,
)
from app.modules.navigation.terrain import terrain_index

router = APIRouter(prefix="/navigation", tags=["navigation"])


# Источник рельефа
def _load_dem() -> DEM:
    path = settings.dem_path
    if path and Path(path).is_file():
        return DEM.from_geotiff(path)
    return demo_dem()


# Оценка позиции
@router.post(
    "/estimate",
    response_model=NavSolution,
    summary="Оценить координаты/скорость/курс по телеметрии (TRN при потере ГНСС)",
)
async def estimate(telemetry: TelemetryIn):
    return await service.estimate(telemetry)


# Релокализация по рельефу
@router.post(
    "/relocalize",
    response_model=list[Candidate],
    summary="Глобальная релокализация: кандидаты позиции по профилю рельефа (Qdrant ANN)",
)
async def relocalize(payload: RelocalizeIn):
    return await terrain_index.relocalize(payload.profile, payload.k)


# Сетка высот рельефа
@router.get(
    "/dem",
    response_model=DEMGrid,
    summary="Сетка высот DEM для визуализации (реальный .tif или синтетика)",
)
async def dem() -> DEMGrid:
    return DEMGrid.model_validate(_load_dem().grid())
