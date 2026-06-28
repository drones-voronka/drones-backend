import asyncio
import contextlib
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from prometheus_client import make_asgi_app

from app.core.cache import state_cache, weather_cache
from app.core.config import settings
from app.core.db import dispose_db, init_db
from app.core.licensing_client import license_guard
from app.core.messaging import consumer, publisher
from app.modules.navigation.dem import DEM
from app.modules.navigation.terrain import terrain_index
from app.modules.telemetry.consumer import consume_solved
from app.modules.auth.router import router as auth_router
from app.modules.audit.router import router as audit_router
from app.modules.media.router import internal_router as media_internal_router
from app.modules.media.router import router as media_router
from app.modules.commands.router import router as commands_router
from app.modules.catalog.router import router as catalog_router
from app.modules.coordination.router import router as coordination_router
from app.modules.fleet.router import router as fleet_router
from app.modules.org.router import router as org_router
from app.modules.navigation.router import router as navigation_router
from app.modules.routes.router import router as routes_router
from app.modules.telemetry.router import router as telemetry_router
from app.modules.simulation.router import router as simulation_router
from app.modules.simulation.router import sim_manager
from app.modules.simulation.demo import run_demo
from app.modules.weather.router import router as weather_router

_STATIC_DIR = Path(__file__).parent / "static"

tags_metadata = [
    {"name": "fleet", "description": "Реестр аппаратов, статусы, источник навигации."},
    {"name": "navigation", "description": "Ядро TRN: координаты/скорость/курс без ГНСС."},
    {"name": "routes", "description": "Запись, список и реплей маршрутов/миссий."},
    {"name": "coordination", "description": "Распределение задач роя, конфликты траекторий."},
    {"name": "commands", "description": "Команды оператора аппаратам через шину."},
    {"name": "catalog", "description": "Справочник поддерживаемых моделей дронов."},
    {"name": "telemetry", "description": "WebSocket-поток телеметрии в браузер."},
    {"name": "weather", "description": "Текущая погода по координатам (OpenWeatherMap)."},
    {"name": "org", "description": "Организации, персонал, команды, парки, группы дронов."},
    {"name": "audit", "description": "Аудиторский журнал действий операторов и капитанов."},
    {"name": "media", "description": "Видео/фото с бортов: живой просмотр и архив в S3."},
    {"name": "simulation", "description": "Демо-симуляция полёта с TRN: мок-дрон, тепловая карта."},
]


# Жизненный цикл
@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    await publisher.connect()
    await state_cache.connect()
    await weather_cache.connect()
    if settings.dem_path and Path(settings.dem_path).is_file():
        await terrain_index.build(DEM.from_geotiff(settings.dem_path).heights)
    else:
        await terrain_index.build_demo()
    license_task: asyncio.Task | None = None
    if settings.license_enabled:
        await license_guard.activate()
        license_task = asyncio.create_task(license_guard.run())
    telemetry_task = asyncio.create_task(consume_solved())
    demo_task = asyncio.create_task(run_demo(sim_manager))
    yield
    telemetry_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await telemetry_task
    if license_task is not None:
        license_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await license_task
    demo_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await demo_task
    await sim_manager.stop_all()
    await consumer.close()
    await weather_cache.close()
    await state_cache.close()
    await terrain_index.close()
    await publisher.close()
    await dispose_db()


_DESCRIPTION = """\
Наземная станция управления роем БПЛА без MAVLink. Навигация по рельефу (TRN) при отказе ГНСС.

## WebSocket-каналы

OpenAPI не описывает WS, поэтому здесь их нет — живой просмотр в **[WS-консоли](/ws-docs)**.

| Канал | Направление | Формат |
| --- | --- | --- |
| `WS /ws/telemetry` | приём | снимок + live `list[NavSolution]` живых бортов |
| `WS /simulation/ws/{drone_id}` | приём | кадры `telemetry` (тик) + `heatmap` (~1/сек); входящий текст закрывает поток |
| `WS /simulation/swarm/ws` | приём/отправка | агрегированный кадр `swarm`; отправь `{"focus": "<drone_id>"}` для heatmap борта |
"""

app = FastAPI(
    title="Полёт вслепую — GCS API",
    version="0.1.0",
    description=_DESCRIPTION,
    openapi_tags=tags_metadata,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/metrics", make_asgi_app())

_LICENSE_EXACT = {"/", "/health", "/healthz", "/openapi.json", "/ws-docs"}
_LICENSE_PREFIX = ("/metrics", "/docs", "/redoc")


# Гейт лицензии
@app.middleware("http")
async def _license_gate(request: Request, call_next: Callable):
    path = request.url.path
    allowed = path in _LICENSE_EXACT or path.startswith(_LICENSE_PREFIX)
    if not allowed and license_guard.status() == "blocked":
        return JSONResponse({"detail": "лицензия деплоя недействительна"}, status_code=403)
    return await call_next(request)


app.include_router(auth_router)
app.include_router(audit_router)
app.include_router(media_router)
app.include_router(media_internal_router)
app.include_router(fleet_router)
app.include_router(org_router)
app.include_router(navigation_router)
app.include_router(routes_router)
app.include_router(coordination_router)
app.include_router(commands_router)
app.include_router(catalog_router)
app.include_router(telemetry_router)
app.include_router(simulation_router)
app.include_router(weather_router)


# WS-консоль
@app.get("/ws-docs", include_in_schema=False)
async def ws_docs():
    return FileResponse(_STATIC_DIR / "ws_console.html")


# Проверка живости
@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


# Корневой редирект
@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse("/docs")
