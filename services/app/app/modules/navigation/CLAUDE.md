# CLAUDE.md — модуль navigation (ядро TRN)

**Назначение.** Terrain-Referenced Navigation: оценка координат/скорости/курса БПЛА **без GNSS** по радиовысотомеру + цифровой модели рельефа (DEM). Сердце кейса хакатона.

**Расположение.** `services/app/app/modules/navigation/`

**БД.** Не использует — stateless, вычисления в памяти.

**Эндпоинты.**
- `POST /navigation/estimate` — оценка по телеметрии борта. `TelemetryIn` (aircraft_id, baro_alt, radar_alt, heading_imu, speed_imu, gnss_available) → `NavSolution` (lat, lon, speed, heading, source `GNSS|TRN`, confidence `[0..1]`). Пишет решение в Redis (`state_cache.set_state` → `nav:state:{id}`).
- `POST /navigation/relocalize` — глобальная релокализация по рельефу. `RelocalizeIn` (profile, k) → `list[Candidate]` (lat, lon, score). Через `TerrainIndex` (Qdrant ANN).
- `GET /navigation/dem` — фронт-нейтральная сетка высот для визуализации. → `DEMGrid` (heights, rows, cols, bounds, z_min, z_max). Источник: реальный `.tif` при заданном `settings.dem_path`, иначе синтетика. Сырые float-высоты (даунсэмпл ≤256×256), без тайлов/картинок.

**Метрики.** `gnss_loss_events_total[aircraft]` при `gnss_available=False`; `nav_solution_confidence[aircraft]`.

**Redis.** `estimate` пишет последнее `NavSolution` в `state_cache` (см. `core/cache.py`) — оттуда читает telemetry-WS.

**DEM.** `dem.py` — `DEM` (dataclass): `from_geotiff(path)` через rasterio читает первый band в `np.ndarray` (nodata → `np.nan`), плюс `bounds`/`crs`; `grid(max_size=256)` отдаёт фронт-нейтральный payload (даунсэмпл, bounds, z_min/z_max). `demo_heights()`/`demo_dem()` — синтетический рельеф, единый источник для `build_demo` и эндпоинта. **Единый источник DEM:** `settings.dem_path` (`core/config.py`) задан и файл есть → реальный `.tif` кормит и навигацию (`terrain_index.build`), и визуализацию; иначе синтетика. rasterio тянет GDAL в бинарном wheel.

**Подготовка демо-DEM.** `services/app/scripts/slice_dem.py` (`DemSlicer`) — CLI-нарезалка сырых GeoTIFF на квадратные тайлы под демо: geographic→UTM (квадратный пиксель), окна 256/512, категоризация по `std` высот (`flat`/`plain`/`hills`/`mountain`), сортировка по контрасту. Имя тайла самодокументирующее: `источник_размер_rРЯДcСТОЛБЕЦ_stdКОНТРАСТ_категория.tif`. Сырьё в `data/dem/raw/`, тайлы в `data/dem/tiles/{256,512}/` — оба под `.gitignore` (`*.tif`). Выбранный тайл прописывается в `DEM_PATH`. Запуск: `.venv/bin/python scripts/slice_dem.py ../../data/dem/raw/*.tif -o ../../data/dem/tiles`. Тесты — `tests/test_slice_dem.py`.

**Qdrant.** `terrain.py` — `TerrainIndex`: коллекция `terrain_fingerprints` (вектор 64, cosine), дескриптор = z-нормированный 1D-профиль рельефа. `build(dem)` индексирует профили, `build_demo()` сеет синтетический DEM (`demo_heights()`, вызывается в lifespan когда нет `dem_path`), `relocalize(profile, k)` → top-K кандидатов. numpy — здесь.

**RabbitMQ.** Не использует (тяжёлый stateful-фильтр уедет в `services/worker` за gRPC — решение #9).

**Статус.** `estimate` — заглушка позиции (confidence 0.98 GNSS / 0.7 TRN, lat/lon=0). `relocalize` — рабочий ANN-кандидатогенератор на синтетике; боевой частичный фильтр над ИНС — впереди. См. `docs/domain.md`, спека `docs/superpowers/specs/2026-06-22-redis-qdrant-design.md`.

**Файлы.** `schemas.py`, `service.py`, `terrain.py`, `dem.py`, `router.py`.
