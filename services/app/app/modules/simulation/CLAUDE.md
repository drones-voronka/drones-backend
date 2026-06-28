# CLAUDE.md — модуль simulation (демо-полёт с TRN)

**Назначение.** Реалтайм-симуляция полёта мок-дрона по waypoints с настоящей
terrain-referenced navigation: на участке потери GNSS позиция восстанавливается
корреляцией профиля радиовысотомера с рельефом тайла. Демонстрационное сердце кейса.

**Расположение.** `services/app/app/modules/simulation/`

**БД.** Не использует — состояние в памяти (in-process asyncio-таски).

**Координаты.** Всё в пространстве выбранного DEM-тайла `(row, col)`; `res_m` из
`transform` тайла. lat/lon — для отображения на фронте.

**Происхождение тайлов.** `data/dem/tiles/` генерятся из `data/dem/raw/*.tif`
скриптом `services/app/scripts/slice_dem.py` (`DemSlicer`). Гео-источники (EPSG:4326)
репроецируются в UTM; краевая кайма (NaN от поворота при репроекции) отсекается порогом
`--min-coverage` (дефолт 0.98). Внутренние void'ы реального DEM порог не убирает — см.
`docs/decisions.md` #15.

**Эндпоинты.**
- `GET /simulation/tiles` — тайлы из `settings.dem_tiles_dir` (`data/dem/tiles`).
- `POST /simulation/flights` — старт: `FlightStartIn` (drone_id, tile, waypoints,
  speed, baro_alt?, gnss_loss{from_s,to_s}, noise_m). Запускает asyncio-таск дрона.
- `POST /simulation/flights/{drone_id}/command` — `CommandIn` (goto/rtl/stop).
- `WS /simulation/ws/{drone_id}` — стрим: `telemetry` (каждый тик) + `heatmap`
  (throttle ~1/сек) с `corr_matrix`.
- `POST /simulation/swarm` — старт роя звеньями: `SwarmStartIn` (groups[] —
  каждое звено: tile, formation{kind,count,spacing_m}, leader_waypoints, gnss_loss,
  drone_id_prefix). Лимит роя — 30 бортов. Возвращает `{started, errors, groups}`.
- `WS /simulation/swarm/ws` — агрегированный стрим роя: один кадр `swarm`
  (коалесинг всех бортов на `snapshot_hz`); входящее `{focus: id}` включает heatmap
  только для выбранного борта.

**Компоненты.** `scene.py` (`TileScene` — тайл как сцена), `drone.py` (`MockDrone` —
мок-борт по waypoints, радиовысотомер из рельефа), `manager.py` (`SimManager` —
цикл тика, GNSS-gating, throttle, очереди WS), `router.py`, `schemas.py`.

**Рой.** `formation.py` (`Formation` — слоты строя line/wedge/grid), `SwarmBroadcaster`
(реестр swarm-WS) и реестр `_states` last-write-wins в `manager.py`. Тяжёлый `solve`
ограничен `asyncio.Semaphore(max_parallel_solves)`; метрики `swarm_drones_active`,
`trn_solves_inflight`.

**TRN-ядро.** `navigation/correlation.py` (`TrnSolver`, `ray_profile`,
`absolute_profile`) — чистая корреляция, переиспользуема worker'ом. Тяжёлый
`solve` вызывается через `asyncio.to_thread`.

**Граница мока.** Синтетичен только `MockDrone`. Боевая замена: кормить `TrnSolver`
из consumer'а `telemetry.raw`; контракт WS и солвер не меняются.

**Карта высот.** Фронт берёт сетку из `GET /navigation/dem` (отдельный модуль).

**Статус.** Демо: одиночный полёт и рой (10-30 бортов звеньями) на прямой корреляции
(не частичный фильтр). См. спеки `docs/superpowers/specs/2026-06-27-trn-simulation-design.md`
и `docs/superpowers/specs/2026-06-27-swarm-simulation-design.md`.
